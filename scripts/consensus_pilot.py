"""New-data plan, source 2: consensus big boards, 2020 pilot.
See docs/analysis/08-consensus-pilot.md.

Run from the repo root, with the virtual environment active, after steps 2-5
(one small download from gist.github.com the first time; works anywhere):
    python scripts/consensus_pilot.py

Saves the rankings to data/raw/consensus/consensus_2020.csv, prints the
report and saves it to data/consensus_report.txt.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.consensus import (  # noqa: E402
    build_consensus_report, build_consensus_table, download_2020,
)
from nba_draft.db import connect  # noqa: E402

REPORT_PATH = DATA_DIR / "consensus_report.txt"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 first (see README).")
    board = pd.read_csv(download_2020(), encoding="utf-8")
    conn = connect()
    report = build_consensus_report(build_consensus_table(conn, board), board)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
