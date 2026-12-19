"""Step 5: work out per-pick baselines and grade every pick.

Run from the repo root, with the virtual environment active, AFTER steps 2-4:
    python scripts/grade_rookies.py

What it does:
  1. Creates the step 5 tables if they don't exist yet (safe on an existing database).
  2. Grades every pick against the players drafted around him on
     production, market verdict and production per dollar, and saves
     rookie_grades and pick_baselines (replacing any earlier run).
  3. Runs the grade checks and prints a summary, also saved to
     data/grades_report.txt.

No downloads: it only reads tables already in data/nba_draft.db, so it
runs in a few seconds and can be re-run any time.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.grade_checks import build_grades_report  # noqa: E402
from nba_draft.grades import build_grade_tables  # noqa: E402

REPORT_PATH = DATA_DIR / "grades_report.txt"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-4 first (see README).")
    conn = connect()
    init_db(conn)   # adds the step 5 tables; leaves everything else alone

    print("Grading every pick against the picks around it ...\n")
    build_grade_tables(conn)

    report, all_passed = build_grades_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH})")
    conn.close()
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
