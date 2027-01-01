"""Offline editorial triage. No automatic publication changes or model calls."""
from collections import Counter
from claim_guard import assess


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
    return {"id": record["id"], "reviewed_on": record.get("reviewed_on"),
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
                "evidence" if "percent_needs_source" in row["issues"] else "other")
        candidates.append({**row, "tier": tier, "impressions": exposure})
    candidates.sort(key=lambda r: (("source", "claim", "evidence", "other").index(r["tier"]),
                                   -(r["impressions"] or 0), -len(r["issues"]), r["id"]))
    return {"scope": "abstract-only-v1", "scanned": len(rows),
            "reviewed": sum(bool(r["reviewed_on"]) for r in rows),
            "gsc_through": gsc.get("end_date") if metrics else None,
            "flags": dict(sorted(reasons.items())), "candidates": len(candidates),
            "next": candidates[:40]}
