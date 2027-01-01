"""Read-only evidence checklist. Never infer factual accuracy from string overlap."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def version_drift(records, content):
    """Compare three independent identifiers without changing public URLs."""
    drift = {}
    for key, record in records.items():
        if not re.fullmatch(r"\d{4}_\d{4,5}v\d+", key):
            continue
        link = record["paper"].get("pdf_link") or ""
        def version(text):
            match = re.search(r"https?://arxiv\.org/(?:pdf|abs|html)/(\d{4}\.\d{4,5}v\d+)\b", text)
            return match[1].replace(".", "_") if match else None
        ledger = version(link)
        body = None
        if record["status"] == "published":
            text = (content / record["filename"]).read_text(encoding="utf8")
            body = version(re.split(r"<script\b|^## ", text, maxsplit=1, flags=re.M | re.I)[0])
        expected = record.get("source_id", key)
        if ledger != expected or (record["status"] == "published" and body != expected):
            drift[key] = {"status": record["status"], "ledger": ledger, "body": body}
    return drift


def checklist(root=ROOT):
    baseline = (root / "docs/QUALITY_BASELINE.md").read_text(encoding="utf8")
    ids = re.findall(r"\d{4}_\d+v\d+", baseline.split("## 검수 절차")[0])
    if len(ids) != 39 or len(set(ids)) != 39:
        raise ValueError("Expected 39 distinct frozen IDs")
    state = root / "backend/state"
    records = json.loads((state / "pipeline-state.json").read_text(encoding="utf8"))["papers"]
    report = json.loads((state / "quality-report.json").read_text(encoding="utf8"))
    audits = {r["id"]: r["audit"] for r in report["items"]}
    flagged = {key for key, audit in audits.items() if audit["flags"]}
    rows = []
    for key in ids:
        record = records[key]
        path = root / "frontend/public/content" / record["filename"]
        text = re.split(r"<script\b", path.read_text(encoding="utf8"), flags=re.I)[0]
        abstract = record["paper"].get("summary") or ""
        url = record["paper"].get("pdf_link")
        # Literal differences include rounding, formatting and full-text-only results.
        percentages = sorted(set(re.findall(r"\d+\.\d+%", text)) -
                             set(re.findall(r"\d+\.\d+%", abstract)))
        rows.append({"id": key, "abstract": bool(abstract.strip()),
                     "ledger_link_in_body": bool(url and url in text),
                     "check_decimal_percent": percentages, **audits[key]})
    return {"sample": rows, "version_drift": version_drift(records, root / "frontend/public/content"),
            "overlap": sorted(flagged.intersection(ids)),
            "other_flags": sorted(flagged.difference(ids))}


if __name__ == "__main__":
    print(json.dumps(checklist(), ensure_ascii=False, indent=2))
