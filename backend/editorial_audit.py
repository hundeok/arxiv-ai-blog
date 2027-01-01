"""Offline review flags, independent of publication and ranking."""
import re
from collections import Counter


def audit_article(item, source, sections):
    article = re.split(r"<script\b", source, maxsplit=1, flags=re.I)[0]
    body = re.sub(r"^>.*$", "", article, flags=re.M)
    headings = list(re.finditer(r"^(#{1,6})[ \t]+([^\n]+)", body, flags=re.M))
    blocks = []
    for index, heading in enumerate(headings):
        level = len(heading[1])
        if level not in (2, 3):
            continue
        end = next((h.start() for h in headings[index + 1:] if len(h[1]) <= level), len(body))
        # A child heading is not evidence, but its paragraphs count for the parent.
        text = re.sub(r"^#{1,6}[ \t]+.*$", "", body[heading.end():end], flags=re.M)
        blocks.append((heading[2], text))
    flags = []
    if any(name.strip().casefold() in {"john doe", "jane doe"} for name in item.get("authors", [])):
        flags.append("check_placeholder_author")
    if body.rstrip().endswith((",", "，")):
        flags.append("check_truncated_ending")
    for name in sections:
        found = [text for title, text in blocks if name in title]
        if not found:
            flags.append("missing:" + name)
        elif not any(re.search(r"[가-힣a-zA-Z0-9]", text) for text in found):
            flags.append("empty:" + name)
    lines = [re.sub(r"\W+", "", line) for line in body.splitlines() if not line.startswith("#")]
    if any(n > 1 for line, n in Counter(lines).items() if len(line) >= 28):
        flags.append("repeated_line")
    subtitle = item.get("korean_subtitle", "").strip()
    if not subtitle or subtitle in (item.get("korean_title"), "이 연구의 핵심 문제와 해결 접근을 간결하게 해설합니다."):
        flags.append("generic_subtitle")
    pid = item.get("source_id", item["id"]).removeprefix("post_").replace("_", ".")
    links = re.findall(r"https?://arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5}(?:v\d+)?)(?:\.pdf)?(?=[\s)\]#?]|$)", article)
    if not links:
        flags.append("missing_arxiv_source")
    elif re.fullmatch(r"\d{4}\.\d+(?:v\d+)?", pid) and pid not in links:
        flags.append("check_source_version")
    results = " ".join(text for title, text in blocks if "실험 결과" in title)
    return {"flags": flags, "has_numeric_result": bool(re.search(r"\d", results)),
            "mentions_limit": bool(re.search(r"한계|제약|불확실|검증이 필요|주의해야", body))}


def summarize(rows):
    return {
        "version": "audit-v3-shadow",
        "sample_size": len(rows),
        "flagged": sum(bool(row["audit"]["flags"]) for row in rows),
        "reasons": dict(Counter(flag for row in rows for flag in row["audit"]["flags"])),
    }
