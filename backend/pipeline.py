"""Reliable, stateful arXiv-to-Markdown publishing pipeline.

The pipeline keeps its state in the repository so GitHub Actions runners are
stateless but the publication queue is not. A paper is only published after a
validated Markdown file has been written successfully.
"""

from __future__ import annotations

import json
import html
import os
import re
import signal
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from google import genai
from google.genai import types
from pypdf import PdfReader

import cost_guard
from claim_guard import assess as assess_claims, ClaimReview
from archive_integrity import published_records, read_archive, validate_related
from review_queue import inspect_draft, queue as review_queue
from editorial_audit import audit_article, summarize
from fetch_papers import fetch_trending_papers
from desk_settings import ADSENSE_CLIENT, GA_MEASUREMENT_ID, SITE_URL, SCHEDULE_HOURS, now_iso
from paper_quality import (
    REQUIRED_SECTIONS, TAG_TAXONOMY, TOPIC_PATTERNS, _clean_markdown_inline,
    assess_content_quality, classify_paper, extract_github_url, extract_institution,
    extract_korean_subtitle, extract_role_lenses, is_korean_card_subtitle,
    is_korean_title, validate_markdown,
)
from research_ranking import (
    _bounded_performance_bonus, build_best_papers_curation, build_insights,
    build_research_lab, compute_tfidf_related_map, select_best_showdown_pair,
    select_editorial_candidates,
)
from static_pages import (
    build_static_briefing_page, build_static_paper_page,
    render_markdown_to_semantic_html, static_analytics_tag,
)


ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "frontend" / "public" / "content"
STATE_DIR = ROOT / "backend" / "state"
LEGACY_STATE_PATH = CONTENT_DIR / "pipeline-state.json"
STATE_PATH = STATE_DIR / "pipeline-state.json"
STATUS_PATH = CONTENT_DIR / "pipeline-status.json"
METADATA_PATH = CONTENT_DIR / "metadata.json"
QUALITY_REPORT_PATH = STATE_DIR / "quality-report.json"
REPORTING_METRICS_PATH = STATE_DIR / "reporting-metrics.json"
EDITORIAL_CANDIDATES_PATH = CONTENT_DIR / "editorial-candidates.json"
INSIGHTS_PATH = CONTENT_DIR / "insights.json"
WEEKLY_BRIEFINGS_PATH = CONTENT_DIR / "weekly-briefings.json"
SHOWDOWNS_PATH = CONTENT_DIR / "paper-showdowns.json"
RESEARCH_LAB_PATH = CONTENT_DIR / "research-lab.json"
DOSSIERS_PATH = CONTENT_DIR / "deep-dossiers.json"

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
DISCOVERY_LIMIT = int(os.environ.get("DISCOVERY_LIMIT", "30"))
BATCH_SIZE = max(1, min(int(os.environ.get("BATCH_SIZE", "3")), 20))
DAILY_BUDGET_USD = float(os.environ.get("DAILY_BUDGET_USD", "0.12"))
REQUEST_TIMEOUT_SECONDS = 90
PRIMARY_INPUT_CHARS = 12_000
FALLBACK_INPUT_CHARS = 6_000
# Gemini 3.1 Flash-Lite paid-tier list price, USD per million text tokens.
# Keep these configurable: the AI Studio invoice remains the source of truth.
INPUT_USD_PER_MILLION = float(os.environ.get("GEMINI_INPUT_USD_PER_MILLION", "0.25"))
OUTPUT_USD_PER_MILLION = float(os.environ.get("GEMINI_OUTPUT_USD_PER_MILLION", "1.50"))

def empty_usage() -> dict[str, Any]:
    return {
        "model": MODEL,
        "requests": 0,
        "prompt_tokens": 0,
        "output_tokens": 0,
        "thought_tokens": 0,
        "total_tokens": 0,
        "estimated_usd": 0.0,
    }


def read_usage(response: Any) -> dict[str, Any]:
    """Extract billable token counts from the Gemini response defensively."""
    metadata = getattr(response, "usage_metadata", None)
    if metadata is None:
        return empty_usage()

    def count(name: str) -> int:
        return int(getattr(metadata, name, 0) or 0)

    prompt = count("prompt_token_count")
    output = count("candidates_token_count")
    thoughts = count("thoughts_token_count")
    total = count("total_token_count") or prompt + output + thoughts
    return {
        "model": MODEL,
        "requests": 1,
        "prompt_tokens": prompt,
        "output_tokens": output,
        "thought_tokens": thoughts,
        "total_tokens": total,
        # Gemini prices thought tokens as output tokens.
        "estimated_usd": round((prompt * INPUT_USD_PER_MILLION + (output + thoughts) * OUTPUT_USD_PER_MILLION) / 1_000_000, 8),
    }


def add_usage(target: dict[str, Any], usage: dict[str, Any]) -> None:
    target["model"] = usage.get("model", MODEL)
    for key in ("requests", "prompt_tokens", "output_tokens", "thought_tokens", "total_tokens"):
        target[key] = int(target.get(key, 0)) + int(usage.get(key, 0))
    target["estimated_usd"] = round(float(target.get("estimated_usd", 0)) + float(usage.get("estimated_usd", 0)), 8)


def atomic_json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=path.parent) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(path)


def atomic_text_write(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=path.parent) as handle:
        handle.write(value)
        temp_path = Path(handle.name)
    temp_path.replace(path)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def paper_key(paper: dict[str, Any]) -> str:
    match = re.search(r"/(\d{4}\.\d+(?:v\d+)?)", paper.get("pdf_link", ""))
    if match:
        return match.group(1).replace(".", "_")
    normalized = re.sub(r"[^a-z0-9]+", "_", paper["title"].lower()).strip("_")
    return normalized[:48]


def default_record(paper: dict[str, Any]) -> dict[str, Any]:
    key = paper_key(paper)
    return {
        "id": key,
        "filename": f"post_{key}.md",
        "status": "pending",
        "attempts": 0,
        "next_retry_at": now_iso(),
        "last_error": None,
        "updated_at": now_iso(),
        "paper": paper,
    }


def migrate_existing_posts(state: dict[str, Any]) -> None:
    """Seed persistent state from content that existed before this pipeline."""
    for item in read_archive(METADATA_PATH):
        filename = item.get("filename")
        if not filename or not (CONTENT_DIR / filename).exists():
            continue
        existing = next(
            (record for record in state["papers"].values() if record.get("filename") == filename),
            None,
        )
        if existing:
            continue
        key = item.get("id", filename.removesuffix(".md"))
        state["papers"][key] = {
            "id": key,
            "filename": filename,
            "status": "published",
            "attempts": 0,
            "next_retry_at": None,
            "last_error": None,
            "updated_at": now_iso(),
            "paper": {
                "title": item.get("original_title", item.get("korean_title", key)),
                "authors": item.get("authors", []),
                "published": item.get("published", ""),
                "pdf_link": "",
            },
        }


def load_state(*, bootstrap=False) -> dict[str, Any]:
    path = STATE_PATH if STATE_PATH.exists() else LEGACY_STATE_PATH
    if bootstrap and not path.exists():
        state = {"version": 1, "papers": {}}
        migrate_existing_posts(state)
    else:
        state = read_archive(path)
    published_records(state, CONTENT_DIR, METADATA_PATH)
    return state


def retry_due(record: dict[str, Any], now: datetime) -> bool:
    if record.get("status") == "pending":
        return True
    if record.get("status") != "retry":
        return False
    retry_at = record.get("next_retry_at")
    if not retry_at:
        return True
    return datetime.fromisoformat(retry_at.replace("Z", "+00:00")) <= now


def merge_discovery(state: dict[str, Any], papers: list[dict[str, Any]]) -> None:
    # Retention policy: discovery is additive only. Published records are never
    # pruned when they leave arXiv's latest-results window.
    existing_titles = {
        record.get("paper", {}).get("title"): record
        for record in state["papers"].values()
        if record.get("paper", {}).get("title")
    }
    for paper in papers:
        key = paper_key(paper)
        record = state["papers"].get(key) or existing_titles.get(paper["title"])
        if record is None:
            record = default_record(paper)
            state["papers"][key] = record
            existing_titles[paper["title"]] = record
            continue
        if record.get("status") == "published" or record["id"] != key:
            continue  # A matching title is not permission to change the source version.
        record["paper"] = paper
        record["updated_at"] = now_iso()
        state["papers"][record["id"]] = record


def publication_origin(record, now):
    if record.get("status") == "retry":
        return "retry"
    stamp = (record.get("paper", {}).get("published") or "")[:10]
    if not stamp or stamp > now.date().isoformat():
        return "undated"
    return "fresh" if stamp >= (now - timedelta(days=6)).date().isoformat() else "backfill"


