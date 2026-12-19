"""Backward-compatible entry point for the stateful publishing pipeline."""

import sys
import traceback

from pipeline import (
    audit_existing_cards,
    generate_deep_dossier,
    generate_paper_showdown,
    generate_weekly_briefing,
    notify_telegram_error,
    rebuild_only,
    run,
    translate_existing_titles,
)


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
            generate_paper_showdown(force="--force" in sys.argv)
        elif "--deep-dossier" in sys.argv:
            generate_deep_dossier(force="--force" in sys.argv)
        elif "--rebuild-only" in sys.argv:
            rebuild_only()
        else:
            generate_blog_posts()
    except Exception as e:
        error_msg = f"Crash in process_content.py:\n\n{traceback.format_exc()}"
        print(error_msg)
        notify_telegram_error(error_msg)
        sys.exit(1)
