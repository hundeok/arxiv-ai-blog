"""Fail closed before spending or replacing the published archive."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key in archive")
        result[key] = value
    return result


def read_archive(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)


def published_records(state, content, metadata):
    papers = state["papers"]
    if not isinstance(papers, dict):
        raise ValueError("invalid archive records")
    records, filenames = {}, set()
    for key, record in papers.items():
        filename = record["filename"]
        if (record["id"] != key or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", key)
                or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*\.md", filename)):
            raise ValueError("archive identity invalid")
        if filename.casefold() in filenames:
            raise ValueError("duplicate archive filename")
        filenames.add(filename.casefold())
        path = content / filename
        if path.is_symlink():
            raise ValueError("unexpected archive symlink")
        if record["status"] != "published":
            continue
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"missing or empty published article: {key}")
        records[key] = record
        if "source_id" in record:
            source_id = record["source_id"]
            if (not re.fullmatch(r"\d{4}_\d{4,5}v\d+", source_id)
                    or source_id.split("v")[0] != key.split("v")[0]
                    or record["paper"]["pdf_link"] != "https://arxiv.org/pdf/" + source_id.replace("_", ".")):
                raise ValueError("invalid source revision")

    previous = read_archive(metadata) if metadata.exists() else []
    if not isinstance(previous, list):
        raise ValueError("invalid archive index")
    seen = set()
    for item in previous:
        key = item["id"]
        if key in seen or key not in records or records[key]["filename"] != item["filename"]:
            raise ValueError("published archive identity changed")
        seen.add(key)
    return list(records.values())


def validate_related(items):
    ids = {item["id"] for item in items}
    for item in items:
        links = item["related_ids"]
        if item["id"] in links or len(set(links)) != len(links) or not ids.issuperset(links):
            raise ValueError("invalid related article references")


def verify_snapshot(root, site):
    public = root / "frontend" / "public"
    content = public / "content"
    metadata = content / "metadata.json"
    state = read_archive(root / "backend" / "state" / "pipeline-state.json")
    records = published_records(state, content, metadata)
    items = read_archive(metadata)
    expected = sorted(records, key=lambda r: (r["paper"].get("published", ""), r["id"]), reverse=True)
    if not items or [item["id"] for item in items] != [r["id"] for r in expected]:
        raise ValueError("archive order or membership mismatch")
    validate_related(items)
    locations = [el.text for el in ET.parse(public / "sitemap.xml").findall(
        "{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    if len(locations) != len(set(locations)):
        raise ValueError("duplicate sitemap URL")
    prefix = site + "/papers/"
    indexed = set()
    for item in items:
        key = item["id"]
        page = (public / "papers" / key / "index.html").read_text(encoding="utf-8")
        source = (content / item["filename"]).read_text(encoding="utf-8")
        revision = state["papers"][key].get("source_id")
        if revision != item.get("source_id"):
            raise ValueError("source revision not synchronized")
        if revision:
            url = state["papers"][key]["paper"]["pdf_link"]
            if f"({url})" not in source.split("## ")[0] or url not in page:
                raise ValueError("published source revision mismatch")
        excluded = source.startswith("> **출처 미확인**")
        canonical = f'<link rel="canonical" href="{prefix}{key}">'
        if not source.strip() or canonical not in page or excluded != ('content="noindex,follow"' in page):
            raise ValueError(f"page or indexing mismatch: {key}")
        if not excluded:
            indexed.add(prefix + key)
    if indexed != {url for url in locations if url.startswith(prefix)}:
        raise ValueError("paper sitemap mismatch")
    return {"records": len(state["papers"]), "articles": len(items),
            "indexed_urls": len(indexed), "sitemap_urls": len(locations)}


if __name__ == "__main__":
    from desk_settings import SITE_URL
    print(json.dumps(verify_snapshot(Path(__file__).resolve().parents[1], SITE_URL)))