def select_work(state: dict[str, Any]) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    candidates = [record for record in state["papers"].values() if retry_due(record, now)]
    def priority(record: dict[str, Any]) -> int:
        paper = record.get("paper", {})
        text = f"{paper.get('title', '')} {paper.get('summary', '')}".lower()
        practical = len(set(re.findall(r"(?<![a-z0-9])(agent|reasoning|benchmark|evaluation|safety|retrieval|code)s?(?![a-z0-9])", text)))
        explanatory = min(20, len(paper.get("summary", "")) // 80)
        score = practical * 10 + explanatory
        record["priority_score"] = score
        return score
    candidates.sort(key=lambda record: (priority(record), record.get("paper", {}).get("published", "")), reverse=True)
    # Prefer fresh submissions for half the batch. Keep score-ranked backfill
    # available when arXiv is quiet or similar titles have to be skipped.
    fresh = [r for r in candidates if publication_origin(r, now) == "fresh"]
    retries = [r for r in candidates if r.get("status") == "retry"]
    selected: list[dict[str, Any]] = []
    if retries and BATCH_SIZE > 1:
        oldest = min(retries, key=lambda r: r.get("next_retry_at") or "")
        selected.append(oldest)
    fresh_target = len(selected) + BATCH_SIZE // 2
    for index, record in enumerate(fresh + candidates):
        if index < len(fresh) and len(selected) >= fresh_target:
            continue
        if any(record is other for other in selected):
            continue
        title = record.get("paper", {}).get("title", "")
        # Avoid filling a single run with near-identical topics; defer rather
        # than discard, so the archive remains complete over time.
        if any(title_similarity(title, other.get("paper", {}).get("title", "")) >= 0.45 for other in selected):
            continue
        selected.append(record)
        if len(selected) == BATCH_SIZE:
            break
    return selected


def title_similarity(left: str, right: str) -> float:
    """Cheap deterministic duplicate guard; AI judgement is not used to delete work."""
    tokens = lambda value: set(re.findall(r"[a-z0-9가-힣]+", value.lower()))
    a, b = tokens(left), tokens(right)
    return len(a & b) / len(a | b) if a and b else 0.0


def review_reason(record: dict[str, Any], state: dict[str, Any]) -> str | None:
    if re.fullmatch(r"\d{4}_\d+(?:v\d+)?", record["id"]) and paper_key(record["paper"]) != record["id"]:
        return "source_version_mismatch"
    title = record.get("paper", {}).get("title", "")
    for other in state["papers"].values():
        if other.get("id") == record.get("id") or other.get("status") != "published":
            continue
        if title_similarity(title, other.get("paper", {}).get("title", "")) >= 0.82:
            return f"Potential duplicate of {other['id']}"
    return None


def compact_text(text: str, max_chars: int) -> str:
    # 1. 꼬리 자르기: 영양가 없는 References(참고문헌) 및 Appendix 통째로 날리기
    # 정규식: 줄바꿈 뒤에 숫자가 붙을 수도 있는 References/Bibliography 탐색 (문서 후반부 50% 이후만 적용)
    ref_match = re.search(r'\n(?:[0-9]+\.?\s*)?(?:References|REFERENCES|Bibliography|BIBLIOGRAPHY)\s*\n', text)
    if ref_match and ref_match.start() > len(text) * 0.5:
        text = text[:ref_match.start()]
        
    if len(text) <= max_chars:
        return text
        
    # 2. 스마트 3단 절삭: 서론(35%) + 본론(핵심 방법론 35%) + 결론(30%) 살리기
    part_1 = int(max_chars * 0.35)
    part_2 = int(max_chars * 0.35)
    part_3 = max_chars - part_1 - part_2
    
    opening = text[:part_1]
    
    middle_start = (len(text) // 2) - (part_2 // 2)
    middle = text[middle_start:middle_start + part_2]
    
    closing = text[-part_3:]
    
    return opening + "\n\n[...문맥 생략 (Introduction 끝)...]\n\n" + middle + "\n\n[...문맥 생략 (Methodology 끝)...]\n\n" + closing


def download_pdf_text(paper: dict[str, Any]) -> str:
    url = paper["pdf_link"]
    if not url.endswith(".pdf"):
        url += ".pdf"
    request = Request(url, headers={"User-Agent": "arxiv-translator/1.0"})
    with urlopen(request, timeout=30) as response:
        payload = response.read()
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as handle:
        handle.write(payload)
        pdf_path = Path(handle.name)
    try:
        reader = PdfReader(str(pdf_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    finally:
        pdf_path.unlink(missing_ok=True)


def prompt_for(paper: dict[str, Any], paper_text: str) -> str:
    return f"""너는 신뢰할 수 있는 AI 연구 해설자다. 아래 arXiv 논문 발췌만을 근거로 한국어 Markdown 해설을 작성해라. 원문에 없는 실험 수치나 주장을 만들지 마라.

출력의 첫 줄은 반드시 논문의 영어 제목을 자연스러운 한국어로 완벽하게 번역하여 `# 한국어 제목` 형식으로 작성해야 한다. (영어 그대로 출력 금지).
둘째 줄에는 카드 부제목으로 쓸 수 있도록, 제목을 반복하지 않고 핵심 기여를 요약한 25~70자 한국어 한 문장을 `> 한줄요약: ...` 형식으로 작성해라.
인사말, 역할 소개, 요청을 받았다는 말은 절대 쓰지 마라.

반드시 다음 H2 섹션을 포함해라:
## ✨ 3줄 핵심 요약
## 📖 쉽게 풀어쓴 1분 핵심
## 🎯 배경 및 문제점
## 💡 핵심 기술 및 아키텍처
## 📊 실험 결과 분석
## 🌍 세상에 미치는 영향 & 실무 적용 사례

실험 결과는 과제·모델·비교 기준·지표와 함께 적고 %와 %p를 구분해라. 발췌에 보이는 표·그림 번호만 적고 근거가 없으면 미기재로 표시해라.
서로 다른 조건에서 나온 수치를 합치지 마라. 마지막 절은 '적용 한계'와 '실무 제안'으로 구분해 검증할 조건을 하나 제시해라. 홍보 문구와 근거 없는 도입 권고는 빼라.

논문 정보
- 제목: {paper['title']}
- 저자: {', '.join(paper['authors'])}
- 발행일: {paper['published'][:10]}
- PDF: {paper['pdf_link']}

논문 발췌
{paper_text}
"""


def is_fatal_billing_error(error: Any) -> bool:
    """Detect non-transient billing/quota/auth errors that should stop the batch immediately."""
    msg = str(error).lower()
    patterns = (
        "prepayment",
        "credits are depleted",
        "paymentrequired",
        "api_key_invalid",
        "invalid api key",
        "permission_denied",
    )
    return bool(re.search(r"^(?:401|402|403)\b", msg)) or any(pattern in msg for pattern in patterns)


def public_error_code(error: Any) -> str:
    """Allow only fixed diagnostics in public artifacts, logs and notifications."""
    message = str(error).lower()
    if isinstance(error, cost_guard.BudgetStop):
        return "budget_guard_stop"
    if "api_key_invalid" in message or "invalid api key" in message or "permission_denied" in message:
        return "access_denied"
    if "429" in message:
        return "rate_limited"
    if is_fatal_billing_error(error):
        return "billing_or_quota"
    if isinstance(error, TimeoutError) or "timed out" in message:
        return "timeout"
    if isinstance(error, ValueError):
        return "invalid_data"
    if isinstance(error, OSError):
        return "io_failure"
    return "operation_failed"


def fetch_related_links(paper: dict[str, Any]) -> str:
    """Use the versioned primary source, not search-provider redirect paths."""
    match = re.fullmatch(r"https://arxiv\.org/pdf/(\d{4}\.\d{4,5}v\d+)(?:\.pdf)?", paper.get("pdf_link", ""))
    if not match:
        return ""
    return f"\n\n> **원문 확인** [arXiv 초록과 버전 기록](https://arxiv.org/abs/{match[1]})\n"


def validated_panel(raw):
    try:
        rows = json.loads(raw)
    except (TypeError, ValueError):
        return ""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 3:
        return ""
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                                for k in ("author", "role", "avatar", "content")):
            return ""
    return json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")


def make_client(api_key):
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(attempts=1)))


def metered_generate(client, purpose, state, **kwargs):
    response, usage = cost_guard.invoke(
        client, purpose, read_usage=read_usage, input_rate=INPUT_USD_PER_MILLION,
        output_rate=OUTPUT_USD_PER_MILLION, **kwargs)
    charge_response(state, usage)
    return response


def generate_ai_comments(client: genai.Client, markdown: str, state) -> tuple[str, dict[str, Any]]:
    prompt = f"""너는 세계 최고 수준의 AI 연구자, 엔지니어, 대학원생들이 모인 익명 커뮤니티의 봇이다.
아래 논문 요약을 읽고, 3개의 각기 다른 페르소나가 논문을 두고 티키타카(토론)하는 리플 3개를 작성해라.
반드시 아래 JSON 배열 형식으로만 출력해라 (Markdown 코드블록 없이 순수 JSON만).

[
  {{ "author": "깐깐한 교수님", "avatar": "🧑‍🔬", "role": "AI Researcher", "content": "..." }},
  {{ "author": "판교 10년차 ML엔지니어", "avatar": "👨‍💻", "role": "ML Engineer", "content": "..." }},
  {{ "author": "트렌드에 미친 대학원생", "avatar": "🎓", "role": "Ph.D Student", "content": "..." }}
]

각자 실험 조건, 적용 한계, 재현할 때 확인할 점을 하나씩 질문하라. 요약 밖 수치, 경험담, 과장, 도입 권고는 쓰지 마라.

논문 요약:
{markdown}"""
    response = metered_generate(client, "comments", state,
        model=MODEL, contents=prompt, config=types.GenerateContentConfig(
            max_output_tokens=800,
            temperature=0.8,
            response_mime_type="application/json"
        )
    )
    return (response.text or "").strip(), read_usage(response)


def daily_meter(state):
    today = datetime.now(timezone.utc).date().isoformat()
    if state.get("daily_usage", {}).get("date") != today:
        state["daily_usage"] = {"date": today, "estimated_usd": 0.0, "publications": 0}
    return state["daily_usage"]


def charge_response(state, usage):
    add_usage(state.setdefault("usage_total", empty_usage()), usage)
    meter = daily_meter(state)
    meter["estimated_usd"] = round(meter["estimated_usd"] + usage["estimated_usd"], 8)


def generate_markdown(paper: dict[str, Any], full_text: str, *, state, report=None, claim_notes=None) -> tuple[str, dict[str, Any]]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    client = make_client(api_key)
    attempts = ((PRIMARY_INPUT_CHARS, 2048), (FALLBACK_INPUT_CHARS, 1024))
    usage = empty_usage()

    def account(delta):
        add_usage(usage, delta)
        if report is not None:
            add_usage(report["usage"], delta)

    def can_call():
        return daily_meter(state)["estimated_usd"] < DAILY_BUDGET_USD

    errors: list[str] = []

    for chars, output_tokens in attempts:
        if not can_call():
            errors.append("daily_budget_reached")
            break
        def timeout_handler(signum: int, frame: Any) -> None:
            raise TimeoutError("Gemini request exceeded 90 seconds")

        signal.signal(signal.SIGALRM, timeout_handler)
        signal.alarm(REQUEST_TIMEOUT_SECONDS)
        try:
            response = metered_generate(client, "paper", state,
                model=MODEL,
                contents=prompt_for(paper, compact_text(full_text, chars)),
                config=types.GenerateContentConfig(
                    max_output_tokens=output_tokens,
                ),
            )
            account(read_usage(response))
            markdown = response.text or ""
            holds, notes = assess_claims(markdown, full_text)
            if holds:
                raise ClaimReview(*holds)
            try:
                validate_markdown(markdown)
            except ValueError as e:
                if "sufficiently Korean" in str(e) and can_call():
                    retry_prompt = f"다음 논문 제목을 한국어로 자연스럽게 번역하라. 제목만 텍스트로 출력하라.\n\n{paper['title']}"
                    retry_response = metered_generate(client, "title_retry", state,
                        model=MODEL, contents=retry_prompt, config=types.GenerateContentConfig(max_output_tokens=64)
                    )
                    account(read_usage(retry_response))
                    new_title = (retry_response.text or "").strip().lstrip("#").strip()
                    if not new_title:
                        raise ValueError("empty translated title")
                    if new_title:
                        lines = markdown.splitlines()
                        lines[0] = f"# {new_title}"
                        markdown = "\n".join(lines)
                        validate_markdown(markdown)
                else:
                    raise e
            
                
            # A title retry changes just the first line. Check that replacement too.
            if markdown != response.text:
                holds, notes = assess_claims(markdown, full_text)
                if holds:
                    raise ClaimReview(*holds)
            if claim_notes is not None:
                claim_notes[:] = notes
            # Programmatically inject the original paper info block
            metadata_block = f"\n> **원본 논문 정보**\n> - **제목:** {paper['title']}\n> - **저자:** {', '.join(paper['authors'])}\n> - **발행일:** {paper['published'][:10]}\n> - **PDF 링크:** [{paper['title']}]({paper['pdf_link']})\n\n"
            lines = markdown.splitlines()
            if lines and lines[0].startswith("# "):
                markdown = lines[0] + "\n" + metadata_block + "\n".join(lines[1:])
            else:
                markdown = metadata_block + markdown
                
            try:
                related_links = fetch_related_links(paper)
                if related_links:
                    markdown += related_links
            except Exception as e:
                print("Failed to append related links:", public_error_code(e))
                
            try:
                if not can_call():
                    return markdown, usage
                comments_json, comments_usage = generate_ai_comments(client, markdown, state)
                account(comments_usage)
                comments_json = validated_panel(comments_json)
                if comments_json:
                    markdown += f"\n\n<script type=\"application/json\" id=\"ai-comments\">\n{comments_json}\n</script>\n"
            except cost_guard.BudgetStop:
                if report is not None:
                    report["budget_reached"] = True
            except Exception as e:
                print("Failed to generate comments:", public_error_code(e))

            return markdown, usage
        except (cost_guard.BudgetStop, ClaimReview):
            raise
        except Exception as error:  # preserve both attempts in the persistent queue
            errors.append(str(error))
            if is_fatal_billing_error(error):
                raise
            if "429" in str(error):
                break
        finally:
            signal.alarm(0)
    raise RuntimeError(" | ".join(errors))


def translate_titles(state: dict[str, Any]) -> dict[str, Any]:
    """Translate legacy titles in one inexpensive API request; never overwrite a valid title."""
    candidates = [
        record for record in state["papers"].values()
        if record.get("status") == "published"
        and not record.get("reviewed_on")
        and not is_korean_title(record.get("korean_title", ""))
    ]
    candidates = candidates[:20]
    usage = empty_usage()
    if not candidates:
        return usage

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    source = {record["id"]: record["paper"]["title"] for record in candidates}
    prompt = f"""아래 arXiv 논문 제목을 자연스러운 한국어 제목으로 번역하라.
입력 id를 키, 번역 제목을 값으로 하는 JSON 객체만 출력하라. 제목의 영어 단어·제품명·고유명사도 모두 자연스러운 한글 음역 또는 번역으로 바꿔라. AI·LLM·GPT·GEAR 같은 통용 약어만 영어로 남길 수 있다.

{json.dumps(source, ensure_ascii=False)}
"""
    client = make_client(api_key)
    response = metered_generate(client, "legacy_titles", state,
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(max_output_tokens=2048, response_mime_type="application/json"),
    )
    usage = read_usage(response)
    try:
        response_titles = json.loads(response.text or "{}")
    except json.JSONDecodeError as error:
        raise RuntimeError("title translation did not return JSON") from error
    translated = {
        record_id: title.strip().lstrip("# ").strip()
        for record_id, title in response_titles.items()
        if record_id in state["papers"] and isinstance(title, str) and is_korean_title(title.strip().lstrip("# ").strip())
    }
    missing = [record["id"] for record in candidates if record["id"] not in translated]
    # A batch response can retain product names despite its instructions. Retry
    # only those titles with a stricter, isolated prompt instead of weakening
    # the publication rule for every future post.
    for record in candidates:
        if record["id"] not in missing:
            continue
        retry_prompt = f"""다음 논문 제목을 한국어 카드 제목으로 번역하라. 영어 알파벳을 단 한 글자도 쓰지 마라. 제품명과 고유명사도 한글로 음역하라. 예: Qwen은 큐원, Claude는 클로드, Meta Llama는 메타 라마, VLM은 시각언어모델이다. 제목만 출력하라.

{record['paper']['title']}
"""
        retry_response = metered_generate(client, "legacy_title_retry", state,
            model=MODEL,
            contents=retry_prompt,
            config=types.GenerateContentConfig(max_output_tokens=128),
        )
        add_usage(usage, read_usage(retry_response))
        lines = (retry_response.text or "").strip().splitlines()
        title = lines[0].lstrip("# ").strip() if lines else ""
        if is_korean_title(title):
            translated[record["id"]] = title
    missing = [record["id"] for record in candidates if record["id"] not in translated]
    if missing:
        raise RuntimeError(f"title translation validation failed after strict retries: {', '.join(missing)}")
    for record in candidates:
        record["korean_title"] = translated[record["id"]]
        record["updated_at"] = now_iso()
    return usage


def audit_card_copy(state: dict[str, Any]) -> dict[str, Any]:
    """Audit at most 20 cards per explicit invocation; continue after the last saved ID."""
    ids = sorted(key for key, item in state["papers"].items() if item.get("status") == "published" and not item.get("reviewed_on"))
    cursor = state.get("card_audit_cursor", "")
    batch = [key for key in ids if key > cursor][:20]
    records = [state["papers"][key] for key in batch]
    if not records:
        state["card_audit_cursor"] = ""
        return empty_usage()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    source = {record["id"]: record["paper"]["title"] for record in records}
    prompt = f"""아래 arXiv 논문 목록의 카드 문구를 한국어로 교정하라. JSON 객체만 출력한다.
각 id 값은 {{"title":"대제목", "subtitle":"짧은 한국어 부제목"}} 형식이다.
규칙: 영어 단어·고유명사는 한글로 번역/음역하고 AI, LLM, GPT, GEAR만 영어로 남긴다. 모델 번호와 수치는 반드시 아라비아 숫자로 보존한다(예: Claude 3.5는 클로드 3.5, Meta Llama 3는 메타 라마 3). 숫자를 삼·점·오처럼 한글로 쓰지 않는다. 부제목은 제목을 반복하지 않는 1문장, 25~70자, 자연스러운 한국어다.

{json.dumps(source, ensure_ascii=False)}
"""
    client = make_client(api_key)
    response = metered_generate(client, "card_audit", state,
        model=MODEL, contents=prompt,
        config=types.GenerateContentConfig(max_output_tokens=3072, response_mime_type="application/json"),
    )
    usage = read_usage(response)
    try:
        copy = json.loads(response.text or "{}")
    except json.JSONDecodeError as error:
        raise RuntimeError("card quality audit did not return JSON") from error
    invalid = []
    for record in records:
        item = copy.get(record["id"], {})
        title, subtitle = item.get("title", "").strip(), item.get("subtitle", "").strip()
        if not is_korean_title(title) or not is_korean_card_subtitle(subtitle):
            invalid.append(record["id"])
            continue
        record["korean_title"] = title
        record["korean_subtitle"] = subtitle
        record["updated_at"] = now_iso()
    # Retry only malformed card copy with a tiny isolated request. This keeps
    # the quality bar strict without rejecting an otherwise useful batch.
    for record_id in invalid[:]:
        record = next(record for record in records if record["id"] == record_id)
        retry = metered_generate(client, "card_retry", state,
            model=MODEL,
            contents=f"""다음 논문 제목의 한국어 카드 문구를 JSON으로만 작성하라: {{"title":"...","subtitle":"..."}}. 영어 알파벳 금지(AI·LLM·GPT·GEAR 제외). Qwen2는 큐원2, Claude 3.5는 클로드 3.5처럼 숫자는 반드시 아라비아 숫자로 유지한다. 부제목은 25~70자 한국어 한 문장이다.\n\n{record['paper']['title']}""",
            config=types.GenerateContentConfig(max_output_tokens=256, response_mime_type="application/json"),
        )
        add_usage(usage, read_usage(retry))
        try:
            item = json.loads(retry.text or "{}")
        except json.JSONDecodeError:
            continue
        title, subtitle = item.get("title", "").strip(), item.get("subtitle", "").strip()
        if is_korean_title(title) and is_korean_card_subtitle(subtitle):
            record["korean_title"], record["korean_subtitle"] = title, subtitle
            record["updated_at"] = now_iso()
            invalid.remove(record_id)
    # Deterministic final guard for model-version names; never publish a card
    # with a spelled-out version merely because a formatter ignored the prompt.
    number_words = {"큐원투": "큐원2", "삼 점 오": "3.5", "메타 라마 삼": "메타 라마 3"}
    for record_id in invalid[:]:
        record = next(record for record in records if record["id"] == record_id)
        title = record.get("korean_title", "")
        for before, after in number_words.items():
            title = title.replace(before, after)
        subtitle = "이 연구의 핵심 문제와 해결 접근을 간결하게 해설합니다."
        if is_korean_title(title) and is_korean_card_subtitle(subtitle):
            record["korean_title"], record["korean_subtitle"] = title, subtitle
            record["updated_at"] = now_iso()
            invalid.remove(record_id)
    if invalid:
        raise RuntimeError(f"card quality validation failed for: {', '.join(invalid)}")
    state["card_audit_cursor"] = batch[-1] if batch[-1] != ids[-1] else ""
    return usage


def retry_at(attempts: int) -> str:
    minutes = min(24 * 60, 30 * (2 ** max(0, attempts - 1)))
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def next_scheduled_at() -> str:
    """GitHub cron schedule: every SCHEDULE_HOURS hours on the hour, expressed in UTC."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return (now + timedelta(hours=SCHEDULE_HOURS - (now.hour % SCHEDULE_HOURS))).isoformat()


def usage_snapshot(state):
    """Legacy lifetime totals and ledger coverage are different time windows."""
    ledger = cost_guard.load()
    date = cost_guard.today()
    totals = cost_guard.summary(ledger, date)
    day = ledger["days"].get(date, {})
    meter = state.get("daily_usage", {})
    metered = day.get("usd", 0)
    return {
        "usage_total": state.get("usage_total", empty_usage()),
        "cost_snapshot": {
            "date_utc": date,
            "tracking_from_utc": ledger.get("tracking_from_utc"),
            "day_estimated_usd": metered,
            "day_held_usd": day.get("held", 0),
            "day_attempts": totals["attempts"],
            "day_unknown": totals["today_unknown"],
            "month_including_holds_usd": totals["monthly"],
            "month_unknown": totals["unknown"],
            "state_minus_ledger_usd": round(meter["estimated_usd"] - metered, 8)
                if meter.get("date") == date and "estimated_usd" in meter else None,
        },
    }


def save_editorial_state(state):
    # A comparison, dossier or briefing is not a paper publication. Preserve
    # the last paper run, retry times, and traffic collection timestamps.
    status = read_archive(STATUS_PATH)
    insights = read_archive(INSIGHTS_PATH)
    status.update(usage_snapshot(state))
    insights["overview"]["estimated_total_usd"] = round(status["usage_total"]["estimated_usd"], 4)
    atomic_json_write(STATE_PATH, state)
    atomic_json_write(STATUS_PATH, status)
    atomic_json_write(INSIGHTS_PATH, insights)


def status_payload(state: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    retry_times = [
        record.get("next_retry_at") for record in state["papers"].values()
        if record.get("status") == "retry" and record.get("next_retry_at")
    ]
    return {
        "last_run": report,
        "last_publication_run": state.get("last_publication_run", report),
        "published_count": len(load_json(METADATA_PATH, [])),
        "retry_count": sum(record.get("status") == "retry" for record in state["papers"].values()),
        "review_count": sum(record.get("status") == "review" for record in state["papers"].values()),
        "next_retry_at": min(retry_times) if retry_times else None,
        "next_scheduled_at": next_scheduled_at(),
        "schedule_hours": SCHEDULE_HOURS,
        **usage_snapshot(state),
        "pricing": {
            "input_usd_per_million": INPUT_USD_PER_MILLION,
            "output_usd_per_million": OUTPUT_USD_PER_MILLION,
            "note": "Estimate from Gemini response token metadata; AI Studio billing is authoritative.",
        },
    }


def generate_paper_showdown(force: bool = False, count: int = 1) -> dict[str, Any]:
    """Generate one or more deeply grounded head-to-head VS comparisons between matched recent papers."""
    count = max(1, min(6, int(count)))
    last_result: dict[str, Any] = {"skipped": True}
    for _ in range(count):
        last_result = _generate_single_paper_showdown(force=force)
        if last_result.get("skipped"):
            break
    return last_result


def _generate_single_paper_showdown(force: bool = False) -> dict[str, Any]:
    """Generate a single head-to-head VS comparison between two matched recent papers."""
    state = load_state()
    state.setdefault("usage_total", empty_usage())
    items = load_json(METADATA_PATH, [])
    if not items:
        rebuild_metadata(state)
        items = load_json(METADATA_PATH, [])

    existing_doc = load_json(SHOWDOWNS_PATH, {
        "algorithm_version": "paper-showdown-v1",
        "updated_at": now_iso(),
        "showdowns": [],
    })
    showdowns: list[dict[str, Any]] = existing_doc.get("showdowns", [])
    today_str = datetime.now(timezone.utc).date().isoformat()
    if not force and showdowns and str(showdowns[0].get("generated_at", ""))[:10] == today_str:
        print("Showdown already generated today; skipping.")
        return {"skipped": True}

    match = select_best_showdown_pair(items, showdowns, pool_size=140)
    if not match:
        print("No suitable showdown pair found.")
        return {"skipped": True, "reason": "no_pair"}
    paper_a, paper_b, shared_kw = match

    md_a = (CONTENT_DIR / paper_a["filename"]).read_text(encoding="utf-8")[:4600]
    md_b = (CONTENT_DIR / paper_b["filename"]).read_text(encoding="utf-8")[:4600]

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    prompt = f"""너는 한국어 AI 리서치 매거진 'ArXiv Research Desk'의 수석 ML 아키텍트 겸 에디터다.
아래 두 편의 최신 AI 논문 해설 전문을 읽고, 실무 엔지니어와 연구자가 **"둘 중 무엇이 어떻게 다르고, 우리 팀에는 어떤 접근법이 맞는지"** 1분 만에 판단할 수 있는 **심층 VS 비교전**을 작성해라.

[엄격한 규칙]
1. 반드시 아래 제공된 두 논문 본문에 실제로 등장한 기법·구조·실험 수치·한계만 근거로 작성해라.
2. 본문에 없는 수치나 벤치마크 결과를 절대 지어내지 마라. 한쪽 논문에 해당 항목 수치가 없으면 솔직하게 "원문 미기재" 또는 정성적 차이로 표기해라.
3. 겉핥기 일반론을 피하고, 두 논문의 **구체적 설계 갈림길과 실무 트레이드오프**를 날카롭게 대비시켜라.

순수 JSON 객체만 출력해라:
{{
  "title": "두 논문의 핵심 대결 구도를 한눈에 보여주는 임팩트 있는 한국어 제목 (38자 이내)",
  "question": "실무자·연구자가 실제로 부딪히는 핵심 딜레마 질문 1문장",
  "paper_a_pitch": "논문 A의 핵심 설계 철학과 승부수 1문장",
  "paper_b_pitch": "논문 B의 핵심 설계 철학과 승부수 1문장",
  "matrix": [
    {{"criterion": "핵심 접근법", "paper_a": "구체적 기술 요약 (60자 내외)", "paper_b": "구체적 기술 요약 (60자 내외)"}},
    {{"criterion": "성능·효율성 근거", "paper_a": "본문 실험 근거 (60자 내외)", "paper_b": "본문 실험 근거 (60자 내외)"}},
    {{"criterion": "구현·도입 난이도", "paper_a": "실무 적용 관점 (60자 내외)", "paper_b": "실무 적용 관점 (60자 내외)"}},
    {{"criterion": "결정적 한계·주의점", "paper_a": "약점/리스크 (60자 내외)", "paper_b": "약점/리스크 (60자 내외)"}}
  ],
  "verdict_a": "논문 A 접근법을 선택해야 하는 구체적 팀/상황 1~2문장",
  "verdict_b": "논문 B 접근법을 선택해야 하는 구체적 팀/상황 1~2문장",
  "synthesis": "두 논문이 나란히 보여주는 이 분야의 다음 진화 방향 2문장"
}}

공통 키워드: {", ".join(shared_kw)}

=== [논문 A] id={paper_a['id']} / 제목={paper_a['korean_title']} ===
{md_a}

=== [논문 B] id={paper_b['id']} / 제목={paper_b['korean_title']} ===
{md_b}
"""

    if daily_meter(state)["estimated_usd"] >= DAILY_BUDGET_USD:
        print("Editorial generation skipped: daily estimate reached")
        return {"skipped": True, "reason": "daily_budget_reached"}
    client = make_client(api_key)
    response = metered_generate(client, "showdown", state,
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=2048,
            temperature=0.35,
            response_mime_type="application/json",
        ),
    )
    usage = read_usage(response)

    raw = json.loads(response.text or "{}")
    matrix = [
        {
            "criterion": str(row.get("criterion", "")).strip(),
            "paper_a": str(row.get("paper_a", "")).strip(),
            "paper_b": str(row.get("paper_b", "")).strip(),
        }
        for row in raw.get("matrix", [])[:5]
        if row.get("criterion") and row.get("paper_a") and row.get("paper_b")
    ]
    if not raw.get("title") or len(matrix) < 3:
        raise RuntimeError("paper showdown response missing required comparison fields")

    showdown_id = f"vs-{today_str}-{len(showdowns) + 1:02d}"
    entry = {
        "id": showdown_id,
        "generated_at": now_iso(),
        "topic": paper_a.get("topic", "AI 연구"),
        "shared_keywords": shared_kw,
        "title": str(raw["title"]).strip(),
        "question": str(raw.get("question", "")).strip(),
        "paper_a_id": paper_a["id"],
        "paper_b_id": paper_b["id"],
        "paper_a_title": paper_a["korean_title"],
        "paper_b_title": paper_b["korean_title"],
        "paper_a_pitch": str(raw.get("paper_a_pitch", "")).strip(),
        "paper_b_pitch": str(raw.get("paper_b_pitch", "")).strip(),
        "matrix": matrix,
        "verdict_a": str(raw.get("verdict_a", "")).strip(),
        "verdict_b": str(raw.get("verdict_b", "")).strip(),
        "synthesis": str(raw.get("synthesis", "")).strip(),
        "usage": usage,
    }

    updated_list = [entry] + [s for s in showdowns if s.get("id") != showdown_id]
    atomic_json_write(SHOWDOWNS_PATH, {
        "algorithm_version": "paper-showdown-v1",
        "updated_at": now_iso(),
        "showdowns": updated_list[:24],
    })
    save_editorial_state(state)
    notify_telegram(f"⚖️ [논문 대조 분석] {entry['title']}", f"{SITE_URL}/#showdowns")
    print("Paper showdown generated:", showdown_id, json.dumps(usage, ensure_ascii=False))
    return entry


def extract_arxiv_figure_url(paper_id: str, timeout: int = 8) -> str | None:
    """Extract the primary architecture/overview Figure URL from arXiv official HTML (0 API cost)."""
    import urllib.request
    from urllib.parse import urljoin

    arxiv_id = str(paper_id).strip().replace("_", ".")
    if not re.match(r"^\d{4}\.\d+(?:v\d+)?$", arxiv_id):
        return None
    html_url = f"https://arxiv.org/html/{arxiv_id}"
    try:
        req = urllib.request.Request(
            html_url,
            headers={"User-Agent": "ArXivResearchDesk/1.2 (+https://arxiv-ai-blog.vercel.app)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            html = resp.read(280_000).decode("utf-8", errors="ignore")
    except Exception:
        return None

    bad_tokens = (
        "static.arxiv.org",
        "arxiv-logo",
        "logo",
        "icon",
        "orcid",
        "badge",
        "mark.",
        "avatar",
        "github",
        "twitter",
        "huggingface",
        "data:image",
        "cc-by",
    )
    good_tokens = (
        "fig1",
        "figure1",
        "figure_1",
        "fig_1",
        "overview",
        "arch",
        "framework",
        "method",
        "pipeline",
        "teaser",
        "main",
        "model",
        "system",
        "x1.png",
    )

    def _clean_src(raw_src: str) -> str | None:
        src = raw_src.strip()
        low = src.lower()
        if not src or any(tok in low for tok in bad_tokens):
            return None
        if not re.search(r"\.(?:png|jpg|jpeg|webp)(?:\?|$)", low):
            return None
        if low.startswith(("http://", "https://")):
            return src
        if src.startswith(f"{arxiv_id}/"):
            return f"https://arxiv.org/html/{src}"
        return urljoin(f"https://arxiv.org/html/{arxiv_id}/", src)

    candidates: list[tuple[int, str]] = []
    figures = re.findall(r"<figure[^>]*>([\s\S]*?)</figure>", html, re.IGNORECASE)
    for idx, fig in enumerate(figures[:8]):
        for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', fig, re.IGNORECASE):
            resolved = _clean_src(m.group(1))
            if not resolved:
                continue
            low = resolved.lower()
            score = 100 - idx * 8
            if any(tok in low for tok in good_tokens):
                score += 30
            candidates.append((score, resolved))

    if not candidates:
        for idx, m in enumerate(re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', html, re.IGNORECASE)):
            if idx >= 12:
                break
            resolved = _clean_src(m.group(1))
            if not resolved:
                continue
            low = resolved.lower()
            score = 50 - idx * 4
            if any(tok in low for tok in good_tokens):
                score += 25
            candidates.append((score, resolved))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def backfill_figures(limit: int = 200, retry_empty: bool = False) -> dict[str, int]:
    """Backfill verified arXiv HTML Figure 1 URLs into durable state and rebuild metadata (0 API cost)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    state = load_state()
    state.setdefault("usage_total", empty_usage())
    items = load_json(METADATA_PATH, [])
    if not items:
        rebuild_metadata(state)
        items = load_json(METADATA_PATH, [])

    # Prioritize papers featured in dossiers, showdowns, weekly briefings, code lab, and newest papers
    priority_ids: list[str] = []
    seen: set[str] = set()
    def _push(pid: str) -> None:
        if pid and pid not in seen:
            seen.add(pid)
            priority_ids.append(pid)

    for d in load_json(DOSSIERS_PATH, {}).get("dossiers", []):
        for pid in d.get("paper_ids", []):
            _push(str(pid))
    for s in load_json(SHOWDOWNS_PATH, {}).get("showdowns", []):
        _push(str(s.get("paper_a_id", "")))
        _push(str(s.get("paper_b_id", "")))
    for b in load_json(WEEKLY_BRIEFINGS_PATH, {}).get("briefings", []):
        for mr in b.get("must_reads", []):
            _push(str(mr.get("paper_id", "")))
    for it in items:
        if it.get("github_url") or it.get("institution"):
            _push(str(it["id"]))
        if len(priority_ids) >= limit:
            break
    for it in items:
        _push(str(it["id"]))
        if len(priority_ids) >= limit + 100:
            break

    targets = [
        pid for pid in priority_ids
        if pid in state["papers"]
        and state["papers"][pid].get("status") == "published"
        and (
            not state["papers"][pid].get("figure_checked")
            or (retry_empty and not state["papers"][pid].get("figure_url"))
        )
    ][:limit]

    found = 0
    checked = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(extract_arxiv_figure_url, state["papers"][pid].get("source_id", pid)): pid for pid in targets}
        for fut in as_completed(futs):
            pid = futs[fut]
            fig = None
            try:
                fig = fut.result()
            except Exception:
                fig = None
            rec = state["papers"][pid]
            rec["figure_checked"] = True
            if fig:
                rec["figure_url"] = fig
                found += 1
            checked += 1

    if checked > 0:
        rebuild_metadata(state)
        atomic_json_write(STATE_PATH, state)
    print(f"Figure backfill complete: checked={checked}, found={found}")
    return {"checked": checked, "found": found}


