"""Step 3: load salaries and work out each pick's rookie deal and market verdict.

Run from the repo root, with the virtual environment active, AFTER step 2:
    python scripts/load_salaries.py             # uses saved downloads if present
    python scripts/load_salaries.py --refresh   # download the salary files again

What it does:
  1. Creates the step 3 tables if they don't exist yet (safe on an existing database).
  2. Downloads 3 CSV files from the salary dataset on GitHub into
     data/raw/salaries/ (once; later runs reuse them).
  3. Links each salary row to one of our drafted players.
  4. Works out each player's rookie deal and the verdict on his next contract.
  5. Runs the salary data checks and prints a summary, also saved to
     data/salary_report.txt.

This one works from anywhere with internet (it doesn't use stats.nba.com).
It takes a few seconds.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.salaries import (  # noqa: E402
    build_salary_tables, download_salary_sources, read_salary_sources,
)
from nba_draft.salary_checks import build_salary_report  # noqa: E402

REPORT_PATH = DATA_DIR / "salary_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Load salaries and market verdicts.")
    p.add_argument("--refresh", action="store_true", help="download the salary files again")
    args = p.parse_args()

    if not DB_PATH.exists():
        sys.exit("No database yet. Run step 2 first: python scripts/load_draft_classes.py")
    conn = connect()
    init_db(conn)   # adds the new step 3 tables; leaves the draft tables alone

    print("Getting the salary files ...")
    frames = read_salary_sources(download_salary_sources(refresh=args.refresh))
    print("Matching salaries to drafted players and working out verdicts ...\n")
    build_salary_tables(conn, frames)

    report, all_passed = build_salary_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH})")
    conn.close()
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
