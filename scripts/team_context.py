"""Step 13: team context (team record, coaching changes, early trades).

Run from the repo root, with the virtual environment active, AFTER steps 2-5,
on the laptop (stats.nba.com ignores cloud servers):
    python scripts/team_context.py             # download what's missing, then report
    python scripts/team_context.py --offline   # report from saved files only

The first run makes ~527 calls (17 standings + 510 team-season coach
lookups), about 15-20 minutes. Each answer is saved as a small file in
data/raw/team_context/, so if it stops, run it again. Prints the report and
saves it to data/team_context_report.txt.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH, STATS_LAST_SEASON_START  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.team_context import (  # noqa: E402
    build_team_report, build_team_table, download_team_context, read_team_context,
)

REPORT_PATH = DATA_DIR / "team_context_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Team context for every pick.")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files")
    args = p.parse_args()
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 first (see README).")
    failed = 0
    if not args.offline:
        from nba_api.stats.static import teams
        team_ids = sorted(t["id"] for t in teams.get_teams())
        print(f"Downloading standings and head coaches for {len(team_ids)} teams ...")
        counts = download_team_context(STATS_LAST_SEASON_START, team_ids)
        print(f"  {counts}")
        failed = counts["failed"]
    standings, coaches = read_team_context()
    if standings.empty:
        sys.exit("No standings saved yet. Run without --offline on the laptop.")
    conn = connect()
    report = build_team_report(build_team_table(conn, standings, coaches))
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    if failed:
        print(f"{failed} file(s) failed to download; run again to retry them.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
