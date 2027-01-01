"""Offline editorial triage. No automatic publication changes or model calls."""
import re
from collections import Counter
from claim_guard import assess


RESULTS = re.compile(r"^##(?!#)[^\n]*실험 결과 분석[^\n]*\n(.*?)(?=^##(?!#)|^<script\b|\Z)", re.M | re.S)
LOCATOR = re.compile(r"(?<!\w)(표|그림|tables?|figures?|figs?\.?)\s*([1-9]\d{0,2})(?![\da-z]|[.]\d)", re.I)


def pdf_locators(markdown, evidence):
    """Match explicit numeric references, not the interpretation of a result."""
    def refs(text):
        return {("table" if label.lower().startswith(("표", "tab")) else "figure") + ":" + number
                for label, number in LOCATOR.findall(text)}
    section = RESULTS.search(markdown)
    requested = refs(section[1]) if section else set()
    if not requested:
        return {}
    found = refs(evidence or "")
    return {"requested": sorted(requested), "not_found": sorted(requested - found)}


def comparison_drafts(items, rows, report, limit=6):
    """Internal reading briefs only. Never infer a ranking from unrelated metrics."""
    audit = {row["id"]: row for row in rows}
    gsc = (report or {}).get("gsc") or {}
    metrics = gsc.get("papers", {}) if gsc.get("status") == "ok" else {}
    pool = {}
    for item in items:
        key = item["id"]
        row = audit[key]
        if row["urgent"] or not row.get("result") or item["quality"]["status"] != "ready":
            continue
        pid = item.get("source_id") or key
        if not re.fullmatch(r"\d{4}_\d{4,5}v\d+", pid):
            continue
        pool[key] = {"id": key, "title": item["korean_title"], "result": row["result"],
                     "source": "https://arxiv.org/abs/" + pid.replace("_", "."),
                     "check": row["issues"]}
    used, drafts = set(), []
    topics = {item["id"]: item["topic"] for item in items}
    def base(key):
        return pool[key]["source"].rsplit("v", 1)[0]
    def priority(item):
        counts = metrics.get(item["id"]) or {}
        return (counts.get("clicks") or 0, counts.get("impressions") or 0, item["published"], item["id"])
    for item in sorted(items, key=priority, reverse=True):
        key = item["id"]
        if key not in pool or base(key) in used:
            continue
        for other in item.get("related_ids", []):
            if other not in pool or topics[other] != topics[key] or base(other) in used or base(key) == base(other):
                continue
            drafts.append({"topic": item["topic"], "papers": [pool[key], pool[other]],
                           "question": "두 실험의 평가 대상·분모·기준 모델은 같은가? 다른 조건과 적용 한계를 원문에서 확인할 것."})
            used.update((base(key), base(other)))
            break
        if len(drafts) >= limit:
            break
    return drafts


def inspect_draft(record, source, audit):
    abstract = record["paper"].get("summary", "")
    holds, warnings = assess(source, abstract)
    issues = set(audit["flags"]) | set(holds) | set(warnings)
    if not abstract:
        issues.add("abstract_unavailable")
    if source.startswith("> **출처 미확인**"):
        issues.add("source_unconfirmed")
    if not audit["mentions_limit"]:
        issues.add("check_limits")
    section = RESULTS.search(source)
    result = next((line.strip(" *-") for line in section[1].splitlines()
                   if re.search(r"\d", line) and not line.startswith(("#", ">"))), "") if section else ""
    missing = (record.get("pdf_locators") or {}).get("not_found")
    if missing and not record.get("reviewed_on"):
        issues.add("pdf_locator_not_found")
    return {"id": record["id"], "reviewed_on": record.get("reviewed_on"),
            "result": result.replace("**","")[:300], "missing_locators": missing or [],
            "issues": sorted(issues), "urgent": bool(holds or audit["flags"] or "source_unconfirmed" in issues)}


def queue(rows, report):
    gsc = (report or {}).get("gsc") or {}
    metrics = gsc.get("papers", {}) if gsc.get("status") == "ok" else {}
    reasons = Counter()
    candidates = []
    for row in rows:
        reasons.update(row["issues"])
        if row["reviewed_on"] and not row["urgent"]:
            continue
        counts = metrics.get(row["id"]) or {}
        exposure = counts.get("impressions")
        if not row["issues"] and not exposure:
            continue
        tier = ("source" if row["urgent"] else
                "claim" if {"absolute_language", "point_baseline_unclear"} & set(row["issues"]) else
                "evidence" if {"percent_needs_source", "pdf_locator_not_found"} & set(row["issues"]) else "other")
        candidates.append({**{k:v for k,v in row.items() if k != "result"}, "tier": tier, "impressions": exposure})
    candidates.sort(key=lambda r: (("source", "claim", "evidence", "other").index(r["tier"]),
                                   -(r["impressions"] or 0), -len(r["issues"]), r["id"]))
    return {"scope": "abstract-and-available-pdf-locators-v2", "scanned": len(rows),
            "reviewed": sum(bool(r["reviewed_on"]) for r in rows),
            "gsc_through": gsc.get("end_date") if metrics else None,
            "flags": dict(sorted(reasons.items())), "candidates": len(candidates),
            "next": candidates[:40]}
