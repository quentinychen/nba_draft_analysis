"""New-data plan, step 0: where did the 2010-2020 picks come from, and how
many picks could each new data source cover? See
docs/analysis/06-new-data-plan.md and docs/analysis/07-where-picks-came-from.md.

Run from the repo root, with the virtual environment active, after steps 2-5
(no downloads; works offline in seconds):
    python scripts/where_picks_came_from.py

Prints the report and saves it to data/routes_report.txt.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.routes import build_route_report, build_route_table  # noqa: E402

REPORT_PATH = DATA_DIR / "routes_report.txt"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 first (see README).")
    conn = connect()
    report = build_route_report(build_route_table(conn))
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
