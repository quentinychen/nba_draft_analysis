"""Step 9: steal-and-bust watch for players drafted 2021-2025.

Run from the repo root, with the virtual environment active, AFTER steps 2-5
(steps 7-8 add college and combine columns to the bust benchmarks if loaded):
    python scripts/watch_list.py

What it does:
  1. Reads the 2021-2025 draft classes from data/raw/draft_<year>.csv,
     downloading any that are missing from stats.nba.com (5 downloads the
     first time). They are NOT added to the database's draft_picks, which
     stays 2010-2020 (D52).
  2. Takes their early numbers (first two NBA seasons, through 2025-26)
     from the stats files step 4 already saved in data/raw/stats/.
  3. Scores each player against the 2010-2020 picks, finds his three
     closest historical comps and his nearest bust benchmark (Bennett,
     Wiseman, Okafor), and labels him (bust warning / steal watch / ...).
  4. Prints the report, saved to data/watch_report.txt, and every player to
     data/watch_list.csv (open it in Excel).

Downloads only happen the first time, from a home computer (stats.nba.com
ignores cloud servers).

Step 15: if step 13's team files are saved (data/raw/team_context/), rookie
minutes are adjusted for team quality before scoring (D63), and a
comparison with the unadjusted score is saved to data/team_adjust_report.txt.
Add --raw to score without the adjustment, as in step 9.
"""

import argparse

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH, STATS_LAST_SEASON_START  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.stats import all_seasons, build_player_seasons, read_raw_stats  # noqa: E402
from nba_draft.signals import load_signal_inputs  # noqa: E402
from nba_draft.team_adjust import ADJUSTED_PARTS, build_adjust_report, prepare_history  # noqa: E402
from nba_draft.team_context import read_team_context  # noqa: E402
from nba_draft.watch import (  # noqa: E402
    build_history, build_watch_list, load_watch_drafts, top_pick_profiles,
)
from nba_draft.watch_report import build_watch_report  # noqa: E402

WATCH_YEARS = list(range(2021, 2026))
REPORT_PATH = DATA_DIR / "watch_report.txt"
CSV_PATH = DATA_DIR / "watch_list.csv"
ADJUST_REPORT_PATH = DATA_DIR / "team_adjust_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Steal-and-bust watch for 2021-2025 picks.")
    p.add_argument("--raw", action="store_true", help="don't adjust minutes for team quality")
    args = p.parse_args()
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 first (see README).")
    conn = connect()
    history = build_history(conn)
    benchmarks = top_pick_profiles(conn, history)

    drafts = load_watch_drafts(WATCH_YEARS)
    raw = read_raw_stats(seasons=all_seasons())
    missing = [s for s in all_seasons() if s not in raw and int(s[:4]) >= WATCH_YEARS[0]]
    if missing:
        sys.exit(f"Stats files missing for {missing}. Run python scripts/load_stats.py first.")
    seasons = build_player_seasons(raw, set(drafts["player_id"]))

    standings, _ = read_team_context()
    if args.raw or standings.empty:
        if not args.raw:
            print("(No team files from step 13: scoring raw minutes. Run scripts/team_context.py "
                  "to adjust for team quality.)\n")
        watch = build_watch_list(history, drafts, seasons, STATS_LAST_SEASON_START)
    else:
        watch_raw = build_watch_list(history, drafts, seasons, STATS_LAST_SEASON_START)
        history, adj = prepare_history(history, load_signal_inputs(conn)[1], standings)
        benchmarks = top_pick_profiles(conn, history)
        watch = build_watch_list(history, drafts, seasons, STATS_LAST_SEASON_START, ADJUSTED_PARTS,
                                 standings, adj)
        adjust_report = build_adjust_report(history, adj, watch, watch_raw)
        print(adjust_report)
        ADJUST_REPORT_PATH.write_text(adjust_report, encoding="utf-8")
        print(f"(Saved to {ADJUST_REPORT_PATH}. The watch list below uses team-adjusted minutes.)\n")
    report = build_watch_report(watch, benchmarks, seasons, history, STATS_LAST_SEASON_START)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    watch.sort_values(["draft_year", "overall_pick"]).to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    print(f"\n(Report saved to {REPORT_PATH}; every player in {CSV_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