def generate_deep_dossier(force: bool = False, count: int = 1) -> dict[str, Any] | None:
    """Generate one or more Deep Dossier special issues across distinct surging AI topics."""
    count = max(1, min(6, int(count)))
    last_entry: dict[str, Any] | None = None
    for _ in range(count):
        last_entry = _generate_single_deep_dossier(force=force)
        if last_entry is None:
            break
    return last_entry


def _generate_single_deep_dossier(force: bool = False) -> dict[str, Any] | None:
    """Generate a single Deep Dossier special issue synthesizing 6-8 papers on one surging topic."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is required for deep dossier generation.")

    state = load_state()
    state.setdefault("usage_total", empty_usage())
    items = load_json(METADATA_PATH, [])
    if len(items) < 8:
        print("Not enough papers for deep dossier.")
        return None

    existing_doc = load_json(DOSSIERS_PATH, {"algorithm_version": "deep-dossier-v1", "dossiers": []})
    dossiers = existing_doc.get("dossiers", [])
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not force and dossiers and str(dossiers[0].get("generated_at", "")).startswith(today_str[:7]):
        # Biweekly guard: skip if one was generated in the last 10 days
        try:
            last_dt = datetime.fromisoformat(str(dossiers[0]["generated_at"]).replace("Z", "+00:00"))
            if (datetime.now(timezone.utc) - last_dt).days < 10:
                print(f"Recent deep dossier already exists ({dossiers[0].get('id')}); skipping.")
                return dossiers[0]
        except Exception:
            pass

    recent_topics = {d.get("topic") for d in dossiers[:6]}
    recent_pool = items[:320]
    topic_buckets: dict[str, list[dict[str, Any]]] = {}
    for p in recent_pool:
        t = str(p.get("topic", "AI 연구"))
        topic_buckets.setdefault(t, []).append(p)

    ranked_topics = sorted(
        [(t, b) for t, b in topic_buckets.items() if len(b) >= 5],
        key=lambda kv: (0 if kv[0] in recent_topics else 1, len(kv[1])),
        reverse=True,
    )
    if not ranked_topics:
        ranked_topics = sorted(topic_buckets.items(), key=lambda kv: len(kv[1]), reverse=True)
    chosen_topic, bucket = ranked_topics[0]
    selected = sorted(
        bucket,
        key=lambda x: (
            1 if x.get("github_url") else 0,
            1 if x.get("institution") else 0,
            int((x.get("quality") or {}).get("score", 85)),
            str(x.get("published", "")),
        ),
        reverse=True,
    )[:7]

    snippets = []
    for p in selected:
        md_path = CONTENT_DIR / p["filename"]
        excerpt = md_path.read_text(encoding="utf-8")[:1200] if md_path.exists() else p.get("korean_subtitle", "")
        snippets.append(f"=== id={p['id']} | 제목={p['korean_title']} | 발행={p.get('published')} ===\n{excerpt}")

    issue_no = len(dossiers) + 1
    dossier_id = f"dossier-{today_str}-{issue_no:02d}"
    joined_snippets = "\n\n".join(snippets)

    prompt = f"""너는 한국어 AI 리서치 매거진 'ArXiv Research Desk'의 편집장이다.
