"""Step 16 (new-data plan, source 1): NBA defensive tracking and on/off.
See docs/analysis/06-new-data-plan.md and docs/steps/16-defense.md.

Run from the repo root, with the virtual environment active, AFTER steps 2-5
(and step 13, so the early score uses team-adjusted minutes), on the laptop
(stats.nba.com ignores cloud servers):
    python scripts/defense.py             # download what's missing, then report
    python scripts/defense.py --offline   # report from saved files only

The first run makes about 520 calls (10 hustle + 26 defended-FG% files, then
480 team on/off files), roughly 20-30 minutes. Each answer is saved in
data/raw/defense/, so if it stops, just run it again. Prints the report and
saves it to data/defense_report.txt.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH, STATS_LAST_SEASON_START  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.defense import (  # noqa: E402
    build_defense_report, build_defense_seasons, build_defense_table, defense_jobs,
    download_defense, read_defense,
)
from nba_draft.team_context import read_team_context  # noqa: E402

REPORT_PATH = DATA_DIR / "defense_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="NBA defense tracking and on/off for every pick.")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files")
    args = p.parse_args()
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 first (see README).")
    failed = 0
    if not args.offline:
        from nba_api.stats.static import teams
        team_ids = sorted(t["id"] for t in teams.get_teams())
        jobs = defense_jobs(STATS_LAST_SEASON_START, team_ids)
        print(f"Checking {len(jobs)} defense files (hustle, defended FG%, then team on/off) ...")
        counts = download_defense(jobs)
        print(f"  {counts}")
        failed = counts["failed"]
    def_seasons = build_defense_seasons(read_defense())
    if def_seasons.empty:
        sys.exit("No defense files saved yet. Run without --offline on the laptop.")
    standings, _ = read_team_context()
    if standings.empty:
        print("(No step 13 standings here: the early score uses raw minutes.)")
    conn = connect()
    df, parts = build_defense_table(conn, def_seasons, standings)
    report = build_defense_report(df, def_seasons, parts)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    if failed:
        print(f"{failed} file(s) failed to download; run again to retry them.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
