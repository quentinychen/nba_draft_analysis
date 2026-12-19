"""Step 7: load draft combine measurements and see which ones go with a better career.

Run from the repo root, with the virtual environment active, AFTER steps 2 and 4:
    python scripts/load_combine.py              # download what's missing, then build
    python scripts/load_combine.py --refresh    # download every combine again
    python scripts/load_combine.py --offline    # just rebuild from saved downloads

What it does:
  1. Creates the combine_measurements table if it doesn't exist yet.
  2. Downloads every draft combine from 2009 to 2026 from stats.nba.com
     (one download per combine, 3 seconds apart, 18 in all) into
     data/raw/combine/. Years already saved are skipped.
  3. Saves every attendee's measurements and drills into combine_measurements.
  4. Runs the data checks, then the first analysis: which measurements go
     with a better career, among players taken at the same pick, and which
     of those are consistent across both halves of our drafts.
     Printed and saved to data/combine_report.txt.

It needs to run on a home computer: stats.nba.com ignores cloud servers.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.combine import (  # noqa: E402
    build_combine_table, download_combines, read_raw_combines, save_combine_table,
)
from nba_draft.combine_checks import build_combine_report  # noqa: E402
from nba_draft.config import (  # noqa: E402
    COMBINE_FIRST_YEAR, COMBINE_LAST_YEAR, DATA_DIR, DB_PATH, PAUSE_SECONDS,
)
from nba_draft.db import connect, init_db  # noqa: E402

REPORT_PATH = DATA_DIR / "combine_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Load draft combine measurements.")
    p.add_argument("--refresh", action="store_true", help="download every combine again")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files only")
    p.add_argument("--pause", type=float, default=PAUSE_SECONDS, help="seconds between downloads")
    args = p.parse_args()

    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-4 first (see README).")
    conn = connect()
    init_db(conn)   # adds combine_measurements; leaves everything else alone

    failed = []
    if not args.offline:
        years = list(range(COMBINE_FIRST_YEAR, COMBINE_LAST_YEAR + 1))
        print(f"Downloading draft combines {years[0]}-{years[-1]} from stats.nba.com ...\n")
        results = download_combines(years, refresh=args.refresh, pause_seconds=args.pause)
        failed = [y for y, o in results.items() if o.startswith("FAILED")]
        if failed:
            print(f"\n{len(failed)} download(s) failed: {failed}. Run the same command again "
                  "in a few minutes; years already saved are skipped.")

    table = build_combine_table(read_raw_combines())
    if table.empty:
        sys.exit("No combine files saved yet. Run without --offline first.")
    save_combine_table(conn, table)
    print(f"\nSaved {len(table)} combine rows.\n")

    report, all_passed = build_combine_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH})")
    conn.close()
    return 1 if failed or not all_passed else 0


if __name__ == "__main__":
    sys.exit(main())