아래 '{chosen_topic}' 분야의 최신 대표 논문 {len(selected)}편을 종합해, 독자가 5분 만에 이 분야의 구조적 지형도를 꿰뚫을 수 있는 **에디토리얼 특집 리포트(Deep Dossier)**를 작성하라.

[엄격 규칙]
1. 반드시 아래 제공된 {len(selected)}편의 논문 id와 실제 내용만 근거로 작성한다. 없는 수치나 논문을 지어내지 말 것.
2. 단순 나열 금지. 논문들 사이의 구조적 흐름(3대 전환점)과 실무 팀의 도입 체크리스트, 입문→최전선 4단계 필독 코스를 설계하라.
3. JSON만 출력하라.

[출력 JSON 스키마]
{{
  "title": "특집호 메인 제목 (28자 이내, 매거진 헤드라인 톤)",
  "subtitle": "부제 (55자 이내)",
  "executive_summary": "편집장 총평 3~4문장 (이 주제가 지금 왜 중요한지, 핵심 전환점이 무엇인지)",
  "three_shifts": [
    {{"title": "구조적 변화 1 제목", "detail": "구체적 근거 포함 2~3문장", "paper_ids": ["id1", "id2"]}},
    {{"title": "구조적 변화 2 제목", "detail": "구체적 근거 포함 2~3문장", "paper_ids": ["id3", "id4"]}},
    {{"title": "구조적 변화 3 제목", "detail": "구체적 근거 포함 2~3문장", "paper_ids": ["id5"]}}
  ],
  "adoption_checklist": [
    "실무 팀 도입 체크포인트 1 (구체적 행동 지침)",
    "실무 팀 도입 체크포인트 2",
    "실무 팀 도입 체크포인트 3",
    "실무 팀 도입 체크포인트 4"
  ],
  "reading_course": [
    {{"step_label": "01 입문", "paper_id": "id", "note": "이 논문부터 읽어야 하는 이유 1문장"}},
    {{"step_label": "02 핵심 구조", "paper_id": "id", "note": "핵심 아키텍처 포인트 1문장"}},
    {{"step_label": "03 실전 검증", "paper_id": "id", "note": "벤치마크/성능 확인 포인트 1문장"}},
    {{"step_label": "04 최전선", "paper_id": "id", "note": "향후 확장 가능성 1문장"}}
  ]
}}

