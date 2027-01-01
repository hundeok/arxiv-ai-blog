"""Static HTML for article and briefing routes. No model or publication side effects."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

from desk_settings import ADSENSE_CLIENT, GA_MEASUREMENT_ID, SITE_URL

EFFICIENCY = json.loads((Path(__file__).resolve().parents[1] / "frontend/src/efficiency-guide.json").read_text(encoding="utf-8"))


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
    guide_html = ""
    if slug in EFFICIENCY["papers"]:
        guide_html = (
            f'<aside class="related"><a href="{html.escape(EFFICIENCY["path"])}" '
            f"""onclick="window.gtag?.('event','guide_open',{{guide_id:'efficiency',paper_id:'{slug}'}})">"""
            f'비교 읽기 · {html.escape(EFFICIENCY["title"])} →</a></aside>'
        )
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
        f'{guide_html}{related_html}'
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
