"""Shared public site settings and UTC clock; no external clients."""
from __future__ import annotations

import os
from datetime import datetime, timezone


SITE_URL = "https://arxiv-ai-blog.vercel.app"
ADSENSE_CLIENT = "ca-pub-8295877269663675"
GA_MEASUREMENT_ID = os.environ.get("GA_MEASUREMENT_ID", "G-V4G2FBSDMG").strip()


SCHEDULE_HOURS = max(1, int(os.environ.get("SCHEDULE_HOURS", "6")))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
