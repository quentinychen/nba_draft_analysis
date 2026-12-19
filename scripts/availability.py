"""Step 14: injuries and games missed in college.

Run from the repo root, with the virtual environment active, AFTER step 8
(no downloads; works anywhere in seconds):
    python scripts/availability.py

Prints the report and saves it to data/availability_report.txt.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.availability import build_availability_report, build_availability_table  # noqa: E402
from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.prospects import load_history  # noqa: E402

REPORT_PATH = DATA_DIR / "availability_report.txt"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 and 8 first (see README).")
    conn = connect()
    report = build_availability_report(build_availability_table(conn, load_history(conn)))
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
