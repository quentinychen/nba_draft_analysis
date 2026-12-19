"""Step 4: load production stats and sum up each pick's rookie deal.

Run from the repo root, with the virtual environment active, AFTER steps 2 and 3:
    python scripts/load_stats.py              # download what's missing, then build
    python scripts/load_stats.py --refresh    # download every season again
    python scripts/load_stats.py --offline    # just rebuild from saved downloads

What it does:
  1. Creates the step 4 tables if they don't exist yet (safe on an existing database).
  2. Downloads regular-season stats for every NBA player, 2010-11 to 2025-26,
     from stats.nba.com: 2 downloads per season (box score + advanced), 3
     seconds apart, into data/raw/stats/. Seasons already saved are skipped,
     so if it stops partway, just run it again.
  3. Builds player_seasons (our drafted players only) and rookie_production.
  4. Settles step 3's 'data_gap' verdicts using games played.
  5. Runs the stats data checks and prints a summary, also saved to
     data/stats_report.txt.

It needs to run on a home computer: stats.nba.com ignores cloud servers.
The first run makes 32 downloads and takes 2-4 minutes.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH, PAUSE_SECONDS  # noqa: E402
from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.stats import (  # noqa: E402
    all_seasons, build_stats_tables, download_stats, read_raw_stats,
)
from nba_draft.stats_checks import build_stats_report  # noqa: E402

REPORT_PATH = DATA_DIR / "stats_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Load production stats for drafted players.")
    p.add_argument("--refresh", action="store_true", help="download every season again")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files only")
    p.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="seconds between downloads")
    args = p.parse_args()

    if not DB_PATH.exists():
        sys.exit("No database yet. Run step 2 first: python scripts/load_draft_classes.py")
    conn = connect()
    init_db(conn)   # adds the step 4 tables; leaves everything else alone

    seasons = all_seasons()
    failed = []
    if not args.offline:
        print(f"Downloading stats for {seasons[0]} to {seasons[-1]} from stats.nba.com ...\n")
        results = download_stats(seasons, refresh=args.refresh, pause_seconds=args.pause)
        failed = [k for k, outcome in results.items() if outcome.startswith("FAILED")]
        saved = sum(1 for o in results.values() if o == "saved earlier")
        if saved:
            print(f"({saved} files were already saved and skipped)")
        if failed:
            print(f"\n{len(failed)} download(s) failed: {failed}.\nRun the same command again "
                  "in a few minutes; files already saved are skipped.")

    print("\nBuilding player_seasons and rookie_production ...\n")
    build_stats_tables(conn, read_raw_stats(seasons=seasons))

    report, all_passed = build_stats_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH})")
    conn.close()
    return 1 if failed or not all_passed else 0


if __name__ == "__main__":
    sys.exit(main())
