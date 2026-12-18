"""Step 2: download every draft class 2010-2020 into the database, then check it.

Run from the repo root, with the virtual environment active:
    python scripts/load_draft_classes.py                 # 2010-2020
    python scripts/load_draft_classes.py --start 2015 --end 2016
    python scripts/load_draft_classes.py --refresh       # re-download years already loaded

What it does:
  1. Creates the tables if this is a fresh database.
  2. Downloads each year from stats.nba.com, waiting a few seconds between
     years and retrying any that fail. Years already in the database are
     skipped, so if it stops partway, just run it again.
  3. Keeps a CSV copy of each download in data/raw/.
  4. Runs the data-quality checks and prints a first-look summary, also
     saved to data/draft_report.txt.

It needs to run on a home computer: stats.nba.com ignores cloud servers.
Expect it to take about a minute (11 downloads, 3 seconds apart).
"""

import argparse
import sys
from pathlib import Path

# Let Python find our package in src/ without installing it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.checks import build_report  # noqa: E402
from nba_draft.config import (  # noqa: E402
    DATA_DIR, FIRST_DRAFT_YEAR, LAST_DRAFT_YEAR, PAUSE_SECONDS,
)
from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.fetch_draft import fetch_and_save_years  # noqa: E402

REPORT_PATH = DATA_DIR / "draft_report.txt"


def parse_args() -> argparse.Namespace:
    # argparse turns "--start 2015" on the command line into args.start == 2015
    p = argparse.ArgumentParser(description="Load NBA draft classes into SQLite.")
    p.add_argument("--start", type=int, default=FIRST_DRAFT_YEAR, help="first draft year")
    p.add_argument("--end", type=int, default=LAST_DRAFT_YEAR, help="last draft year")
    p.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="seconds between downloads")
    p.add_argument("--refresh", action="store_true", help="re-download years already loaded")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    years = range(args.start, args.end + 1)

    conn = connect()
    init_db(conn)

    print(f"Loading draft classes {args.start}-{args.end} from stats.nba.com ...\n")
    results = fetch_and_save_years(conn, years, pause_seconds=args.pause,
                                   skip_loaded=not args.refresh)

    failed = [y for y, outcome in results.items() if outcome.startswith("FAILED")]
    if failed:
        print(f"\n{len(failed)} year(s) failed: {failed}. Run the same command again "
              "in a few minutes; years already saved will be skipped.")

    print("\n" + "=" * 70)
    report, all_passed = build_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH.relative_to(DATA_DIR.parent)})")
    conn.close()

    # Exit code: 0 means everything worked. Anything else tells a script
    # (or a person) that something needs a look.
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
