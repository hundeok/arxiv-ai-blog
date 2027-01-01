"""Offline topic classification, card copy, article quality and research metadata."""
from __future__ import annotations

import re
from typing import Any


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


def assess_content_quality(record: dict[str, Any], source: str) -> dict[str, Any]:
    """Audit published content without making a model or network request.

    This is deliberately a prioritisation signal, not an academic truth score.
    Existing posts stay public; a low result simply makes a post easier to find
    in the editorial review queue.
    """
    # Optional archived discussion cannot supply missing sections or length.
    source = re.split(r"<script\b", source, maxsplit=1, flags=re.I)[0]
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
