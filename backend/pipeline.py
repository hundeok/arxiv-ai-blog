"""Reliable, stateful arXiv-to-Markdown publishing pipeline.

The pipeline keeps its state in the repository so GitHub Actions runners are
stateless but the publication queue is not. A paper is only published after a
validated Markdown file has been written successfully.
"""

from __future__ import annotations

import json
import html
import math
import os
import re
import signal
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import cost_guard
from editorial_audit import audit_article, summarize
from typing import Any
from urllib.request import Request, urlopen

from google import genai
from google.genai import types
from pypdf import PdfReader

from fetch_papers import fetch_trending_papers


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
SITE_URL = "https://arxiv-ai-blog.vercel.app"
ADSENSE_CLIENT = "ca-pub-8295877269663675"
GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "G-V4G2FBSDMG").strip()

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
DISCOVERY_LIMIT = int(os.environ.get("DISCOVERY_LIMIT", "30"))
BATCH_SIZE = max(1, min(int(os.environ.get("BATCH_SIZE", "3")), 20))
SCHEDULE_HOURS = max(1, int(os.environ.get("SCHEDULE_HOURS", "6")))
DAILY_BUDGET_USD = float(os.environ.get("DAILY_BUDGET_USD", "0.12"))
REQUEST_TIMEOUT_SECONDS = 90
PRIMARY_INPUT_CHARS = 12_000
FALLBACK_INPUT_CHARS = 6_000
# Gemini 3.1 Flash-Lite paid-tier list price, USD per million text tokens.
# Keep these configurable: the AI Studio invoice remains the source of truth.
INPUT_USD_PER_MILLION = float(os.environ.get("GEMINI_INPUT_USD_PER_MILLION", "0.25"))
OUTPUT_USD_PER_MILLION = float(os.environ.get("GEMINI_OUTPUT_USD_PER_MILLION", "1.50"))

REQUIRED_SECTIONS = (
    "3줄 핵심 요약",
    "쉽게 풀어쓴 1분 핵심",
    "배경 및 문제점",
    "핵심 기술 및 아키텍처",
    "실험 결과 분석",
    "세상에 미치는 영향",
)

# Reader-facing taxonomy.  These labels are deliberately derived from the
# paper itself rather than from the source language or the publishing system:
# "AI · arXiv · US→KR" says almost nothing about whether a reader should open
# a paper.  Keep patterns conservative and stable so the archive remains
# browsable as it grows.
TAG_TAXONOMY: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("AI 에이전트", ("agent", "agentic", "에이전트", "tool use", "tool-use", "computer use", "multi-agent", "멀티 에이전트")),
    ("대규모 언어 모델", ("large language model", "language model", "llm", "언어 모델", "언어모델")),
    ("검색 증강", ("retrieval", "rag", "검색 증강", "검색증강", "knowledge graph", "지식 그래프")),
    ("추론", ("reasoning", "reasoner", "chain of thought", "추론", "사고 과정")),
    ("멀티모달", ("multimodal", "vision-language", "vision language", "멀티모달", "시각 언어")),
    ("컴퓨터 비전", ("computer vision", "image generation", "diffusion", "segmentation", "object detection", "이미지 생성", "확산 모델", "객체 탐지")),
    ("로보틱스", ("robotics", "robot", "embodied", "manipulation", "로봇", "체화형", "조작")),
    ("강화학습", ("reinforcement learning", "rl", "rlhf", "rlvr", "강화학습", "강화 학습")),
    ("코드 AI", ("code generation", "coding agent", "software engineering", "program synthesis", "코드 생성", "코딩 에이전트", "소프트웨어 공학")),
    ("안전성", ("safety", "alignment", "jailbreak", "hallucination", "robustness", "안전성", "정렬", "환각", "견고성")),
    ("효율화", ("efficient", "efficiency", "compression", "quantization", "distillation", "cache", "효율", "압축", "양자화", "증류", "캐시")),
    ("의료·과학", ("medical", "medicine", "clinical", "biology", "protein", "healthcare", "의료", "임상", "생물", "단백질")),
)


def _topic_pattern(keywords: tuple[str, ...]) -> re.Pattern:
    parts = []
    for term in keywords:
        word = re.escape(term)
        if term.isascii():
            suffix = "s?" if term in {"agent", "robot", "llm", "language model"} else ""
            word = rf"(?<![a-z0-9]){word}{suffix}(?![a-z0-9])"
        parts.append(word)
    return re.compile("|".join(parts), re.I)


TOPIC_PATTERNS = [(label, _topic_pattern(words)) for label, words in TAG_TAXONOMY]