[대상 논문 {len(selected)}편]
{joined_snippets}
"""

    if daily_meter(state)["estimated_usd"] >= DAILY_BUDGET_USD:
        print("Editorial generation skipped: daily estimate reached")
        return None
    client = make_client(api_key)
    response = metered_generate(client, "dossier", state,
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=2400,
            temperature=0.35,
            response_mime_type="application/json",
        ),
    )
    usage = read_usage(response)

    raw = json.loads(response.text or "{}")
    valid_ids = {p["id"] for p in selected}
    shifts = []
    for sh in raw.get("three_shifts", [])[:3]:
        pids = [pid for pid in sh.get("paper_ids", []) if pid in valid_ids]
        if sh.get("title") and sh.get("detail"):
            shifts.append({
                "title": str(sh["title"]).strip(),
                "detail": str(sh["detail"]).strip(),
                "paper_ids": pids or [selected[0]["id"]],
            })
    course = []
    for step in raw.get("reading_course", [])[:4]:
        pid = str(step.get("paper_id", "")).strip()
        if pid in valid_ids and step.get("note"):
            course.append({
                "step_label": str(step.get("step_label", f"0{len(course) + 1}")).strip(),
                "paper_id": pid,
                "note": str(step["note"]).strip(),
            })
    checklist = [str(c).strip() for c in raw.get("adoption_checklist", [])[:4] if str(c).strip()]

    if not raw.get("title") or len(shifts) < 2:
        raise RuntimeError("deep dossier response missing required fields")

    entry = {
        "id": dossier_id,
        "issue_no": issue_no,
        "generated_at": now_iso(),
        "topic": chosen_topic,
        "paper_count": len(selected),
        "paper_ids": [p["id"] for p in selected],
        "title": str(raw["title"]).strip(),
        "subtitle": str(raw.get("subtitle", "")).strip(),
        "executive_summary": str(raw.get("executive_summary", "")).strip(),
        "three_shifts": shifts,
        "adoption_checklist": checklist,
        "reading_course": course,
        "usage": usage,
    }

    updated = [entry] + [d for d in dossiers if d.get("id") != dossier_id]
    atomic_json_write(DOSSIERS_PATH, {
        "algorithm_version": "deep-dossier-v1",
        "updated_at": now_iso(),
        "dossiers": updated[:18],
    })
    save_editorial_state(state)
    notify_telegram(f"🗞️ [특집 리포트 #{issue_no}] {entry['title']}", f"{SITE_URL}/#lab")
    print("Deep dossier generated:", dossier_id, json.dumps(usage, ensure_ascii=False))
    return entry


def rebuild_metadata(state: dict[str, Any]) -> None:
    records = published_records(state, CONTENT_DIR, METADATA_PATH)
    # Preserve the timestamp returned by arXiv for ordering; the displayed date
    # intentionally remains compact (YYYY-MM-DD).
    # Newest first in the UI; old publications remain in the archive forever.
    records.sort(key=lambda record: (record.get("paper", {}).get("published", ""), record.get("id", "")), reverse=True)
    items = []
    quality_items = []
    reviews = []
    for record in records:
        paper = record["paper"]
        source = (CONTENT_DIR / record["filename"]).read_text(encoding="utf-8")
        tags = classify_paper(paper, record, source)
        korean_title = record.get("korean_title", paper["title"])
        stored_subtitle = str(record.get("korean_subtitle", "")).strip()
        if not stored_subtitle or stored_subtitle == korean_title or not is_korean_card_subtitle(stored_subtitle):
            effective_subtitle = extract_korean_subtitle(source, korean_title)
        else:
            effective_subtitle = stored_subtitle
        effective_record = {**record, "korean_title": korean_title, "korean_subtitle": effective_subtitle}
        quality = assess_content_quality(effective_record, source)
        github_url = extract_github_url(source)
        institution = extract_institution(source, github_url)
        lens = extract_role_lenses(source, effective_subtitle)
        item = {
            "id": record["id"],
            "filename": record["filename"],
            "original_title": paper["title"],
            "korean_title": korean_title,
            "korean_subtitle": effective_subtitle,
            "published": paper.get("published", "")[:10],
            "authors": paper.get("authors", [])[:2],
            "tags": tags,
            "topic": tags[0],
            "reading_minutes": max(3, min(20, round(len(source) / 1_600))),
            # The detailed checks live in quality-report.json. Keep the UI
            # index compact because it is downloaded by every archive visitor.
            "quality": {"score": quality["score"], "status": quality["status"]},
            "lens": lens,
        }
        if record.get("source_id"):
            item["source_id"] = record["source_id"]
        if github_url:
            item["github_url"] = github_url
        if institution:
            item["institution"] = institution
        figure_url = str(record.get("figure_url") or "").strip()
        if figure_url:
            item["figure_url"] = figure_url
        items.append(item)
        audit = audit_article(item, source, REQUIRED_SECTIONS)
        reviews.append(inspect_draft(record, source, audit))
        quality_items.append({
            "audit": audit,
            "id": item["id"],
            "filename": item["filename"],
            "published": item["published"],
            "topic": item["topic"],
            **quality,
        })
    related_map = compute_tfidf_related_map(items, top_k=3)
    for item in items:
        item["related_ids"] = related_map.get(item["id"], [])
    validate_related(items)
    atomic_json_write(METADATA_PATH, items)
    quality_summary = {
        "total": len(quality_items),
        "ready": sum(item["status"] == "ready" for item in quality_items),
        "needs_review": sum(item["status"] == "needs_review" for item in quality_items),
        "average_score": round(sum(item["score"] for item in quality_items) / len(quality_items), 1) if quality_items else 0,
    }
    atomic_json_write(QUALITY_REPORT_PATH, {
        "review_queue": review_queue(reviews, load_json(REPORTING_METRICS_PATH, None)),
        "shadow": summarize(quality_items),
        "algorithm_version": "quality-v1",
        "generated_at": now_iso(),
        "summary": quality_summary,
        "items": quality_items,
    })
    reporting = load_json(REPORTING_METRICS_PATH, None)
    editorial_candidates = select_editorial_candidates(items, reporting)
    atomic_json_write(EDITORIAL_CANDIDATES_PATH, {
        "algorithm_version": "editorial-candidates-v1",
        "generated_at": now_iso(),
        "method": "No model calls. Quality, recency, topic-balance, and bounded GA4/GSC engagement shortlist.",
        "candidates": editorial_candidates,
    })
    insights_doc = build_insights(items, state, quality_summary, editorial_candidates, reporting)
    atomic_json_write(INSIGHTS_PATH, insights_doc)
    if not WEEKLY_BRIEFINGS_PATH.exists():
        atomic_json_write(WEEKLY_BRIEFINGS_PATH, {
            "algorithm_version": "weekly-briefing-v1",
            "updated_at": now_iso(),
            "briefings": [],
        })
    briefings_doc = load_json(WEEKLY_BRIEFINGS_PATH, {"briefings": []})
    atomic_text_write(
        CONTENT_DIR.parent / "briefing" / "index.html",
        build_static_briefing_page(items, insights_doc, briefings_doc),
    )

    if not SHOWDOWNS_PATH.exists():
        atomic_json_write(SHOWDOWNS_PATH, {
            "algorithm_version": "paper-showdown-v1",
            "updated_at": now_iso(),
            "showdowns": [],
        })
    atomic_json_write(RESEARCH_LAB_PATH, build_research_lab(items, reporting))
    if not DOSSIERS_PATH.exists():
        atomic_json_write(DOSSIERS_PATH, {
            "algorithm_version": "deep-dossier-v1",
            "updated_at": now_iso(),
            "dossiers": [],
        })
    item_by_id = {item["id"]: item for item in items}
    by_topic: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        by_topic.setdefault(item.get("topic", "AI 연구"), []).append(item)

    urls = [
        f"  <url><loc>{SITE_URL}/guides/retrieval/</loc></url>",
        f"  <url><loc>{SITE_URL}/guides/efficiency/</loc></url>",
        f"  <url><loc>{SITE_URL}/guides/metrics/</loc></url>",
        f"  <url><loc>{SITE_URL}/briefing/</loc><changefreq>weekly</changefreq><priority>0.9</priority></url>",
        f"  <url><loc>{SITE_URL}/about/</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>",
        f"  <url><loc>{SITE_URL}/ai-policy/</loc><changefreq>monthly</changefreq><priority>0.6</priority></url>",
        f"  <url><loc>{SITE_URL}/privacy/</loc><changefreq>monthly</changefreq><priority>0.5</priority></url>",
        f"  <url><loc>{SITE_URL}/contact/</loc><changefreq>monthly</changefreq><priority>0.5</priority></url>",
    ]
    for item in items:
        slug = item["id"]
        source = (CONTENT_DIR / item["filename"]).read_text(encoding="utf-8")
        canonical = f"{SITE_URL}/papers/{slug}"
        related_items = [item_by_id[rid] for rid in item.get("related_ids", []) if rid in item_by_id][:3]
        if not related_items:
            related_items = [cand for cand in by_topic.get(item.get("topic", "AI 연구"), []) if cand["id"] != slug][:3]
        page = build_static_paper_page(item, source, related_items)
        atomic_text_write(CONTENT_DIR.parent / "papers" / slug / "index.html", page)
        if source.startswith("> **출처 미확인**"):
            continue
        urls.append(f"  <url><loc>{canonical}</loc><lastmod>{state['papers'][slug].get('reviewed_on', item['published'])}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>")
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>' + SITE_URL + '/</loc><changefreq>daily</changefreq><priority>1.0</priority></url>\n' + "\n".join(urls) + "\n</urlset>\n"
    atomic_text_write(CONTENT_DIR.parent / "sitemap.xml", sitemap)
    sitemap_index = f'''<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>{SITE_URL}/sitemap.xml</loc></sitemap>
</sitemapindex>
'''
    atomic_text_write(CONTENT_DIR.parent / "sitemap-index.xml", sitemap_index)
    atomic_text_write(CONTENT_DIR.parent / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap-index.xml\n")


def notify_telegram(title: str, url: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return
    text = f"🚀 <b>새 논문 요약이 올라왔습니다!</b>\n\n📌 <b>{html.escape(title)}</b>\n\n🔗 <a href='{url}'>바로 읽기</a>"
    try:
        req = Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "HTML"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        urlopen(req, timeout=10)
    except Exception as e:
        print("Telegram notify failed:", public_error_code(e))

def notify_telegram_error(error_msg: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return
    text = f"🚨 <b>파이프라인 치명적 오류 발생!</b>\n\n<pre>{html.escape(error_msg[:2000])}</pre>"
    try:
        req = Request(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data=json.dumps({"chat_id": chat_id, "text": text, "parse_mode": "HTML"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        urlopen(req, timeout=10)
    except Exception as e:
        print("Telegram error notify failed:", public_error_code(e))

def run() -> dict[str, Any]:
    state = load_state()
    state.setdefault("usage_total", empty_usage())
    today = datetime.now(timezone.utc).date().isoformat()
    if state.get("daily_usage", {}).get("date") != today:
        state["daily_usage"] = {"date": today, "estimated_usd": 0.0, "publications": 0}
    discovered = fetch_trending_papers(max_results=DISCOVERY_LIMIT)
    merge_discovery(state, discovered)
    work = select_work(state)
    report = {"started_at": now_iso(), "discovered": len(discovered), "selected": len(work), "generated": 0, "failed": 0, "skipped": 0, "health": "healthy", "failures": [], "usage": empty_usage()}

    report["published_by_origin"] = {"fresh": 0, "backfill": 0, "retry": 0, "undated": 0}
    previous = state.get("last_publication_run") or {}
    for record in work:
        if daily_meter(state)["estimated_usd"] >= DAILY_BUDGET_USD:
            report["budget_reached"] = True
            report["skipped"] += 1
            continue
        reason = review_reason(record, state)
        if reason:
            record.update({"status": "review", "last_error": reason, "updated_at": now_iso(),
                           "next_retry_at": None})
            report["skipped"] += 1
            continue
        paper = record["paper"]
        origin = publication_origin(record, datetime.fromisoformat(report["started_at"]))
        try:
            source_text = download_pdf_text(paper)
            notes = []
            markdown, _ = generate_markdown(paper, source_text, state=state, report=report, claim_notes=notes)
            filename = record["filename"]
            korean_title = markdown.lstrip().splitlines()[0].removeprefix("# ").strip()
            korean_subtitle = extract_korean_subtitle(markdown, korean_title)
            clean_markdown = re.sub(r"^\s*>?\s*(?:한줄요약|부제목)\s*[:：]\s*.+\n?", "", markdown, count=1, flags=re.MULTILINE)
            atomic_text_write(CONTENT_DIR / filename, clean_markdown)
            figure_url = extract_arxiv_figure_url(record["id"])
            record.update({
                "status": "published",
                "attempts": 0,
                "next_retry_at": None,
                "last_error": None,
                "updated_at": now_iso(),
                "korean_title": korean_title,
                "korean_subtitle": korean_subtitle,
                "figure_checked": True,
                "claim_notes": notes,
                **({"figure_url": figure_url} if figure_url else {}),
            })
            for note in notes:
                counts = report.setdefault("claim_warnings", {})
                counts[note] = counts.get(note, 0) + 1
            notify_telegram(record["korean_title"], f"{SITE_URL}/papers/{record['id']}")
            report["generated"] += 1
            report["published_by_origin"][origin] += 1
            daily_meter(state)["publications"] += 1
        except ClaimReview as error:
            record.update({"status": "review", "last_error": "claim_review",
                           "claim_notes": list(error.args), "updated_at": now_iso(),
                           "next_retry_at": None})
            report["skipped"] += 1
            report["claim_reviews"] = report.get("claim_reviews", 0) + 1
        except cost_guard.BudgetStop:
            report["budget_reached"] = True
            report["skipped"] += len(work) - report["generated"] - report["failed"] - report["skipped"]
            break
        except Exception as error:
            record["attempts"] = int(record.get("attempts", 0)) + 1
            record.update({
                "status": "retry",
                "last_error": public_error_code(error),
                "next_retry_at": retry_at(record["attempts"]),
                "updated_at": now_iso(),
            })
            report["failed"] += 1
            report["failures"].append({"id": record["id"], "error": record["last_error"]})
            if is_fatal_billing_error(error):
                report["skipped"] = report["selected"] - report["failed"] - report["generated"]
                report["fatal_error"] = record["last_error"][:500]
                report["alert_reason"] = "billing_or_quota_exhausted"
                notify_telegram_error(f"결제/크레딧 오류로 배치를 즉시 중단합니다:\n{record['last_error'][:800]}")
                break

    if not report.get("fatal_error") and not report.get("budget_reached") and os.environ.get("GEMINI_API_KEY"):
        try:
            # Fail-safe catch-up: if Monday's cron was dropped by GitHub Actions, generate this ISO week's briefing once.
            generate_weekly_briefing(force=False, state_override=state)
        except Exception as briefing_err:
            print("Weekly briefing catch-up skipped/failed:", public_error_code(briefing_err))

    report["finished_at"] = now_iso()
    if report.get("fatal_error"):
        report["health"] = "degraded"
    elif report["selected"]:
        if report["failed"] == report["selected"]:
            report["health"] = "degraded"
            report.setdefault("alert_reason", "all_selected_failed")
            notify_telegram_error(f"선택된 {report['selected']}편이 모두 실패했습니다:\n{report['failures'][0]['error'][:800]}")
        elif report["failed"] or report["skipped"] or report.get("budget_reached"):
            report["health"] = "warning"
    elif not report["generated"]:
        report["health"] = "warning"
        report["alert_reason"] = "no_candidates"
            
    report["zero_streak"] = 0 if report["generated"] else previous.get("zero_streak", 0) + 1
    if report["zero_streak"] >= 3:
        report["health"] = "degraded"
        if not report.get("fatal_error"):
            report["alert_reason"] = "three_empty_publications"
    state["last_run"] = report
    state["last_publication_run"] = report
    rebuild_metadata(state)
    atomic_json_write(STATE_PATH, state)
    atomic_json_write(STATUS_PATH, status_payload(state, report))
    print("Pipeline summary:", json.dumps(report, ensure_ascii=False))
    return report


def _extract_three_line_summary(markdown: str) -> str:
    match = re.search(r"##[^\n]*3줄 핵심 요약[^\n]*\n(.*?)(?=\n##\s|\Z)", markdown, flags=re.DOTALL)
    if not match:
        return ""
    lines = [_clean_markdown_inline(re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", ln.strip())) for ln in match.group(1).splitlines() if ln.strip()]
    return " / ".join(lines[:3])[:360]


def generate_weekly_briefing(force: bool = False, state_override: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate one high-signal Korean editorial weekly briefing via a single Gemini call."""
    state = state_override if state_override is not None else load_state()
    state.setdefault("usage_total", empty_usage())
    state.setdefault("last_publication_run", state.get("last_run"))

    now = datetime.now(timezone.utc)
    iso = now.isocalendar()
    week_id = f"{iso.year}-W{iso.week:02d}"

    existing_doc = load_json(WEEKLY_BRIEFINGS_PATH, {
        "algorithm_version": "weekly-briefing-v1",
        "updated_at": now_iso(),
        "briefings": [],
    })
    briefings: list[dict[str, Any]] = existing_doc.get("briefings", [])
    if not force and any(b.get("week_id") == week_id for b in briefings):
        print(f"Weekly briefing {week_id} already exists; skipping.")
        return {"skipped": True, "week_id": week_id}

    items = load_json(METADATA_PATH, [])
    if not items:
        rebuild_metadata(state)
        items = load_json(METADATA_PATH, [])

    cutoff_7d = (now - timedelta(days=7)).date().isoformat()
    recent = [item for item in items if item.get("published", "") >= cutoff_7d]
    pool = recent if len(recent) >= 6 else items[:18]

    # Pick up to 12 diverse papers across topics (max 3 per topic).
    selected: list[dict[str, Any]] = []
    per_topic: dict[str, int] = {}
    for item in pool:
        topic = str(item.get("topic", "AI 연구"))
        if per_topic.get(topic, 0) >= 3:
            continue
        selected.append(item)
        per_topic[topic] = per_topic.get(topic, 0) + 1
        if len(selected) == 12:
            break
    if not selected:
        return {"skipped": True, "reason": "no_papers"}

    digest_entries = []
    valid_ids = set()
    for item in selected:
        valid_ids.add(item["id"])
        source = (CONTENT_DIR / item["filename"]).read_text(encoding="utf-8")
        digest_entries.append({
            "id": item["id"],
            "published": item["published"],
            "topic": item["topic"],
            "title": item["korean_title"],
            "summary": _extract_three_line_summary(source) or item.get("korean_subtitle", ""),
        })

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    prompt = f"""너는 한국어 AI 연구 매거진 'ArXiv Research Desk'의 수석 에디터다.
아래 최근 공개된 대표 논문 {len(digest_entries)}편의 요약을 바탕으로, 독자가 2분 만에 이번 주 AI 연구의 큰 흐름과 논문 간 연결고리를 파악할 수 있는 **주간 AI 연구 브리핑**을 작성해라.
반드시 제공된 논문 목록과 id만 근거로 작성하고, 없는 수치나 논문을 지어내지 마라.

순수 JSON 객체만 출력해라:
{{
  "headline": "이번 주 AI 연구 흐름을 꿰뚫는 간결한 한국어 헤드라인 (35자 이내)",
  "deck": "이번 주 연구 동향의 핵심 의미를 짚는 2문장 리드 요약",
  "themes": [
    {{
      "title": "핵심 트렌드 제목 (20자 이내)",
      "summary": "여러 논문을 묶어 공통 문제의식과 실무적 의미를 설명하는 2~3문장",
      "paper_ids": ["입력 목록에 있는 실제 id 1~3개"]
    }}
  ],
  "must_reads": [
    {{
      "paper_id": "입력 목록에 있는 실제 id",
      "why": "이 논문을 꼭 읽어야 하는 구체적 이유 1~2문장"
    }}
  ],
  "outlook": "엔지니어·연구자가 다음 주 주목해야 할 실무 시사점 2문장"
}}
themes는 정확히 3개, must_reads는 정확히 3개로 작성해라.

최근 논문 목록:
{json.dumps(digest_entries, ensure_ascii=False)}
"""

    if daily_meter(state)["estimated_usd"] >= DAILY_BUDGET_USD:
        print("Editorial generation skipped: daily estimate reached")
        return {"skipped": True, "reason": "daily_budget_reached"}
    client = make_client(api_key)
    response = metered_generate(client, "weekly", state,
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=2048,
            temperature=0.4,
            response_mime_type="application/json",
        ),
    )
    usage = read_usage(response)

    raw = json.loads(response.text or "{}")
    themes = []
    for theme in raw.get("themes", [])[:3]:
        pids = [pid for pid in theme.get("paper_ids", []) if pid in valid_ids][:3]
        if theme.get("title") and theme.get("summary"):
            themes.append({"title": str(theme["title"]).strip(), "summary": str(theme["summary"]).strip(), "paper_ids": pids})
    must_reads = []
    for pick in raw.get("must_reads", [])[:3]:
        pid = pick.get("paper_id")
        if pid in valid_ids and pick.get("why"):
            must_reads.append({"paper_id": pid, "why": str(pick["why"]).strip()})

    if not raw.get("headline") or not themes:
        raise RuntimeError("weekly briefing response missing required editorial fields")

    dates = sorted(item["published"] for item in selected if item.get("published"))
    entry = {
        "week_id": week_id,
        "generated_at": now_iso(),
        "period_start": dates[0] if dates else cutoff_7d,
        "period_end": dates[-1] if dates else now.date().isoformat(),
        "paper_count": len(selected),
        "headline": str(raw["headline"]).strip(),
        "deck": str(raw.get("deck", "")).strip(),
        "themes": themes,
        "must_reads": must_reads,
        "outlook": str(raw.get("outlook", "")).strip(),
        "usage": usage,
    }

    briefings = [entry] + [b for b in briefings if b.get("week_id") != week_id]
    new_briefings_doc = {
        "algorithm_version": "weekly-briefing-v1",
        "updated_at": now_iso(),
        "briefings": briefings,
    }
    atomic_json_write(WEEKLY_BRIEFINGS_PATH, new_briefings_doc)
    insights_existing = load_json(INSIGHTS_PATH, {})
    if items and insights_existing:
        atomic_text_write(
            CONTENT_DIR.parent / "briefing" / "index.html",
            build_static_briefing_page(items, insights_existing, new_briefings_doc),
        )
    if state_override is None:
        save_editorial_state(state)
    notify_telegram(f"[주간 브리핑 {week_id}] {entry['headline']}", f"{SITE_URL}/briefing/")
    print("Weekly briefing generated:", week_id, json.dumps(usage, ensure_ascii=False))
    return entry


