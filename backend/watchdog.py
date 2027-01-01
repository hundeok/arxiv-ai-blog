"""Standalone macOS check. No tokens, Git checkout or Telegram required."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from monitor import issues

ROOT = Path.home() / "Backups/ArXivDesk"
SITE = "https://arxiv-ai-blog.vercel.app/content/"
MAIN = "https://api.github.com/repos/hundeok/arxiv-ai-blog/branches/main"


def fetch(url):
    data = subprocess.check_output(
        ["/usr/bin/curl", "-q", "-fs", "--max-time", "15", "--retry", "1",
         "--max-filesize", "8000000", url], timeout=35)
    return json.loads(data)


def backup_ok(root, now):
    line = (root / "check.log").read_text().splitlines()[-1]
    record = json.loads(line)
    age = now - datetime.fromisoformat(record.pop("checked_at"))
    if not timedelta() <= age <= timedelta(hours=30):
        return False
    if not re.fullmatch("[0-9a-f]{40}", record["commit"]):
        return False
    folder = root / record["commit"]
    archive = folder / "source.zip"
    if (json.loads((folder / "manifest.json").read_text()) != record
            or archive.stat().st_size != record["bytes"]):
        return False
    with archive.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == record["sha256"]


def check(root, now):
    problems = []
    try:
        branch = fetch(MAIN)
        if not branch["protected"] or not branch["commit"]["sha"]:
            problems.append("main 보호")
    except (OSError, ValueError, LookupError, TypeError, subprocess.SubprocessError):
        problems.append("GitHub")
    try:
        status = fetch(SITE + "pipeline-status.json")
        perf = fetch(SITE + "insights.json")["performance"]
        reports = {k: {f: perf[k + "_" + f] for f in ("status", "collected_at")}
                   for k in ("ga4", "gsc")}
        problems.extend(issues(status, reports, now))
    except (OSError, ValueError, LookupError, TypeError, AttributeError, subprocess.SubprocessError):
        problems.append("운영 사이트")
    try:
        if not backup_ok(root, now):
            problems.append("백업")
    except (OSError, ValueError, LookupError, TypeError, AttributeError):
        problems.append("백업")
    return sorted(problems)


def notify(message):
    subprocess.run(["/usr/bin/osascript", "-e", "on run argv", "-e",
                    'display notification (item 1 of argv) with title "ArXiv Desk"',
                    "-e", "end run", message], timeout=10, check=True)


def record(root, now, problems):
    path = root / "watchdog.json"
    try:
        prior = json.loads(path.read_text())["notified"]
    except (OSError, ValueError, LookupError, TypeError):
        prior = []
    if problems != prior:
        try:
            notify("점검 필요: " + ", ".join(problems) if problems else "전체 정상 복구")
            prior = problems
        except (OSError, subprocess.SubprocessError):
            pass  # Retry on the next interval.
    with tempfile.NamedTemporaryFile(mode="w", dir=root, delete=False) as out:
        json.dump(dict(checked_at=now.isoformat(), issues=problems, notified=prior),
                  out, ensure_ascii=False)
    os.replace(out.name, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="No notifications or state changes")
    args = parser.parse_args()
    current = datetime.now(timezone.utc)
    found = check(ROOT, current)
    if args.check:
        print(json.dumps(found, ensure_ascii=False))
    else:
        record(ROOT, current, found)
    raise SystemExit(int(bool(found)))