def classify_paper(paper: dict[str, Any], record: dict[str, Any], source: str = "") -> list[str]:
    """Prefer title evidence over incidental mentions in the generated article."""
    title = f"{paper.get('title', '')} {record.get('korean_title', '')}"
    abstract = f"{paper.get('summary', '')} {record.get('korean_subtitle', '')}"
    body = re.split(r"<script\b", source[:12000], maxsplit=1, flags=re.I)[0]
    body = re.sub(r"^(?:>|# ).*|https?://\S+", "", body, flags=re.M)
    scores = {}
    for label, pattern in TOPIC_PATTERNS:
        score = (8 * bool(pattern.search(title)) + 4 * bool(pattern.search(abstract))
                 + min(3, len(pattern.findall(body))))
        if score:
            scores[label] = score
    return sorted(scores, key=scores.get, reverse=True)[:3] or ["AI 연구"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def static_analytics_tag(page_path: str, paper_id: str | None = None) -> str:
    """Return a minimal GA4 tag for crawlable, non-React article pages."""
    if not GA_MEASUREMENT_ID:
        return ""
    page_view = json.dumps({"page_path": page_path, "page_location": f"{SITE_URL}{page_path}"}, ensure_ascii=False)
    paper_view = ""
    if paper_id:
        paper_view = f"gtag('event', 'paper_view', {json.dumps({'paper_id': paper_id, 'content_type': 'paper'}, ensure_ascii=False)});"
    return f'''<script async src="https://www.googletagmanager.com/gtag/js?id={html.escape(GA_MEASUREMENT_ID, quote=True)}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config',{json.dumps(GA_MEASUREMENT_ID)},{{send_page_view:false}});gtag('event','page_view',{page_view});{paper_view}</script>'''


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
    for item in load_json(METADATA_PATH, []):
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


def load_state() -> dict[str, Any]:
    path = STATE_PATH if STATE_PATH.exists() else LEGACY_STATE_PATH
    state = load_json(path, {"version": 1, "papers": {}})
    state.setdefault("version", 1)
    state.setdefault("papers", {})
    migrate_existing_posts(state)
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
            state["papers"][key] = default_record(paper)
            continue
        if record.get("status") == "published":
            continue  # New revisions must not overwrite the source of an existing explanation.
        record["paper"] = paper
        record["updated_at"] = now_iso()
        state["papers"][record["id"]] = record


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
    cutoff = (now - timedelta(days=7)).date().isoformat()
    fresh = [r for r in candidates if r.get("status") == "pending"
             and (r.get("paper", {}).get("published") or "")[:10] >= cutoff]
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

각 섹션은 짧고 구체적으로 작성하고, 수치가 원문 발췌에 없으면 그 사실을 밝혀라.

논문 정보
- 제목: {paper['title']}
- 저자: {', '.join(paper['authors'])}
- 발행일: {paper['published'][:10]}
- PDF: {paper['pdf_link']}

논문 발췌
{paper_text}
"""


def validate_markdown(markdown: str) -> None:
    title = markdown.lstrip().splitlines()[0] if markdown.strip() else ""
    if not title.startswith("# ") or len(title.removeprefix("# ").strip()) < 4:
        raise ValueError("generated Markdown is missing a usable H1 title")
    if not is_korean_title(title.removeprefix("# ").strip()):
        raise ValueError("generated title is not sufficiently Korean")
    missing = [section for section in REQUIRED_SECTIONS if section not in markdown]
    if missing:
        raise ValueError(f"missing required sections: {', '.join(missing)}")
    if len(markdown.strip()) < 800:
        raise ValueError("generated Markdown is too short")


def is_korean_title(title: str) -> bool:
    """Allow titles that contain a reasonable amount of Korean (indicating it was translated), without strictly banning English proper nouns."""
    hangul = len(re.findall(r"[가-힣]", title))
    return hangul >= 4


def is_korean_card_subtitle(text: str) -> bool:
    return 12 <= len(text) <= 90 and is_korean_title(text)


def _clean_markdown_inline(text: str) -> str:
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    cleaned = re.sub(r"[*_`~]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _truncate_subtitle(text: str, max_len: int = 86) -> str:
    text = _clean_markdown_inline(text)
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0].rstrip(",.;:·- ")
    if len(cut) < 20:
        cut = text[: max_len - 1].rstrip(",.;:·- ")
    return f"{cut}…"


def extract_korean_subtitle(markdown: str, fallback_title: str = "") -> str:
    """Deterministically extract a concise Korean subtitle from Markdown without API calls."""
    # 1. Explicit `> 한줄요약:` line produced by newer prompts.
    explicit = re.search(r"^\s*>?\s*(?:한줄요약|부제목)\s*[:：]\s*(.+)$", markdown, flags=re.MULTILINE)
    if explicit:
        candidate = _truncate_subtitle(explicit.group(1))
        if is_korean_card_subtitle(candidate) and candidate != fallback_title:
            return candidate

    # 2. First bullet in `## ✨ 3줄 핵심 요약` section.
    summary_match = re.search(r"##[^\n]*3줄 핵심 요약[^\n]*\n(.*?)(?=\n##\s|\Z)", markdown, flags=re.DOTALL)
    if summary_match:
        for line in summary_match.group(1).splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            bullet = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", stripped)
            candidate = _truncate_subtitle(bullet)
            if is_korean_card_subtitle(candidate) and candidate != fallback_title:
                return candidate

    # 3. First sentence of `## 📖 쉽게 풀어쓴 1분 핵심`.
    easy_match = re.search(r"##[^\n]*쉽게 풀어쓴 1분 핵심[^\n]*\n(.*?)(?=\n##\s|\Z)", markdown, flags=re.DOTALL)
    if easy_match:
        para = _clean_markdown_inline(easy_match.group(1))
        first_sentence = re.split(r"(?<=[.!?다요])\s+", para)[0] if para else ""
        candidate = _truncate_subtitle(first_sentence or para)
        if is_korean_card_subtitle(candidate) and candidate != fallback_title:
            return candidate

    return fallback_title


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
    try:
        from ddgs import DDGS
        query = f'"{paper["title"]}"'
        
        links_markdown = "\n\n> **🔗 함께 읽어볼 만한 관련 문서**\n"
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            
            if not results:
                results = list(ddgs.text(paper["title"], max_results=3))
                
            if not results:
                return ""
                
            # Filter out the exact arxiv URL if it shows up
            valid_links = 0
            for res in results:
                title = res.get('title', '').replace('[', '').replace(']', '')
                url = res.get('href', '')
                if title and url and paper['pdf_link'].replace('.pdf', '') not in url:
                    links_markdown += f"> - [{title}]({url})\n"
                    valid_links += 1
            
            if valid_links > 0:
                return links_markdown + "\n"
            return ""
    except Exception as e:
        print("Failed to fetch related links:", public_error_code(e))
        return ""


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

리플 내용은 서로 이어지거나 논쟁을 벌이는 형태면 더 좋다. 실무적인 관점, 한계점 지적, 호들갑 등 다채롭게 구성해라.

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


def generate_markdown(paper: dict[str, Any], full_text: str, *, state, report=None) -> tuple[str, dict[str, Any]]:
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
                if comments_json:
                    markdown += f"\n\n<script type=\"application/json\" id=\"ai-comments\">\n{comments_json}\n</script>\n"
            except cost_guard.BudgetStop:
                if report is not None:
                    report["budget_reached"] = True
            except Exception as e:
                print("Failed to generate comments:", public_error_code(e))

            return markdown, usage
        except cost_guard.BudgetStop:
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
    ids = sorted(key for key, item in state["papers"].items() if item.get("status") == "published")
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
        "usage_total": state.get("usage_total", empty_usage()),
        "pricing": {
            "input_usd_per_million": INPUT_USD_PER_MILLION,
            "output_usd_per_million": OUTPUT_USD_PER_MILLION,
            "note": "Estimate from Gemini response token metadata; AI Studio billing is authoritative.",
        },
    }


def assess_content_quality(record: dict[str, Any], source: str) -> dict[str, Any]:
    """Audit published content without making a model or network request.

    This is deliberately a prioritisation signal, not an academic truth score.
    Existing posts stay public; a low result simply makes a post easier to find
    in the editorial review queue.
    """
    title = str(record.get("korean_title", "")).strip()
    subtitle = str(record.get("korean_subtitle", "")).strip()
    section_checks = {section: section in source for section in REQUIRED_SECTIONS}
    checks = {
        "korean_title": is_korean_title(title),
        "korean_subtitle": is_korean_card_subtitle(subtitle),
        "source_attribution": "원본 논문 정보" in source,
        "minimum_body_length": len(source.strip()) >= 800,
        "substantive_body_length": len(source.strip()) >= 1_400,
        "required_sections": all(section_checks.values()),
        "sections": section_checks,
    }
    score = 0
    score += 15 if checks["korean_title"] else 0
    score += 10 if checks["korean_subtitle"] else 0
    score += 10 if checks["source_attribution"] else 0
    score += 30 if checks["required_sections"] else 5 * sum(section_checks.values())
    # Reward useful depth gradually, instead of treating a 1,399-character
    # explanation as categorically worse than a 1,400-character one.
    score += min(25, round(len(source.strip()) / 1_400 * 25))
    core_ready = checks["korean_title"] and checks["required_sections"] and checks["minimum_body_length"]
    return {
        "algorithm_version": "quality-v1",
        "score": min(100, score),
        "status": "ready" if core_ready and score >= 70 else "needs_review",
        "checks": checks,
    }


def _bounded_performance_bonus(paper_id: str, reporting: dict[str, Any] | None) -> tuple[int, dict[str, int]]:
    """Return a bounded (0..12) engagement/search boost so viral hits never crowd out new topics."""
    if not reporting:
        return 0, {"views": 0, "clicks": 0, "impressions": 0}
    def metrics(key):
        data = reporting.get(key) or {}
        return data.get("papers", {}).get(paper_id, {}) if data.get("status", "ok") == "ok" else {}
    ga4_p, gsc_p = metrics("ga4"), metrics("gsc")
    views = int(ga4_p.get("views", 0) or 0)
    clicks = int(gsc_p.get("clicks", 0) or 0)
    impressions = int(gsc_p.get("impressions", 0) or 0)
    raw = views + clicks * 3 + impressions * 0.05
    bonus = min(12, round(math.log1p(max(0.0, raw)) * 2.5)) if raw > 0 else 0
    return bonus, {"views": views, "clicks": clicks, "impressions": impressions}


def select_editorial_candidates(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return a diverse, deterministic manual-review shortlist.

    The shortlist never controls publication. It gives an editor a compact set
    of strong and recent papers to turn into genuinely original deep dives.
    """
    scored: list[tuple[int, int, dict[str, Any], int, dict[str, int]]] = []
    for rank, item in enumerate(items):
        quality = item.get("quality", {})
        if quality.get("status") != "ready":
            continue
        perf_bonus, perf_stats = _bounded_performance_bonus(item["id"], reporting)
        base_priority = int(quality.get("score", 0)) + max(0, 18 - rank // 12)
        priority = min(100, base_priority + perf_bonus)
        scored.append((priority, -rank, item, perf_bonus, perf_stats))

    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)

    selected: list[dict[str, Any]] = []
    per_topic: dict[str, int] = {}
    for priority, neg_rank, item, perf_bonus, perf_stats in scored:
        rank = -neg_rank
        quality = item.get("quality", {})
        topic = str(item.get("topic", "AI 연구"))
        if per_topic.get(topic, 0) >= 3:
            continue
        reasons = [
            f"{topic} 대표",
            f"품질 {quality['score']}점",
            f"읽기 약 {item.get('reading_minutes', 3)}분",
        ]
        if perf_bonus >= 3:
            reasons.append("독자 관심")
        elif rank < 30:
            reasons.append("최신 발행")
        selected.append({
            "id": item["id"],
            "topic": topic,
            "title": item["korean_title"],
            "subtitle": item.get("korean_subtitle", ""),
            "published": item["published"],
            "reading_minutes": item.get("reading_minutes", 3),
            "quality_score": quality["score"],
            "performance_bonus": perf_bonus,
            "priority_score": priority,
            "reasons": reasons,
        })
        per_topic[topic] = per_topic.get(topic, 0) + 1
        if len(selected) == 24:
            break
    return selected


KEYWORD_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "beyond", "by", "can", "data",
    "deep", "for", "from", "how", "in", "into", "is", "it", "its", "large",
    "learning", "model", "models", "neural", "new", "not", "of", "on", "or",
    "our", "paper", "study", "system", "systems", "task", "tasks", "that",
    "the", "their", "this", "through", "to", "toward", "towards", "using",
    "via", "what", "when", "with", "without", "your", "ai", "llm", "llms",
    "based", "driven", "aware", "free", "open", "unified", "general", "end",
    "efficient", "scalable", "robust", "adaptive", "dynamic", "framework",
    "method", "approach", "analysis", "survey", "towards", "understanding",
    "improving", "enhancing", "learning", "training", "language", "models",
}


