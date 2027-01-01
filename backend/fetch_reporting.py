"""Read-only GA4 Data API & Google Search Console daily metrics collector.

Reads credentials exclusively from environment variables (GitHub Actions Secrets):
  - GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON: raw JSON string of service account key
  - GA4_PROPERTY_ID: numeric GA4 property ID (e.g. "546691773")
  - GSC_SITE_URL: Search Console property URL (default: https://arxiv-ai-blog.vercel.app/)

Saves aggregated page-level metrics into `backend/state/reporting-metrics.json`
(outside `frontend/public/`). Never stores PII or raw user search queries.
Failure in either API is non-fatal: previous good metrics are preserved and a
warning status is recorded.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import service_account

import pipeline


REPORTING_PATH = pipeline.STATE_DIR / "reporting-metrics.json"
DEFAULT_SITE_URL = f"{pipeline.SITE_URL.rstrip('/')}/"
SCOPES = (
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
)
PAPER_PATH_RE = re.compile(r"/papers/([A-Za-z0-9_.-]+)")


def extract_paper_id_from_path(path_or_url: str) -> str | None:
    match = PAPER_PATH_RE.search(path_or_url or "")
    if not match:
        return None
    return match.group(1).rstrip("/")


def _load_credentials() -> service_account.Credentials:
    raw = os.environ.get("GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise RuntimeError("GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON is not configured")
    info = json.loads(raw)
    creds = service_account.Credentials.from_service_account_info(info, scopes=list(SCOPES))
    creds.refresh(GoogleAuthRequest())
    return creds


def _post_json(url: str, token: str, payload: dict[str, Any], timeout: int = 25) -> dict[str, Any]:
    req = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_ga4_metrics(token: str, property_id: str, days: int = 28) -> dict[str, Any]:
    if not property_id:
        raise RuntimeError("GA4_PROPERTY_ID is not configured")
    url = f"https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport"
    body = {
        "dateRanges": [{"startDate": f"{days}daysAgo", "endDate": "yesterday"}],
        "dimensions": [{"name": "pagePath"}],
        "metrics": [{"name": "screenPageViews"}, {"name": "engagementRate"}],
        "orderBys": [{"metric": {"metricName": "screenPageViews"}, "desc": True}],
        "limit": 250,
    }
    data = _post_json(url, token, body)
    aggregate = _post_json(url, token, {"dateRanges": body["dateRanges"], "metrics": body["metrics"]})
    totals = (aggregate.get("rows") or [{}])[0].get("metricValues", [])
    if len(totals) != 2:
        raise ValueError("Missing GA4 site totals")
    total_views = int(totals[0]["value"])
    avg_eng = round(float(totals[1]["value"]) * 100, 1)
    by_paper: dict[str, dict[str, Any]] = {}

    for row in data.get("rows", []):
        dims = row.get("dimensionValues", [])
        mets = row.get("metricValues", [])
        if not dims or len(mets) < 2:
            continue
        path = str(dims[0].get("value", ""))
        views = int(float(mets[0].get("value", 0) or 0))
        eng = float(mets[1].get("value", 0) or 0.0)



        paper_id = extract_paper_id_from_path(path)
        if paper_id:
            prev = by_paper.get(paper_id, {"views": 0, "weighted_eng": 0.0})
            prev["views"] += views
            prev["weighted_eng"] += eng * views
            by_paper[paper_id] = prev

    papers_clean = {
        pid: {
            "views": stats["views"],
            "engagement_rate": round(stats["weighted_eng"] / stats["views"], 4) if stats["views"] else 0.0,
        }
        for pid, stats in by_paper.items()
    }

    return {
        "status": "ok",
        "error": None,
        "collected_at": pipeline.now_iso(),
        "total_page_views": total_views,
        "scope": "site_complete_days",
        "engagement_rate_pct": avg_eng,
        "papers": papers_clean,
    }


def fetch_gsc_metrics(token: str, site_url: str, days: int = 28) -> dict[str, Any]:
    encoded_site = quote(site_url, safe="")
    url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
    end_date = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    start_date = end_date - timedelta(days=days - 1)

    # 1. Site-wide aggregate (no queries stored)
    site_resp = _post_json(url, token, {
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
    })
    site_row = (site_resp.get("rows") or [{}])[0]

    # 2. Page-level breakdown (no raw user queries stored)
    page_resp = _post_json(url, token, {
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat(),
        "dimensions": ["page"],
        "rowLimit": 250,
    })
    by_paper: dict[str, dict[str, Any]] = {}
    for row in page_resp.get("rows", []):
        keys = row.get("keys") or []
        if not keys:
            continue
        paper_id = extract_paper_id_from_path(str(keys[0]))
        if not paper_id:
            continue
        clicks = int(round(float(row.get("clicks", 0) or 0)))
        impressions = int(round(float(row.get("impressions", 0) or 0)))
        pos = float(row.get("position", 0) or 0)
        prev = by_paper.get(paper_id, {"clicks": 0, "impressions": 0, "pos_weighted": 0.0})
        prev["clicks"] += clicks
        prev["impressions"] += impressions
        prev["pos_weighted"] += pos * max(1, impressions)
        by_paper[paper_id] = prev

    papers_clean = {
        pid: {
            "clicks": s["clicks"],
            "impressions": s["impressions"],
            "avg_position": round(s["pos_weighted"] / max(1, s["impressions"]), 1),
        }
        for pid, s in by_paper.items()
    }
    return {
        "status": "ok",
        "error": None,
        "collected_at": pipeline.now_iso(),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "site_clicks": int(round(float(site_row.get("clicks", 0) or 0))),
        "site_impressions": int(round(float(site_row.get("impressions", 0) or 0))),
        "avg_ctr_pct": round(float(site_row.get("ctr", 0) or 0) * 100, 2),
        "avg_position": round(float(site_row.get("position", 0) or 0), 1),
        "papers": papers_clean,
    }


def collect_reporting_metrics(days: int = 28) -> dict[str, Any]:
    previous = pipeline.load_json(REPORTING_PATH, {
        "algorithm_version": "reporting-v1",
        "window_days": days,
        "updated_at": None,
        "ga4": {"status": "unconfigured", "papers": {}},
        "gsc": {"status": "unconfigured", "papers": {}},
    })
    result = {
        "algorithm_version": "reporting-v1",
        "window_days": days,
        "updated_at": pipeline.now_iso(),
        "ga4": previous.get("ga4", {"status": "unconfigured", "papers": {}}),
        "gsc": previous.get("gsc", {"status": "unconfigured", "papers": {}}),
    }

    try:
        creds = _load_credentials()
        token = creds.token
    except Exception as exc:
        err = pipeline.public_error_code(exc)
        result["ga4"] = {**result["ga4"], "status": "warning", "error": err}
        result["gsc"] = {**result["gsc"], "status": "warning", "error": err}
        pipeline.atomic_json_write(REPORTING_PATH, result)
        print("Reporting credentials unavailable (non-fatal):", err)
        return result

    property_id = os.environ.get("GA4_PROPERTY_ID", "").strip()
    try:
        result["ga4"] = fetch_ga4_metrics(token, property_id, days=days)
    except Exception as exc:
        err = pipeline.public_error_code(exc)
        result["ga4"] = {**result["ga4"], "status": "warning", "error": err}
        print("GA4 fetch failed (non-fatal, kept previous data):", err)

    site_url = os.environ.get("GSC_SITE_URL", DEFAULT_SITE_URL).strip() or DEFAULT_SITE_URL
    try:
        result["gsc"] = fetch_gsc_metrics(token, site_url, days=days)
    except Exception as exc:
        err = pipeline.public_error_code(exc)
        result["gsc"] = {**result["gsc"], "status": "warning", "error": err}
        print("GSC fetch failed (non-fatal, kept previous data):", err)

    pipeline.atomic_json_write(REPORTING_PATH, result)
    print(
        "Reporting summary:",
        json.dumps(
            {
                "ga4_status": result["ga4"].get("status"),
                "ga4_views": result["ga4"].get("total_page_views", 0),
                "ga4_papers": len(result["ga4"].get("papers", {})),
                "gsc_status": result["gsc"].get("status"),
                "gsc_clicks": result["gsc"].get("site_clicks", 0),
                "gsc_impressions": result["gsc"].get("site_impressions", 0),
                "gsc_papers": len(result["gsc"].get("papers", {})),
            },
            ensure_ascii=False,
        ),
    )
    return result


if __name__ == "__main__":
    collect_reporting_metrics()
    pipeline.rebuild_only()
