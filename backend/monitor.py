"""Cross-check independent reporting and publication jobs without any network access."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from archive_integrity import read_archive


def issues(publication, reporting, now):
    def timely(value, hours):
        try:
            age = now - datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (ValueError, AttributeError, TypeError):
            return False
        return timedelta(0) <= age <= timedelta(hours=hours)

    problems = []
    last = publication.get("last_publication_run") or {}
    if not timely(last.get("finished_at"), 18):
        problems.append("publication_missing_or_stale")
    if last.get("health") == "degraded":
        problems.append("publication_degraded")
    for name in ("ga4", "gsc"):
        data = reporting.get(name) or {}
        if data.get("status") != "ok" or not timely(data.get("collected_at"), 36):
            problems.append(name + "_missing_or_stale")
    return problems


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    found = issues(read_archive(root / "frontend/public/content/pipeline-status.json"),
                   read_archive(root / "backend/state/reporting-metrics.json"),
                   datetime.now(timezone.utc))
    for code in found:
        print("::error::" + code)
    if found:
        raise SystemExit(1)
    print("Publication and reporting timestamps within limits")