def build_insights(
    items: list[dict[str, Any]],
    state: dict[str, Any],
    quality_summary: dict[str, Any],
    editorial_candidates: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute deterministic archive insights with zero API calls."""
    now = datetime.now(timezone.utc)
    cutoff_7d = (now - timedelta(days=6)).date().isoformat()
    cutoff_30d = (now - timedelta(days=29)).date().isoformat()

    total = len(items)
    recent_7d = [item for item in items if item.get("published", "") >= cutoff_7d]
    recent_30d = [item for item in items if item.get("published", "") >= cutoff_30d]
    momentum_window = recent_30d

    topic_total: dict[str, int] = {}
    topic_recent: dict[str, int] = {}
    monthly_counts: dict[str, int] = {}

    for item in items:
        topic = str(item.get("topic", "AI 연구"))
        topic_total[topic] = topic_total.get(topic, 0) + 1
        month = str(item.get("published", ""))[:7]
        if len(month) == 7:
            monthly_counts[month] = monthly_counts.get(month, 0) + 1

    for item in momentum_window:
        topic = str(item.get("topic", "AI 연구"))
        topic_recent[topic] = topic_recent.get(topic, 0) + 1

    momentum_total = max(1, len(momentum_window))
    topic_distribution = []
    for topic, count in sorted(topic_total.items(), key=lambda pair: (-pair[1], pair[0])):
        share = round(count / total * 100, 1) if total else 0.0
        rec_count = topic_recent.get(topic, 0)
        rec_share = round(rec_count / momentum_total * 100, 1)
        topic_distribution.append({
            "topic": topic,
            "count": count,
            "share_pct": share,
            "recent_count": rec_count,
            "recent_share_pct": rec_share,
            "trend_delta_pct": round(rec_share - share, 1),
        })

    keyword_counts: dict[str, int] = {}
    for item in momentum_window:
        title = str(item.get("original_title", ""))
        tokens = set(re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", title))
        for tok in tokens:
            norm = tok.lower().strip("-")
            if len(norm) < 3 or norm in KEYWORD_STOPWORDS or norm.isdigit():
                continue
            label = tok if tok.isupper() and len(tok) <= 6 else norm
            keyword_counts[label] = keyword_counts.get(label, 0) + 1

    hot_keywords = [
        {"keyword": kw, "count": cnt}
        for kw, cnt in sorted(keyword_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:12]
    ]

    monthly_velocity = [
        {"month": month, "count": monthly_counts[month]}
        for month in sorted(monthly_counts.keys())[-6:]
    ]

    papers_map = state.get("papers", {})
    last_run = state.get("last_publication_run") or state.get("last_run") or {}

    performance = None
    if reporting and (reporting.get("ga4", {}).get("status") == "ok" or reporting.get("gsc", {}).get("status") == "ok"):
        ga4 = reporting.get("ga4", {})
        gsc = reporting.get("gsc", {})
        by_id = {item["id"]: item for item in items}
        popular = []
        seen_ids = set(ga4.get("papers", {}).keys()) | set(gsc.get("papers", {}).keys())
        for pid in sorted(seen_ids):
            item = by_id.get(pid)
            if not item:
                continue
            views = int(ga4.get("papers", {}).get(pid, {}).get("views", 0) or 0)
            clicks = int(gsc.get("papers", {}).get(pid, {}).get("clicks", 0) or 0)
            impressions = int(gsc.get("papers", {}).get(pid, {}).get("impressions", 0) or 0)
            if views + clicks + impressions <= 0:
                continue
            popular.append({
                "id": pid,
                "title": item["korean_title"],
                "topic": item["topic"],
                "views": views,
                "clicks": clicks,
                "impressions": impressions,
            })
        popular.sort(key=lambda row: (row["views"] + row["clicks"] * 3, row["impressions"]), reverse=True)
        performance = {
            "window_days": int(reporting.get("window_days", 28)),
            "collected_at": reporting.get("updated_at"),
            "ga4_status": ga4.get("status", "unconfigured"),
            "ga4_scope": ga4.get("scope", "legacy"),
            "gsc_status": gsc.get("status", "unconfigured"),
            "site_28d": {
                "page_views": int(ga4.get("total_page_views", 0) or 0),
                "engagement_rate_pct": float(ga4.get("engagement_rate_pct", 0.0) or 0.0),
                "search_clicks": int(gsc.get("site_clicks", 0) or 0),
                "search_impressions": int(gsc.get("site_impressions", 0) or 0),
                "avg_ctr_pct": float(gsc.get("avg_ctr_pct", 0.0) or 0.0),
                "avg_position": float(gsc.get("avg_position", 0.0) or 0.0),
            },
            "popular_papers": popular[:5],
        }

    return {
        "algorithm_version": "insights-v1",
        "generated_at": now_iso(),
        "overview": {
            "total_papers": total,
            "total_topics": len(topic_total),
            "recent_7d_count": len(recent_7d),
            "recent_30d_count": len(recent_30d),
            "momentum_sample_size": len(momentum_window),
            "average_quality": quality_summary.get("average_score", 0),
            "ready_count": quality_summary.get("ready", 0),
            "ready_ratio": round(quality_summary.get("ready", 0) / total * 100, 1) if total else 0.0,
            "schedule_hours": SCHEDULE_HOURS,
            "estimated_total_usd": round(float(state.get("usage_total", {}).get("estimated_usd", 0.0)), 4),
        },
        "topic_distribution": topic_distribution,
        "monthly_velocity": monthly_velocity,
        "hot_keywords": hot_keywords,
        "editorial_picks": editorial_candidates[:8],
        "performance": performance,
        "queue_health": {
            "published": sum(r.get("status") == "published" for r in papers_map.values()),
            "pending": sum(r.get("status") == "pending" for r in papers_map.values()),
            "retry": sum(r.get("status") == "retry" for r in papers_map.values()),
            "review": sum(r.get("status") == "review" for r in papers_map.values()),
            "health": last_run.get("health", "healthy"),
        },
    }


def _format_inline_html(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>',
        escaped,
    )
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return escaped


def _render_panel_cards(raw_json: str) -> str:
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return ""
    if not isinstance(parsed, list):
        return ""
    cards = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        author = html.escape(str(entry.get("author", "AI 패널")))
        role = html.escape(str(entry.get("role", "")))
        avatar = html.escape(str(entry.get("avatar", "💬")))
        content = _format_inline_html(str(entry.get("content", "")))
        if not content:
            continue
        role_html = f' <span class="panel-role">{role}</span>' if role else ""
        cards.append(
            f'<div class="panel-card"><div class="panel-head"><span class="panel-avatar">{avatar}</span>'
            f'<strong>{author}</strong>{role_html}</div><p>{content}</p></div>'
        )
    return f'<div class="panel-list">{"".join(cards)}</div>' if cards else ""


def render_markdown_to_semantic_html(source: str) -> str:
    """Convert paper Markdown (including AI panel JSON fences) into clean semantic HTML."""
    # Extract fenced json blocks (AI panel discussions) first so no raw JSON leaks into HTML.
    panel_blocks: dict[str, str] = {}

    def _replace_fence(match: re.Match[str]) -> str:
        lang = (match.group(1) or "").strip().lower()
        body = match.group(2).strip()
        if lang == "json" or (body.startswith("[") and '"author"' in body):
            rendered = _render_panel_cards(body)
            if rendered:
                token = f"@@PANEL_BLOCK_{len(panel_blocks)}@@"
                panel_blocks[token] = rendered
                return f"\n{token}\n"
            return ""
        return f"\n<p><code>{html.escape(body[:600])}</code></p>\n"

    cleaned = re.sub(r"```([a-zA-Z0-9_-]*)\n(.*?)```", _replace_fence, source, flags=re.DOTALL)
    lines = cleaned.splitlines()
    out: list[str] = []
    in_ul = False
    in_ol = False
    in_quote = False
    skipped_h1 = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol, in_quote
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False
        if in_quote:
            out.append("</blockquote>")
            in_quote = False

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            close_lists()
            continue
        if line in panel_blocks:
            close_lists()
            out.append(panel_blocks[line])
            continue
        if line.startswith("# ") and not skipped_h1:
            skipped_h1 = True
            continue
        if line.startswith("### "):
            close_lists()
            out.append(f"<h3>{_format_inline_html(line[4:].strip())}</h3>")
            continue
        if line.startswith("## "):
            close_lists()
            out.append(f"<h2>{_format_inline_html(line[3:].strip())}</h2>")
            continue
        if line.startswith(">"):
            if in_ul or in_ol:
                close_lists()
            if not in_quote:
                out.append("<blockquote>")
                in_quote = True
            q_text = line.lstrip(">").strip()
            if q_text:
                out.append(f"<p>{_format_inline_html(q_text)}</p>")
            continue
        if re.match(r"^[-*•]\s+", line):
            if in_ol or in_quote:
                close_lists()
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            item_text = re.sub(r"^[-*•]\s+", "", line)
            out.append(f"<li>{_format_inline_html(item_text)}</li>")
            continue
        if re.match(r"^\d+[.)]\s+", line):
            if in_ul or in_quote:
                close_lists()
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            item_text = re.sub(r"^\d+[.)]\s+", "", line)
            out.append(f"<li>{_format_inline_html(item_text)}</li>")
            continue
        close_lists()
        out.append(f"<p>{_format_inline_html(line)}</p>")

    close_lists()
    return "\n".join(out)


STATIC_EDITORIAL_CSS = (
    "body{margin:0;background:#f7f2e8;color:#151515;font-family:-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo',Pretendard,system-ui,sans-serif;line-height:1.8}"
    "main{max-width:800px;margin:0 auto;padding:34px 20px 80px}"
    "a{color:inherit;text-underline-offset:4px}"
    "nav{display:flex;gap:14px;flex-wrap:wrap;font-size:.9rem;font-weight:600;padding-bottom:16px;border-bottom:1.5px solid rgba(21,21,21,.14);margin-bottom:26px}"
    ".meta-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px;font-size:.86rem;color:#4a4f5c}"
    ".badge{display:inline-block;padding:3px 10px;border-radius:999px;background:#ffe665;color:#151515;font-weight:700;font-size:.8rem;border:1px solid rgba(21,21,21,.18)}"
    "h1{font-size:clamp(1.75rem,4.6vw,2.6rem);line-height:1.25;margin:10px 0 14px;letter-spacing:-.03em}"
    ".subtitle{font-size:1.08rem;color:#3b404e;margin:0 0 20px}"
    ".desk-cta{display:inline-flex;align-items:center;gap:8px;padding:10px 16px;border-radius:10px;background:#151515;color:#ffe665;text-decoration:none;font-weight:700;font-size:.9rem;margin-bottom:26px}"
    ".article-card{background:#fff;border:1.5px solid rgba(21,21,21,.12);border-radius:16px;padding:28px 26px;box-shadow:0 4px 18px rgba(21,21,21,.04)}"
    ".article-card h2{margin:30px 0 12px;font-size:1.3rem;padding-top:14px;border-top:1px solid rgba(21,21,21,.08);letter-spacing:-.02em}"
    ".article-card h2:first-child{margin-top:0;padding-top:0;border-top:none}"
    ".article-card h3{margin:18px 0 8px;font-size:1.06rem}"
    ".article-card p,.article-card li{font-size:1.01rem;color:#23262f}"
    ".article-card ul,.article-card ol{padding-left:20px}"
    ".article-card li{margin-bottom:7px}"
    ".article-card blockquote{margin:0 0 20px;padding:14px 18px;background:#fbf8f1;border-left:4px solid #151515;border-radius:0 10px 10px 0}"
    ".article-card blockquote p{margin:4px 0;font-size:.94rem}"
    ".article-card code{background:#f1ece0;padding:2px 6px;border-radius:5px;font-size:.9em}"
    ".panel-list{display:grid;gap:12px;margin:14px 0}"
    ".panel-card{background:#fbf8f1;border:1px solid rgba(21,21,21,.12);border-radius:12px;padding:14px 16px}"
    ".panel-head{display:flex;align-items:center;gap:8px;margin-bottom:6px;font-size:.92rem}"
    ".panel-role{color:#5c6272;font-size:.82rem;font-weight:500}"
    ".panel-card p{margin:0;font-size:.96rem}"
    ".related{margin-top:34px;padding:22px;background:#fff;border:1.5px solid rgba(21,21,21,.12);border-radius:16px}"
    ".related h2{margin:0 0 14px;font-size:1.15rem}"
    ".related ul{list-style:none;padding:0;margin:0;display:grid;gap:10px}"
    ".related li a{display:block;padding:12px 14px;border-radius:10px;background:#fbf8f1;text-decoration:none;border:1px solid rgba(21,21,21,.08)}"
    ".related li a strong{display:block;font-size:.98rem;color:#151515;margin-bottom:4px}"
    ".related li a span{display:block;font-size:.88rem;color:#4f5565}"
    "footer{margin-top:46px;padding-top:18px;border-top:1.5px solid rgba(21,21,21,.16);font-size:.86rem;color:#4a4f5c;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}"
)


def build_static_paper_page(item: dict[str, Any], source: str, related_items: list[dict[str, Any]]) -> str:
    slug = item["id"]
    canonical = f"{SITE_URL}/papers/{slug}"
    title = html.escape(item["korean_title"])
    description = html.escape(item.get("korean_subtitle", item["korean_title"]))
    topic = html.escape(str(item.get("topic", "AI 연구")))
    published = html.escape(str(item.get("published", "")))
    reading_minutes = int(item.get("reading_minutes", 4))
    quality_score = int(item.get("quality", {}).get("score", 90))
    body_html = render_markdown_to_semantic_html(source)
    unverified = source.startswith("> **출처 미확인**")
    robots = '<meta name="robots" content="noindex,follow">' if unverified else ""
    analytics = static_analytics_tag(f"/papers/{slug}", slug)
    adsense = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>'
    ld_article = json.dumps({
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": item["korean_title"],
        "description": item.get("korean_subtitle", ""),
        "datePublished": item["published"],
        "url": canonical,
        "inLanguage": "ko",
        "publisher": {"@type": "Organization", "name": "ArXiv Research Desk", "url": SITE_URL},
        "author": [{"@type": "Person", "name": name} for name in item.get("authors", [])],
    }, ensure_ascii=False)
    ld_breadcrumb = json.dumps({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "ArXiv Research Desk", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": item.get("topic", "AI 연구"), "item": f"{SITE_URL}/briefing/"},
            {"@type": "ListItem", "position": 3, "name": item["korean_title"], "item": canonical},
        ],
    }, ensure_ascii=False)
    related_html = ""
    if related_items:
        rel_lis = "".join(
            f'<li><a href="/papers/{html.escape(r["id"])}"><strong>{html.escape(r["korean_title"])}</strong>'
            f'<span>{html.escape(r.get("korean_subtitle", ""))}</span></a></li>'
            for r in related_items
        )
        related_html = f'<section class="related" aria-label="관련 논문"><h2>같은 연구 축({topic}) 추천 해설</h2><ul>{rel_lis}</ul></section>'

    return (
        f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{title} | ArXiv Research Desk</title>'
        f'<meta name="description" content="{description}">'
        f'<link rel="canonical" href="{canonical}">'
        f'<meta property="og:type" content="article">'
        f'<meta property="og:title" content="{title}">'
        f'<meta property="og:description" content="{description}">'
        f'<meta property="og:url" content="{canonical}">'
        f'<meta name="twitter:card" content="summary">'
        f'<meta name="twitter:title" content="{title}">'
        f'<meta name="twitter:description" content="{description}">'
        f'<script type="application/ld+json">{ld_article}</script>'
        f'<script type="application/ld+json">{ld_breadcrumb}</script>'
        f'{robots}{analytics}{"" if unverified else adsense}'
        f'<style>{STATIC_EDITORIAL_CSS}</style></head>'
        f'<body><main>'
        f'<nav aria-label="사이트 탐색"><a href="/">← 연구 데스크</a><a href="/briefing/">주간 브리핑</a>'
        f'<a href="/about/">운영 원칙</a><a href="/ai-policy/">AI·저작권</a><a href="/contact/">문의·정정</a><a href="/privacy/">개인정보</a></nav>'
        f'<article>'
        f'<div class="meta-row"><span class="badge">{topic}</span><span>{published}</span><span>· 약 {reading_minutes}분 읽기</span><span>· 구조 품질 {quality_score}점</span></div>'
        f'<h1>{title}</h1>'
        f'<p class="subtitle">{description}</p>'
        f'<a class="desk-cta" href="/?p={html.escape(slug)}">인터랙티브 데스크에서 열기 (검색 · 다크모드 · 독자 댓글) →</a>'
        f'<div class="article-card">{body_html}</div>'
        f'</article>'
        f'{related_html}'
        f'<footer><span>© <span class="hdc-year">{datetime.now(timezone.utc).year}</span> HDC Company · ArXiv Research Desk · 원 논문 저작권은 원 저자에게 있습니다.</span>'
        f'<span><a href="/about/">운영 원칙</a> · <a href="/ai-policy/">AI·저작권</a> · <a href="/privacy/">개인정보</a> · <a href="/contact/">문의</a></span></footer>'
        f'<script>document.querySelectorAll(".hdc-year").forEach(function(e){{e.textContent=new Date().getFullYear();}});</script>'
        f'</main></body></html>'
    )


def build_static_briefing_page(items: list[dict[str, Any]], insights: dict[str, Any], briefings_doc: dict[str, Any]) -> str:
    canonical = f"{SITE_URL}/briefing/"
    item_map = {item["id"]: item for item in items}
    briefings = briefings_doc.get("briefings", [])
    adsense = f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>'
    analytics = static_analytics_tag("/briefing/")

    briefing_sections = []
    for b in briefings[:4]:
        week_id = html.escape(str(b.get("week_id", "")))
        gen_iso = str(b.get("generated_at", ""))
        gen_date = html.escape(gen_iso[:10]) if len(gen_iso) >= 10 else ""
        period = f'{html.escape(str(b.get("period_start", "")))} ~ {html.escape(str(b.get("period_end", "")))}'
        headline = html.escape(str(b.get("headline", "")))
        deck = html.escape(str(b.get("deck", "")))
        outlook = html.escape(str(b.get("outlook", "")))

        themes_html = []
        for idx, th in enumerate(b.get("themes", []), 1):
            t_title = html.escape(str(th.get("title", "")))
            t_sum = html.escape(str(th.get("summary", "")))
            p_links = "".join(
                f'<li><a href="/papers/{html.escape(pid)}">{html.escape(item_map[pid]["korean_title"])} ↗</a></li>'
                for pid in th.get("paper_ids", []) if pid in item_map
            )
            themes_html.append(
                f'<div class="panel-card"><div class="panel-head"><span class="badge">TREND 0{idx}</span><strong>{t_title}</strong></div>'
                f'<p>{t_sum}</p>{f"<ul>{p_links}</ul>" if p_links else ""}</div>'
            )

        must_html = []
        for idx, mr in enumerate(b.get("must_reads", []), 1):
            pid = str(mr.get("paper_id", ""))
            why = html.escape(str(mr.get("why", "")))
            if pid in item_map:
                p_title = html.escape(item_map[pid]["korean_title"])
                must_html.append(
                    f'<li><a href="/papers/{html.escape(pid)}"><strong>0{idx}. {p_title}</strong><span>{why}</span></a></li>'
                )

        briefing_sections.append(
            f'<section class="article-card" style="margin-bottom:24px">'
            f'<div class="meta-row"><span class="badge">WEEKLY BRIEFING · {week_id}</span>'
            f'{f"<span>발행 {gen_date} (매주 월요일 자동 발행)</span>" if gen_date else "<span>매주 월요일 자동 발행</span>"}'
            f'<span>· 수록 논문 {period}</span></div>'
            f'<h2 style="border-top:none;padding-top:0;margin-top:6px">{headline}</h2>'
            f'<p>{deck}</p>'
            f'<h3>이번 주 3대 핵심 트렌드</h3><div class="panel-list">{"".join(themes_html)}</div>'
            f'{f"<h3>에디터 추천 필독 논문</h3><div class=related style=margin-top:10px;padding:0;border:none><ul>{chr(10).join(must_html)}</ul></div>" if must_html else ""}'
            f'{f"<h3>실무 시사점</h3><blockquote><p>{outlook}</p></blockquote>" if outlook else ""}'
            f'</section>'
        )

    topics_rows = "".join(
        f'<li><strong>{html.escape(str(t.get("topic", "")))}</strong> — {int(t.get("count", 0)):,}편 ({t.get("share_pct", 0)}%)</li>'
        for t in insights.get("topic_distribution", [])[:13]
    )
    picks_parts = []
    for p in insights.get("editorial_picks", [])[:8]:
        pid = str(p.get("id", ""))
        src = item_map.get(pid, {})
        p_title = html.escape(str(src.get("korean_title") or p.get("korean_title") or p.get("title") or pid))
        p_topic = html.escape(str(src.get("topic") or p.get("topic") or "AI 연구"))
        p_pub = html.escape(str(src.get("published") or p.get("published") or ""))
        p_sub = html.escape(str(src.get("korean_subtitle") or p.get("korean_subtitle") or ""))
        picks_parts.append(
            f'<li><a href="/papers/{html.escape(pid)}"><strong>{p_title}</strong>'
            f'<span>{p_topic} · {p_pub}{f" · {p_sub}" if p_sub else ""}</span></a></li>'
        )
    picks_lis = "".join(picks_parts)
    overview = insights.get("overview", {})
    total_papers = int(overview.get("total_papers", len(items)))
    avg_score = overview.get("average_quality", "—")

    ld_collection = json.dumps({
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "주간 AI 연구 브리핑 및 인사이트 | ArXiv Research Desk",
        "description": f"누적 {total_papers:,}편의 한국어 arXiv AI 연구 해설을 바탕으로 정리한 주간 에디토리얼 브리핑과 13개 연구 축 아카이브입니다.",
        "url": canonical,
        "inLanguage": "ko",
    }, ensure_ascii=False)

    return (
        f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>주간 AI 연구 브리핑 &amp; 아카이브 가이드 | ArXiv Research Desk</title>'
        f'<meta name="description" content="누적 {total_papers:,}편의 arXiv AI 연구 해설을 종합한 주간 에디토리얼 브리핑, 13개 연구 축 분포, 추천 필독 논문 가이드입니다.">'
        f'<link rel="canonical" href="{canonical}">'
        f'<script type="application/ld+json">{ld_collection}</script>'
        f'{analytics}{adsense}'
        f'<style>{STATIC_EDITORIAL_CSS}</style></head>'
        f'<body><main>'
        f'<nav aria-label="사이트 탐색"><a href="/">← 연구 데스크</a><a href="/briefing/">주간 브리핑</a>'
        f'<a href="/about/">운영 원칙</a><a href="/ai-policy/">AI·저작권</a><a href="/contact/">문의·정정</a><a href="/privacy/">개인정보</a></nav>'
        f'<div class="meta-row"><span class="badge">EDITORIAL GUIDE</span><span>누적 해설 {total_papers:,}편 · 평균 구조 품질 {avg_score}점</span></div>'
        f'<h1>주간 AI 연구 브리핑 &amp; 아카이브 가이드</h1>'
        f'<p class="subtitle">매일 축적되는 arXiv 최신 AI 논문의 큰 흐름을 매주 3대 트렌드와 필독 논문 3선으로 종합해 정리합니다.</p>'
        f'<a class="desk-cta" href="/">인터랙티브 연구 데스크에서 전체 {total_papers:,}편 검색하기 →</a>'
        f'{"".join(briefing_sections)}'
        f'<section class="related" aria-label="에디터 추천 해설"><h2>주제별 에디터 추천 심화 해설</h2><ul>{picks_lis}</ul></section>'
        f'<section class="article-card" style="margin-top:24px"><h2 style="border-top:none;padding-top:0;margin-top:0">13개 AI 연구 축 아카이브 현황</h2><ul>{topics_rows}</ul></section>'
        f'<footer><span>© <span class="hdc-year">{datetime.now(timezone.utc).year}</span> HDC Company · ArXiv Research Desk</span>'
        f'<span><a href="/about/">운영 원칙</a> · <a href="/ai-policy/">AI·저작권</a> · <a href="/privacy/">개인정보</a> · <a href="/contact/">문의</a></span></footer>'
        f'<script>document.querySelectorAll(".hdc-year").forEach(function(e){{e.textContent=new Date().getFullYear();}});</script>'
        f'</main></body></html>'
    )


GITHUB_ORG_INSTITUTIONS: dict[str, str] = {
    "google-deepmind": "Google DeepMind",
    "deepmind": "Google DeepMind",
    "google-research": "Google",
    "google": "Google",
    "openai": "OpenAI",
    "anthropics": "Anthropic",
    "facebookresearch": "Meta AI",
    "meta-llama": "Meta AI",
    "nvlabs": "NVIDIA",
    "nvidia": "NVIDIA",
    "microsoft": "Microsoft",
    "apple": "Apple",
    "qwenlm": "Alibaba",
    "alibaba": "Alibaba",
    "modelscope": "Alibaba",
    "bytedance": "ByteDance",
    "bytedance-seed": "ByteDance",
    "huggingface": "Hugging Face",
    "deepseek-ai": "DeepSeek",
    "allenai": "AllenAI",
    "thudm": "Tsinghua",
    "thu-ml": "Tsinghua",
    "stanford-crfm": "Stanford",
    "stanfordnlp": "Stanford",
    "mit-han-lab": "MIT",
    "cmu-llms": "CMU",
}

INSTITUTION_PATTERNS: tuple[tuple[str, str], ...] = (
    ("Google DeepMind", r"\bgoogle\s+deepmind\b|\bdeepmind\b"),
    ("Meta AI", r"\bmeta\s+(?:ai|fair|superintelligence)\b"),
    ("NVIDIA", r"\bnvidia\s+(?:research|labs?)\b|\bnvlabs\b"),
    ("Microsoft", r"\bmicrosoft\s+research\b"),
    ("Google", r"\bgoogle\s+research\b"),
    ("Apple", r"\bapple\s+machine\s+learning\b"),
    ("OpenAI", r"\bopenai\s+(?:research|팀|연구팀|에서)\b"),
    ("Anthropic", r"\banthropic\s+(?:research|팀|연구팀|에서)\b"),
    ("DeepSeek", r"\bdeepseek(?:-ai|\s+팀|\s+연구팀)\b"),
    ("Hugging Face", r"\bhugging\s*face\s+(?:research|팀|연구팀)\b"),
    ("AllenAI", r"\ballenai\b|\bai2\s+research\b"),
    ("Stanford", r"\bstanford\s+university\b|\b스탠퍼드\s*대"),
    ("MIT", r"\bmassachusetts\s+institute\s+of\s+technology\b|\bmit\s+csail\b"),
    ("UC Berkeley", r"\buc\s+berkeley\b|\b버클리\s*대"),
    ("CMU", r"\bcarnegie\s+mellon\b|\bcmu\s+연구"),
    ("ETH Zurich", r"\beth\s+zurich\b|\beth\s+zürich\b"),
    ("ByteDance", r"\bbytedance(?:\s+seed|\s+research|\s+연구팀)?\b"),
    ("Alibaba", r"\balibaba\s+(?:research|group|cloud|damo)\b|\bqwen\s+team\b"),
    ("Tsinghua", r"\btsinghua\s+university\b|\b칭화대"),
    ("KAIST", r"\bkaist\b|\b카이스트\b"),
    ("Seoul National Univ.", r"\bseoul\s+national\s+university\b|\b서울대"),
)

_GITHUB_URL_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)")
_SHOWDOWN_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "into", "using", "via", "towards",
    "toward", "over", "under", "based", "large", "language", "model", "models", "llm", "llms",
    "neural", "deep", "learning", "machine", "artificial", "intelligence", "paper", "study",
    "framework", "method", "approach", "system", "systems", "analysis", "evaluation", "survey",
    "data", "task", "tasks", "training", "improving", "efficient", "better", "new", "novel",
    "beyond", "through", "across", "multi", "high", "real", "world", "open", "unified",
})


def extract_github_url(source: str) -> str | None:
    """Return the first real repository GitHub URL mentioned in the paper Markdown."""
    for match in _GITHUB_URL_RE.finditer(source):
        repo_path = match.group(1).rstrip(".,);:]'\"")
        lowered = repo_path.lower()
        if lowered.startswith("hundeok/arxiv-ai-blog") or "/issues" in lowered:
            continue
        return f"https://github.com/{repo_path}"
    return None


def extract_institution(source: str, github_url: str | None = None) -> str | None:
    """High-precision detection of research lab/university from official GitHub org or explicit authorship text."""
    gh = github_url or extract_github_url(source)
    if gh:
        m = re.search(r"github\.com/([A-Za-z0-9_.-]+)/", gh, flags=re.IGNORECASE)
        if m:
            org = m.group(1).lower()
            if org in GITHUB_ORG_INSTITUTIONS:
                return GITHUB_ORG_INSTITUTIONS[org]
    # Check the top ~3,200 chars (metadata + intro/background) to avoid false matches in AI panel banter.
    head = source[:3200]
    for label, pattern in INSTITUTION_PATTERNS:
        if re.search(pattern, head, flags=re.IGNORECASE):
            return label
    return None


def _extract_section_first_line(source: str, section_keyword: str, max_len: int = 84) -> str:
    pattern = rf"##[^\n]*{re.escape(section_keyword)}[^\n]*\n(.*?)(?=\n##\s|\Z)"
    match = re.search(pattern, source, flags=re.DOTALL)
    if not match:
        return ""
    for raw_line in match.group(1).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("###") or line.startswith("```"):
            continue
        cleaned = _clean_markdown_inline(re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line))
        if len(cleaned) >= 14:
            if len(cleaned) > max_len:
                return cleaned[: max_len - 1].rstrip() + "…"
            return cleaned
    return ""


def extract_role_lenses(source: str, fallback_subtitle: str) -> dict[str, str]:
    """Deterministically extract crisp, compact 1-line Engineer & PM/Founder highlights (0 API calls)."""
    short_fallback = fallback_subtitle[:83].rstrip() + "…" if len(fallback_subtitle) > 84 else fallback_subtitle
    eng = (
        _extract_section_first_line(source, "핵심 기술")
        or _extract_section_first_line(source, "실험 결과")
        or short_fallback
    )
    pm = (
        _extract_section_first_line(source, "세상에 미치는 영향")
        or _extract_section_first_line(source, "1분 핵심")
        or short_fallback
    )
    return {"eng": eng, "pm": pm}


def _tokenize_for_similarity(item: dict[str, Any]) -> list[str]:
    text = f"{item.get('original_title', '')} {item.get('korean_title', '')} {' '.join(item.get('tags', []))}"
    raw_tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}|[가-힣]{2,}", text.lower())
    return [tok for tok in raw_tokens if tok not in _SHOWDOWN_STOPWORDS]


def compute_tfidf_related_map(items: list[dict[str, Any]], top_k: int = 3) -> dict[str, list[str]]:
    """Compute top-K semantically related archive paper IDs for every paper using pure-Python TF-IDF."""
    n = len(items)
    if n <= 1:
        return {item["id"]: [] for item in items}

    doc_tokens: list[list[str]] = [_tokenize_for_similarity(item) for item in items]
    df: dict[str, int] = {}
    for tokens in doc_tokens:
        for tok in set(tokens):
            df[tok] = df.get(tok, 0) + 1

    idf = {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items() if count < n * 0.45}

    vectors: list[dict[str, float]] = []
    norms: list[float] = []
    inv_index: dict[str, list[int]] = {}
    for idx, tokens in enumerate(doc_tokens):
        tf: dict[str, float] = {}
        for tok in tokens:
            if tok in idf:
                tf[tok] = tf.get(tok, 0.0) + 1.0
        vec = {tok: freq * idf[tok] for tok, freq in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        vectors.append(vec)
        norms.append(norm)
        # Index top 12 highest-weight tokens per paper for fast candidate retrieval
        for tok, _ in sorted(vec.items(), key=lambda kv: kv[1], reverse=True)[:12]:
            inv_index.setdefault(tok, []).append(idx)

    related_map: dict[str, list[str]] = {}
    for idx, item in enumerate(items):
        vec_a = vectors[idx]
        norm_a = norms[idx]
        candidate_dots: dict[int, float] = {}
        for tok, wa in vec_a.items():
            postings = inv_index.get(tok)
            if not postings or len(postings) > 220:
                continue
            for j in postings:
                if j != idx:
                    candidate_dots[j] = candidate_dots.get(j, 0.0) + wa * vectors[j].get(tok, 0.0)

        scored: list[tuple[float, str]] = []
        topic_a = item.get("topic")
        for j, dot in candidate_dots.items():
            cos = dot / (norm_a * norms[j])
            if items[j].get("topic") == topic_a:
                cos += 0.04
            scored.append((cos, items[j]["id"]))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        picked = [pid for _, pid in scored[:top_k]]
        if len(picked) < top_k:
            for cand in items:
                cid = cand["id"]
                if cid != item["id"] and cid not in picked and cand.get("topic") == topic_a:
                    picked.append(cid)
                    if len(picked) == top_k:
                        break
        related_map[item["id"]] = picked
    return related_map


def select_best_showdown_pair(
    items: list[dict[str, Any]],
    existing_showdowns: list[dict[str, Any]],
    pool_size: int = 80,
) -> tuple[dict[str, Any], dict[str, Any], list[str]] | None:
    """Select the highest-signal pair of recent papers solving the same concrete problem (0 API calls)."""
    pool = [it for it in items[:pool_size] if it.get("quality", {}).get("score", 0) >= 80]
    if len(pool) < 2:
        pool = items[:pool_size]
    if len(pool) < 2:
        return None

    used_pairs = {
        tuple(sorted((str(s.get("paper_a_id", "")), str(s.get("paper_b_id", "")))))
        for s in existing_showdowns
    }
    recently_used_ids = set()
    for s in existing_showdowns[:4]:
        recently_used_ids.add(str(s.get("paper_a_id", "")))
        recently_used_ids.add(str(s.get("paper_b_id", "")))

    token_sets = [set(_tokenize_for_similarity(it)) for it in pool]
    best: tuple[float, int, int, list[str]] | None = None
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            pair_key = tuple(sorted((pool[i]["id"], pool[j]["id"])))
            if pair_key in used_pairs:
                continue
            shared = sorted(token_sets[i] & token_sets[j])
            if len(shared) < 2:
                continue
            # Require genuine overlap, not identical title revisions
            union_size = len(token_sets[i] | token_sets[j]) or 1
            jaccard = len(shared) / union_size
            if jaccard > 0.72:
                continue
            score = jaccard * 10.0 + min(len(shared), 5) * 0.6
            if pool[i].get("topic") == pool[j].get("topic"):
                score += 1.2
            if pool[i]["id"] in recently_used_ids or pool[j]["id"] in recently_used_ids:
                score -= 2.5
            if best is None or score > best[0]:
                best = (score, i, j, shared[:5])

    if best is None:
        return None
    _, i, j, shared_kw = best
    return pool[i], pool[j], shared_kw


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
    atomic_json_write(STATE_PATH, state)
    notify_telegram(f"⚖️ [논문 대조 분석] {entry['title']}", f"{SITE_URL}/#showdowns")
    print("Paper showdown generated:", showdown_id, json.dumps(usage, ensure_ascii=False))
    return entry


# Curated high-signal AI concept catalog for zero-token live glossary generation.
GLOSSARY_CATALOG: tuple[dict[str, Any], ...] = (
    {"slug": "ai-agent", "term": "AI Agent", "korean_name": "자율 AI 에이전트", "category": "에이전트", "definition": "환경을 관찰하고 계획·도구 호출·피드백 루프를 자율적으로 수행해 장기 목표를 달성하는 AI 시스템입니다.", "pattern": r"\bagent(?:s|ic)?\b|에이전트"},
    {"slug": "reasoning", "term": "Reasoning Model", "korean_name": "추론 특화 모델", "category": "추론", "definition": "단순 패턴 생성이 아니라 단계적 사고, 검증, 탐색을 통해 수학·코딩·논리 난제를 해결하는 모델 계열입니다.", "pattern": r"\breasoning\b|\bo1\b|\br1\b|추론"},
    {"slug": "multimodal", "term": "Multimodal AI", "korean_name": "멀티모달 AI", "category": "멀티모달", "definition": "텍스트·이미지·오디오·비디오·3D 등 이질적 모달리티를 단일 표현 공간에서 통합 이해·생성하는 기술입니다.", "pattern": r"\bmultimodal\b|\bmllm\b|멀티모달"},
    {"slug": "vlm", "term": "VLM", "korean_name": "비전-언어 모델", "category": "멀티모달", "definition": "시각 인코더와 대형 언어 모델을 결합해 이미지·영상 속 맥락을 읽고 질의응답 및 추론을 수행합니다.", "pattern": r"\bvlm(?:s)?\b|\bvision-language\b|비전-?언어"},
    {"slug": "diffusion", "term": "Diffusion Model", "korean_name": "확산 생성 모델", "category": "생성 모델", "definition": "노이즈를 점진적으로 제거하는 역확산 과정을 학습해 고해상도 이미지·영상·오디오·3D를 생성합니다.", "pattern": r"\bdiffusion\b|\bflow matching\b|확산\s*모델"},
    {"slug": "rl", "term": "Reinforcement Learning", "korean_name": "강화학습 (RL)", "category": "학습", "definition": "보상 신호를 극대화하도록 정책을 반복 개선하는 학습 패러다임으로, 최신 추론·에이전트 학습의 핵심입니다.", "pattern": r"\breinforcement learning\b|\brl\b|\bppo\b|\brlvr\b|강화학습"},
    {"slug": "grpo", "term": "GRPO", "korean_name": "그룹 상대 정책 최적화", "category": "학습", "definition": "별도의 가치 모델(Critic) 없이 동일 프롬프트의 그룹 내 상대 보상으로 정책을 최적화해 RL 메모리 비용을 크게 줄입니다.", "pattern": r"\bgrpo\b|그룹\s*상대\s*정책"},
    {"slug": "rlhf-dpo", "term": "RLHF / DPO", "korean_name": "선호도 정렬 학습", "category": "정렬", "definition": "인간 또는 AI의 선호 피드백 데이터를 바탕으로 모델 응답을 더 유용하고 안전하게 정렬하는 사후 학습 기법입니다.", "pattern": r"\brlhf\b|\bdpo\b|\bpreference optimization\b|선호도\s*정렬"},
    {"slug": "benchmark", "term": "Benchmark", "korean_name": "평가 벤치마크", "category": "평가", "definition": "모델의 추론·코딩·안전성·장기 수행력을 객관적이고 재현 가능한 지표로 측정하는 표준 시험 체계입니다.", "pattern": r"\bbenchmark(?:ing|s)?\b|벤치마크"},
    {"slug": "rag", "term": "RAG", "korean_name": "검색 증강 생성", "category": "지식·메모리", "definition": "외부 지식 베이스에서 관련 문서를 실시간 검색해 프롬프트에 주입함으로써 환각을 줄이고 최신성을 확보합니다.", "pattern": r"\brag\b|\bretrieval-augmented\b|검색\s*증강"},
    {"slug": "memory", "term": "Agent Memory", "korean_name": "장기 메모리 아키텍처", "category": "지식·메모리", "definition": "에이전트가 과거 상호작용·경험·사실을 구조화해 저장·회상함으로써 장기 과제 일관성을 유지하게 합니다.", "pattern": r"\bmemory\b|\bepisodic\b|장기\s*메모리"},
    {"slug": "moe", "term": "MoE", "korean_name": "전문가 혼합 (Mixture of Experts)", "category": "아키텍처", "definition": "입력 토큰마다 전체 파라미터 중 일부 전문가 서브네트워크만 활성화해 초거대 용량과 빠른 추론을 동시에 달성합니다.", "pattern": r"\bmoe\b|\bmixture of experts\b|전문가\s*혼합"},
    {"slug": "kv-cache", "term": "KV Cache", "korean_name": "키-값 캐시 최적화", "category": "효율·인프라", "definition": "어텐션 연산의 Key/Value 텐서를 재사용하고 압축·오프로딩해 장문 추론 지연 시간과 GPU 메모리를 절감합니다.", "pattern": r"\bkv[- ]cache\b|키-?값\s*캐시"},
    {"slug": "quantization", "term": "Quantization", "korean_name": "모델 양자화", "category": "효율·인프라", "definition": "가중치와 활성값을 FP8·INT4 등 저정밀도로 압축해 정확도 손실을 최소화하면서 추론 속도와 VRAM 효율을 높입니다.", "pattern": r"\bquantization\b|\bfp4\b|\bfp8\b|\bint4\b|양자화"},
    {"slug": "distillation", "term": "Knowledge Distillation", "korean_name": "지식 증류", "category": "효율·인프라", "definition": "대형 교사 모델의 추론 궤적과 출력 분포를 경량 학생 모델로 전이해 저비용 고성능 모델을 구축합니다.", "pattern": r"\bdistillation\b|\bdistill\b|지식\s*증류"},
    {"slug": "lora", "term": "LoRA / PEFT", "korean_name": "저랭크 적응 파인튜닝", "category": "학습", "definition": "원본 가중치를 동결한 채 소규모 저랭크 행렬만 학습해 최소 GPU 자원으로 도메인 특화 성능을 끌어올립니다.", "pattern": r"\blora\b|\bpeft\b|\blow-rank adaptation\b"},
    {"slug": "cot", "term": "Chain-of-Thought", "korean_name": "사고의 사슬 (CoT)", "category": "추론", "definition": "최종 답을 바로 출력하지 않고 중간 추론 단계를 명시적으로 전개하도록 유도해 복합 문제 해결 정확도를 높입니다.", "pattern": r"\bchain-of-thought\b|\bcot\b|사고의\s*사슬"},
    {"slug": "test-time", "term": "Test-Time Compute", "korean_name": "추론 시점 연산 확장", "category": "추론", "definition": "학습 크기를 키우는 대신 답변 생성 시 더 많은 탐색·검증·자기수정 연산을 투입해 지능을 끌어올리는 전략입니다.", "pattern": r"\btest-time\b|\binference-time\b|추론\s*시점"},
    {"slug": "world-model", "term": "World Model", "korean_name": "월드 모델", "category": "로보틱스·3D", "definition": "물리 세계의 역학과 인과관계를 내부 잠재 공간에 시뮬레이션해 미래 상태와 행동 결과를 예측하는 모델입니다.", "pattern": r"\bworld model(?:s)?\b|월드\s*모델"},
    {"slug": "robotics-vla", "term": "Robotics / VLA", "korean_name": "로보틱스 · 비전-언어-행동", "category": "로보틱스·3D", "definition": "시각 인식과 언어 지시를 로봇 관절·제어 액션으로 직접 매핑해 물리 환경 작업을 수행하는 체화 지능(Embodied AI)입니다.", "pattern": r"\brobot(?:ic|ics|s)?\b|\bvla\b|\bembodied\b|로보틱스|체화"},
    {"slug": "3d-gen", "term": "3D & Gaussian Splatting", "korean_name": "3D 생성 · 가우시안 스플래팅", "category": "로보틱스·3D", "definition": "단일/다중 시점 이미지나 텍스트에서 실시간 렌더링 가능한 3D 메시·가우시안 장면을 복원하거나 생성합니다.", "pattern": r"\b3d\b|\bgaussian splatting\b|\bnerf\b|3d\s*생성"},
    {"slug": "video-gen", "term": "Video Understanding & Gen", "korean_name": "비디오 이해 · 생성", "category": "멀티모달", "definition": "시간 축 일관성과 물리적 움직임을 유지하며 긴 영상을 분석하거나 고화질 비디오를 합성하는 연구 영역입니다.", "pattern": r"\bvideo\b|비디오"},
    {"slug": "code-gen", "term": "Code & SWE Agent", "korean_name": "코딩 · 소프트웨어 에이전트", "category": "에이전트", "definition": "저장소 탐색, 패치 작성, 테스트 실행, 디버깅까지 실제 소프트웨어 엔지니어링 파이프라인을 자동화합니다.", "pattern": r"\bcode generation\b|\bcoding agent\b|\bswe-bench\b|\bprogram synthesis\b|코드\s*생성|코딩\s*에이전트"},
    {"slug": "gui-agent", "term": "GUI / Computer-Use Agent", "korean_name": "컴퓨터·GUI 제어 에이전트", "category": "에이전트", "definition": "화면 스크린샷과 접근성 트리를 이해하고 클릭·타이핑·스크롤로 웹·OS 앱을 직접 조작하는 에이전트입니다.", "pattern": r"\bgui\b|\bcomputer[- ]use\b|\bweb agent\b|\bmobile agent\b|gui\s*에이전트"},
    {"slug": "tool-use", "term": "Tool Use / Function Calling", "korean_name": "도구 호출 · MCP 연동", "category": "에이전트", "definition": "언어 모델이 검색엔진, 코드 인터프리터, 데이터베이스, 외부 API를 구조화된 스키마로 호출해 한계를 확장합니다.", "pattern": r"\btool[- ]use\b|\bfunction calling\b|\bmcp\b|도구\s*호출"},
    {"slug": "multi-agent", "term": "Multi-Agent System", "korean_name": "멀티 에이전트 협업", "category": "에이전트", "definition": "역할이 분화된 다수의 에이전트가 토론·검증·분업 프로토콜로 협력해 단일 모델보다 높은 신뢰성을 달성합니다.", "pattern": r"\bmulti-agent\b|멀티\s*에이전트"},
    {"slug": "hallucination", "term": "Hallucination Mitigation", "korean_name": "환각 탐지 · 완화", "category": "정렬", "definition": "근거 없는 사실 생성을 탐지·교정하고 출처 기반 응답과 불확실성 보정(Calibration)을 강화하는 기술입니다.", "pattern": r"\bhallucination(?:s)?\b|환각"},
    {"slug": "safety", "term": "AI Safety & Red-Teaming", "korean_name": "AI 안전 · 레드티밍", "category": "정렬", "definition": "탈옥(Jailbreak)·프롬프트 인젝션·유해 출력을 사전에 공격 테스트하고 가드레일을 설계하는 보안·안전 분야입니다.", "pattern": r"\bsafety\b|\bjailbreak\b|\bred[- ]team\b|\bguardrail\b|안전성|레드티밍"},
    {"slug": "long-context", "term": "Long Context", "korean_name": "초장문 컨텍스트 처리", "category": "아키텍처", "definition": "수십만~수백만 토큰 입력에서도 정보 손실 없이 핵심을 찾아내는 위치 인코딩·희소 어텐션 기법입니다.", "pattern": r"\blong[- ]context\b|장문\s*컨텍스트"},
    {"slug": "attention", "term": "Efficient Attention", "korean_name": "어텐션 메커니즘 혁신", "category": "아키텍처", "definition": "선형·희소·플래시 어텐션 및 상태공간모델(SSM/Mamba)로 시퀀스 길이에 따른 제곱 복잡도 병목을 해소합니다.", "pattern": r"\battention\b|\bflashattention\b|\bmamba\b|\bstate space\b|어텐션"},
    {"slug": "synthetic-data", "term": "Synthetic Data", "korean_name": "합성 학습 데이터", "category": "학습", "definition": "강력한 모델이나 시뮬레이터로 고품질 문제·풀이·궤적 데이터를 생성해 인간 데이터 고갈 문제를 돌파합니다.", "pattern": r"\bsynthetic data\b|\bdata synthesis\b|합성\s*데이터"},
    {"slug": "verification", "term": "Verifier / Reward Model", "korean_name": "검증기 · 보상 모델", "category": "추론", "definition": "모델의 중간 추론 과정(PRM)이나 최종 결과(ORM)의 정오를 채점해 탐색 효율과 정확도를 끌어올립니다.", "pattern": r"\breward model\b|\bverifier\b|\bprocess reward\b|보상\s*모델|검증기"},
    {"slug": "speculative", "term": "Speculative Decoding", "korean_name": "추측 디코딩 가속", "category": "효율·인프라", "definition": "작은 초안 모델이 여러 토큰을 미리 제안하고 대형 모델이 한 번에 병렬 검증해 품질 저하 없이 생성 속도를 2~3배 높입니다.", "pattern": r"\bspeculative decoding\b|추측\s*디코딩"},
    {"slug": "audio-speech", "term": "Audio & Speech AI", "korean_name": "음성 · 오디오 AI", "category": "멀티모달", "definition": "저지연 음성 인식·합성·실시간 대화형 보이스 모델을 통합해 자연스러운 청각 인터페이스를 구현합니다.", "pattern": r"\bspeech\b|\baudio\b|\btts\b|\basr\b|음성\s*인식|오디오"},
    {"slug": "medical-bio", "term": "Medical & Bio AI", "korean_name": "의료 · 바이오 AI", "category": "응용", "definition": "임상 진단, 의료 영상 판독, 단백질·신약 설계 등 생명과학 난제에 특화된 도메인 파운데이션 모델 연구입니다.", "pattern": r"\bmedical\b|\bclinical\b|\bprotein\b|\bdrug discovery\b|의료|임상"},
    {"slug": "scaling", "term": "Scaling Laws", "korean_name": "스케일링 법칙", "category": "아키텍처", "definition": "모델 크기·데이터 양·연산량 증가에 따른 성능 향상을 수학적으로 예측해 최적의 학습 예산 배분을 설계합니다.", "pattern": r"\bscaling law\b|\bscaling\b|스케일링"},
)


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
        futs = {pool.submit(extract_arxiv_figure_url, pid): pid for pid in targets}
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


def build_best_papers_curation(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically curate overall Top 20 Hall of Fame and per-topic Top 5 must-reads (0 API calls)."""
    now_dt = datetime.now(timezone.utc)
    cutoff_45d = (now_dt - timedelta(days=45)).strftime("%Y-%m-%d")

    def metrics(provider: str, field: str) -> dict[str, int]:
        data = (reporting or {}).get(provider) or {}
        if data.get("status", "ok") != "ok":
            return {}
        return {pid: int(row.get(field) or 0) for pid, row in (data.get("papers") or {}).items()}

    ga_views = metrics("ga4", "views")
    gsc_clicks = metrics("gsc", "clicks")

    scored: list[tuple[float, dict[str, Any], list[str]]] = []
    for it in items:
        q_score = int((it.get("quality") or {}).get("score", 85))
        score = float(q_score)
        reasons: list[str] = [f"품질 {q_score}점"]
        if it.get("github_url"):
            score += 8.0
            reasons.append("🐙 코드 공개")
        if it.get("institution"):
            score += 7.0
            reasons.append(f"🏛 {it['institution']}")
        if it.get("figure_url"):
            score += 4.0
            reasons.append("📐 Figure")
        views = ga_views.get(it["id"], 0)
        clicks = gsc_clicks.get(it["id"], 0)
        if views > 0 or clicks > 0:
            score += min(8.0, views * 0.6 + clicks * 3.0)
            reasons.append("🔥 독자 인기")
        if str(it.get("published", "")) >= cutoff_45d:
            score += 5.0
            reasons.append("✨ 최신 핵심")
        scored.append((score, it, reasons[:4]))

    scored.sort(key=lambda row: (row[0], str(row[1].get("published", "")), row[1]["id"]), reverse=True)

    # Overall Top 20 with topic diversity cap (max 4 per primary topic)
    overall: list[dict[str, Any]] = []
    topic_cap: dict[str, int] = {}
    for score, it, reasons in scored:
        t = str(it.get("topic", "AI 연구"))
        if topic_cap.get(t, 0) >= 4:
            continue
        topic_cap[t] = topic_cap.get(t, 0) + 1
        overall.append({
            "id": it["id"],
            "rank": len(overall) + 1,
            "score": round(score, 1),
            "topic": t,
            "reasons": reasons,
        })
        if len(overall) >= 20:
            break

    # Per-topic Top 5 for top 8 research axes
    topic_totals: dict[str, int] = {}
    for it in items:
        t = str(it.get("topic", "AI 연구"))
        topic_totals[t] = topic_totals.get(t, 0) + 1
    top_axes = [t for t, _ in sorted(topic_totals.items(), key=lambda kv: (-kv[1], kv[0]))[:8]]

    by_topic: list[dict[str, Any]] = []
    for axis in top_axes:
        axis_entries = []
        for score, it, reasons in scored:
            if it.get("topic") == axis or axis in (it.get("tags") or []):
                axis_entries.append({
                    "id": it["id"],
                    "rank": len(axis_entries) + 1,
                    "score": round(score, 1),
                    "topic": axis,
                    "reasons": reasons,
                })
                if len(axis_entries) >= 5:
                    break
        if axis_entries:
            by_topic.append({"topic": axis, "items": axis_entries})

    return {"overall": overall, "by_topic": by_topic}


def build_research_lab(
    items: list[dict[str, Any]],
    reporting: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build zero-token Research Lab bundle: Best Top 20, Open Code Lab, Tech Lineage, and AI Glossary."""
    now_dt = datetime.now(timezone.utc)
    cutoff_30d = (now_dt - timedelta(days=30)).strftime("%Y-%m-%d")
    total_papers = max(1, len(items))
    recent_30d_total = max(1, sum(1 for it in items if str(it.get("published", "")) >= cutoff_30d))

    # 1. Open Code Lab (papers with verified GitHub URLs)
    code_papers = [it for it in items if it.get("github_url")]
    code_topic_counts: dict[str, int] = {}
    for cp in code_papers:
        t = str(cp.get("topic", "AI 연구"))
        code_topic_counts[t] = code_topic_counts.get(t, 0) + 1
    code_topics = [
        {"topic": t, "count": c}
        for t, c in sorted(code_topic_counts.items(), key=lambda x: (-x[1], x[0]))[:10]
    ]

    # 2. Tech Lineage (chronological monthly evolution by topic + top research institutions)
    topic_groups: dict[str, list[dict[str, Any]]] = {}
    inst_groups: dict[str, list[dict[str, Any]]] = {}
    for it in items:
        topic_groups.setdefault(str(it.get("topic", "AI 연구")), []).append(it)
        inst = str(it.get("institution", "")).strip()
        if inst:
            inst_groups.setdefault(inst, []).append(it)

    lineage_by_topic = []
    for topic, grp in sorted(topic_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:8]:
        by_month: dict[str, list[dict[str, Any]]] = {}
        for p in grp:
            m = str(p.get("published", ""))[:7]
            if len(m) == 7:
                by_month.setdefault(m, []).append(p)
        months_list = []
        for m in sorted(by_month.keys(), reverse=True)[:6]:
            mp = by_month[m]
            ranked = sorted(
                mp,
                key=lambda x: (
                    1 if x.get("github_url") else 0,
                    1 if x.get("institution") else 0,
                    int((x.get("quality") or {}).get("score", 85)),
                    str(x.get("published", "")),
                ),
                reverse=True,
            )
            months_list.append({
                "month": m,
                "count": len(mp),
                "paper_ids": [p["id"] for p in ranked[:3]],
            })
        lineage_by_topic.append({
            "topic": topic,
            "total": len(grp),
            "months": months_list,
        })

    lineage_by_institution = [
        {
            "institution": inst,
            "count": len(grp),
            "paper_ids": [p["id"] for p in grp[:6]],
        }
        for inst, grp in sorted(inst_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:12]
    ]

    # 3. Live AI Glossary (curated definitions matched across all 1,800+ papers)
    searchable = [
        (
            it,
            f"{it.get('original_title', '')} {it.get('korean_title', '')} {it.get('korean_subtitle', '')} {' '.join(it.get('tags', []))}".lower(),
        )
        for it in items
    ]
    glossary_entries = []
    for spec in GLOSSARY_CATALOG:
        pat = re.compile(spec["pattern"], re.IGNORECASE)
        matched = [it for it, blob in searchable if pat.search(blob)]
        if len(matched) < 3:
            continue
        recent_cnt = sum(1 for it in matched if str(it.get("published", "")) >= cutoff_30d)
        overall_share = len(matched) / total_papers
        recent_share = recent_cnt / recent_30d_total
        momentum = "rising" if (recent_cnt >= 3 and recent_share >= overall_share * 1.15) else "steady"
        top_matches = sorted(
            matched,
            key=lambda x: (
                str(x.get("published", ""))[:7],
                1 if x.get("github_url") else 0,
                int((x.get("quality") or {}).get("score", 85)),
            ),
            reverse=True,
        )
        glossary_entries.append({
            "slug": spec["slug"],
            "term": spec["term"],
            "korean_name": spec["korean_name"],
            "category": spec["category"],
            "definition": spec["definition"],
            "count": len(matched),
            "recent_30d_count": recent_cnt,
            "momentum": momentum,
            "paper_ids": [p["id"] for p in top_matches[:4]],
        })

    glossary_entries.sort(key=lambda e: (-e["recent_30d_count"], -e["count"], e["term"]))

    return {
        "algorithm_version": "research-lab-v2",
        "generated_at": now_iso(),
        "total_papers": len(items),
        "best_papers": build_best_papers_curation(items, reporting),
        "code_lab": {
            "total": len(code_papers),
            "topics": code_topics,
            "paper_ids": [p["id"] for p in code_papers],
        },
        "lineage": {
            "by_topic": lineage_by_topic,
            "by_institution": lineage_by_institution,
        },
        "glossary": glossary_entries,
    }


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
    atomic_json_write(STATE_PATH, state)
    notify_telegram(f"🗞️ [특집 리포트 #{issue_no}] {entry['title']}", f"{SITE_URL}/#lab")
    print("Deep dossier generated:", dossier_id, json.dumps(usage, ensure_ascii=False))
    return entry


def rebuild_metadata(state: dict[str, Any]) -> None:
    records = [
        record for record in state["papers"].values()
        if record.get("status") == "published" and (CONTENT_DIR / record["filename"]).exists()
    ]
    # Preserve the timestamp returned by arXiv for ordering; the displayed date
    # intentionally remains compact (YYYY-MM-DD).
    # Newest first in the UI; old publications remain in the archive forever.
    records.sort(key=lambda record: (record.get("paper", {}).get("published", ""), record.get("id", "")), reverse=True)
    items = []
    quality_items = []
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
        if github_url:
            item["github_url"] = github_url
        if institution:
            item["institution"] = institution
        figure_url = str(record.get("figure_url") or "").strip()
        if figure_url:
            item["figure_url"] = figure_url
        items.append(item)
        quality_items.append({
            "audit": audit_article(item, source, REQUIRED_SECTIONS),
            "id": item["id"],
            "filename": item["filename"],
            "published": item["published"],
            "topic": item["topic"],
            **quality,
        })
    related_map = compute_tfidf_related_map(items, top_k=3)
    for item in items:
        item["related_ids"] = related_map.get(item["id"], [])
    atomic_json_write(METADATA_PATH, items)
    quality_summary = {
        "total": len(quality_items),
        "ready": sum(item["status"] == "ready" for item in quality_items),
        "needs_review": sum(item["status"] == "needs_review" for item in quality_items),
        "average_score": round(sum(item["score"] for item in quality_items) / len(quality_items), 1) if quality_items else 0,
    }
    atomic_json_write(QUALITY_REPORT_PATH, {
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
        urls.append(f"  <url><loc>{canonical}</loc><lastmod>{item['published']}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>")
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

    for record in work:
        if daily_meter(state)["estimated_usd"] >= DAILY_BUDGET_USD:
            report["budget_reached"] = True
            report["skipped"] += 1
            continue
        reason = review_reason(record, state)
        if reason:
            record.update({"status": "review", "last_error": reason, "updated_at": now_iso()})
            report["skipped"] += 1
            continue
        paper = record["paper"]
        try:
            source_text = download_pdf_text(paper)
            markdown, _ = generate_markdown(paper, source_text, state=state, report=report)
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
                **({"figure_url": figure_url} if figure_url else {}),
            })
            notify_telegram(record["korean_title"], f"{SITE_URL}/papers/{record['id']}")
            report["generated"] += 1
            daily_meter(state)["publications"] += 1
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
        atomic_json_write(STATE_PATH, state)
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
    state = load_state()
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
