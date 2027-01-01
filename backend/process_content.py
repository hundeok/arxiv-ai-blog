"""Backward-compatible entry point for the stateful publishing pipeline."""

import sys
from cost_guard import BudgetStop

from pipeline import (
    audit_existing_cards,
    backfill_figures,
    generate_deep_dossier,
    generate_paper_showdown,
    generate_weekly_briefing,
    notify_telegram_error,
    public_error_code,
    rebuild_only,
    run,
    translate_existing_titles,
)


def _arg_int(flag: str, default: int) -> int:
    if flag in sys.argv:
        idx = sys.argv.index(flag)
        if idx + 1 < len(sys.argv):
            try:
                return int(sys.argv[idx + 1])
            except ValueError:
                pass
    return default


def generate_blog_posts():
    return run()


if __name__ == "__main__":
    try:
        if "--translate-titles" in sys.argv:
            translate_existing_titles()
        elif "--audit-cards" in sys.argv:
            audit_existing_cards()
        elif "--weekly-briefing" in sys.argv:
            generate_weekly_briefing(force="--force" in sys.argv)
        elif "--paper-showdown" in sys.argv:
            generate_paper_showdown(force="--force" in sys.argv, count=_arg_int("--count", 1))
        elif "--deep-dossier" in sys.argv:
            generate_deep_dossier(force="--force" in sys.argv, count=_arg_int("--count", 1))
        elif "--fetch-figures" in sys.argv:
            backfill_figures(limit=_arg_int("--limit", 200), retry_empty="--retry-empty" in sys.argv)
        elif "--rebuild-only" in sys.argv:
            rebuild_only()
        else:
            generate_blog_posts()
    except BudgetStop:
        print("::warning::Generation paused by cost guard")
        sys.exit(2)
    except Exception as e:
        error_msg = f"Crash in process_content.py: {public_error_code(e)}"
        print(error_msg)
        notify_telegram_error(error_msg)
        sys.exit(1)
