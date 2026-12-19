"""Analysis 1: which early NBA numbers predict steals and busts?

Run from the repo root, with the virtual environment active, AFTER steps 2-4:
    python scripts/find_signals.py

What it does:
  1. For every 2010-2020 pick, adds up his first 2 NBA seasons (the "early"
     numbers) and what he did in seasons 3-6 after the draft (the "later"
     outcome), plus his second contract from step 3.
  2. Prints how strongly each early number goes with the later outcome,
     both raw and among players taken at the same pick.
  3. Prints what happened to players with high and low early signal scores.
The report is also saved to data/signals_report.txt, and every pick's
early numbers and score to data/early_signals.csv (open it in Excel).

No downloads and no new tables: it only reads data/nba_draft.db.
See docs/analysis/01-early-signals.md for what the results mean.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.signals import build_signal_analysis, build_signals_report  # noqa: E402

REPORT_PATH = DATA_DIR / "signals_report.txt"
CSV_PATH = DATA_DIR / "early_signals.csv"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-4 first (see README).")
    conn = connect()
    df = build_signal_analysis(conn)
    conn.close()

    report = build_signals_report(df)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    df.sort_values(["draft_year", "overall_pick"]).to_csv(CSV_PATH, index=False)
    print(f"\n(Report saved to {REPORT_PATH}; every pick's numbers in {CSV_PATH})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
