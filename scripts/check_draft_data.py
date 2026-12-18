"""Re-run the data-quality checks and first-look summary, without downloading.

Run from the repo root:
    python scripts/check_draft_data.py

Useful after you've loaded the data and just want to look at it again.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.checks import build_report  # noqa: E402
from nba_draft.config import DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402

if __name__ == "__main__":
    if not DB_PATH.exists():
        sys.exit("No database yet. Run: python scripts/load_draft_classes.py")
    conn = connect()
    report, all_passed = build_report(conn)
    print(report)
    conn.close()
    sys.exit(0 if all_passed else 1)