def rebuild_only() -> None:
    """Regenerate metadata, insights, quality report, and SEO artifacts with zero API calls."""
    state = load_state()
    state.setdefault("usage_total", empty_usage())
    rebuild_metadata(state)
    atomic_json_write(STATE_PATH, state)
    last_run = state.get("last_run") or {"health": "healthy", "generated": 0, "failed": 0}
    atomic_json_write(STATUS_PATH, status_payload(state, last_run))
    print("Rebuilt metadata, insights, quality report, and SEO artifacts with 0 API calls.")


def bootstrap_existing_content() -> None:
    """Create durable state for the posts that predate the queue pipeline."""
    state = load_state(bootstrap=True)
    state.setdefault("usage_total", empty_usage())
    rebuild_metadata(state)
    report = {
        "started_at": now_iso(),
        "finished_at": now_iso(),
        "discovered": 0,
        "selected": 0,
        "generated": 0,
        "failed": 0,
        "skipped": 0,
        "health": "healthy",
        "failures": [],
        "message": "Migrated existing published content into pipeline state.",
    }
    state["last_run"] = report
    atomic_json_write(STATE_PATH, state)
    atomic_json_write(STATUS_PATH, status_payload(state, report))


def translate_existing_titles() -> None:
    state = load_state()
    state.setdefault("usage_total", empty_usage())
    # Maintenance must not replace the last real publication result in the UI.
    state.setdefault("last_publication_run", state.get("last_run"))
    usage = translate_titles(state)
    rebuild_metadata(state)
    report = {
        "started_at": now_iso(), "finished_at": now_iso(), "discovered": 0,
        "selected": 0, "generated": 0, "failed": 0, "skipped": 0,
        "health": "healthy", "failures": [], "usage": usage,
        "message": "Translated legacy card titles to Korean.",
    }
    state["last_run"] = report
    atomic_json_write(STATE_PATH, state)
    atomic_json_write(STATUS_PATH, status_payload(state, report))


def audit_existing_cards() -> None:
    state = load_state()
    state.setdefault("usage_total", empty_usage())
    state.setdefault("last_publication_run", state.get("last_run"))
    usage = audit_card_copy(state)
    rebuild_metadata(state)
    report = {"started_at": now_iso(), "finished_at": now_iso(), "discovered": 0, "selected": 0, "generated": 0, "failed": 0, "skipped": 0, "health": "healthy", "failures": [], "usage": usage, "message": "Quality-audited Korean card titles and subtitles."}
    state["last_run"] = report
    atomic_json_write(STATE_PATH, state)
    atomic_json_write(STATUS_PATH, status_payload(state, report))


if __name__ == "__main__":
    import sys

    if "--bootstrap" in sys.argv:
        bootstrap_existing_content()
    elif "--translate-titles" in sys.argv:
        translate_existing_titles()
    elif "--audit-cards" in sys.argv:
        audit_existing_cards()
    elif "--weekly-briefing" in sys.argv:
        generate_weekly_briefing(force="--force" in sys.argv)
    elif "--rebuild-only" in sys.argv:
        rebuild_only()
    else:
        run()
