"""Step 12: exact age at the draft, and whether it beats college class.

Run from the repo root, with the virtual environment active, AFTER steps 2-5
and 8, on the laptop (stats.nba.com ignores cloud servers):
    python scripts/age_at_draft.py             # download what's missing, then report
    python scripts/age_at_draft.py --offline   # report from saved birthdates only

The first run makes ~535 calls (one per 2010-2020 college pick), about
15-20 minutes. Each answer is saved as it arrives in data/raw/birthdates.csv,
so if it stops you can just run it again. Prints the report and saves it to
data/age_report.txt.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.age import (  # noqa: E402
    add_ages, build_age_report, college_pick_ids, download_birthdates, read_birthdates,
)
from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.prospects import load_history  # noqa: E402

REPORT_PATH = DATA_DIR / "age_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Age at the draft.")
    p.add_argument("--offline", action="store_true", help="don't download; use saved birthdates")
    args = p.parse_args()
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 and 8 first (see README).")
    conn = connect()
    failed = 0
    if not args.offline:
        ids = college_pick_ids(conn)
        print(f"Getting birthdates for {len(ids)} college picks (saved ones are skipped) ...")
        counts = download_birthdates(ids)
        print(f"  {counts}")
        failed = counts["failed"]
    birthdates = read_birthdates()
    if birthdates.empty:
        sys.exit("No birthdates saved yet. Run without --offline on the laptop.")
    report = build_age_report(add_ages(load_history(conn), birthdates))
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    if failed:
        print(f"{failed} player(s) failed to download; run again to retry them.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
