"""Step 10: recent college seasons, a pre-draft prospect score, and a board.

Run from the repo root, with the virtual environment active, AFTER steps 2-5
and 8:
    python scripts/prospect_board.py             # download what's missing, then build
    python scripts/prospect_board.py --offline   # use saved files only

What it does:
  1. Downloads Torvik's 2024-2027 player seasons from barttorvik.com into
     data/raw/college_live/ (4 small CSVs). The current season (2027 =
     2026-27) is downloaded again every run, because it changes nightly.
  2. Rebuilds college_player_seasons with those seasons added (step 8's
     matches don't change).
  3. Fits the prospect model on the 2010-2020 college picks and tests it
     honestly (train on one half of the drafts, score the other).
  4. Scores the college picks of the 2021-2026 drafts (drafts read from
     data/raw/draft_<year>.csv; 2026 is downloaded from stats.nba.com the
     first time, so run this on the laptop) and checks the score against
     their NBA minutes so far.
  5. Builds the board for the current college season.
  6. Prints the report (saved to data/prospect_report.txt) and writes every
     regular's score to data/prospect_board.csv (open it in Excel), with the
     wing check's wing_score / wing_flag for the 6-6 to 6-8 players
     (scripts/wing_check.py has the full wing write-up).
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.college import build_and_save, load_aliases, read_raw_college  # noqa: E402
from nba_draft.config import (  # noqa: E402
    BOARD_SIZE, DATA_DIR, DB_PATH, STATS_LAST_SEASON_START, TORVIK_LIVE_LAST_SEASON,
)
from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.prospects import (  # noqa: E402
    benchmark_scores, build_board, fit_ridge, load_history, nba_so_far, out_of_sample,
    score_recent_draftees, weights_table,
)
from nba_draft.prospects_report import build_prospect_report  # noqa: E402
from nba_draft.stats import all_seasons, build_player_seasons, read_raw_stats  # noqa: E402
from nba_draft.torvik_live import download_live, read_live  # noqa: E402
from nba_draft.mispricing import build_mispricing_table  # noqa: E402
from nba_draft.shot_profile import size_group  # noqa: E402
from nba_draft.watch import BUST_BENCHMARKS, load_watch_drafts  # noqa: E402
from nba_draft.wing_check import (  # noqa: E402
    NO_PICK_FEATURES, WINGS, add_wing_scores, board_career_share, fit_group_model,
)

RECENT_DRAFTS = list(range(2021, 2027))
REPORT_PATH = DATA_DIR / "prospect_report.txt"
CSV_PATH = DATA_DIR / "prospect_board.csv"


def main() -> int:
    p = argparse.ArgumentParser(description="Build the pre-draft prospect board.")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files only")
    args = p.parse_args()
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 and 8 first (see README).")
    conn = connect()
    init_db(conn)

    # 1. Recent college seasons
    live_results = {}
    if not args.offline:
        print("Downloading recent college seasons from barttorvik.com ...")
        live_results = download_live(refresh_from=TORVIK_LIVE_LAST_SEASON)
    live = read_live()
    if live.empty:
        sys.exit("No barttorvik.com seasons saved. Run without --offline (on the laptop if the "
                 "cloud is blocked).")

    # 2. Rebuild the college table with them
    raw = read_raw_college()
    if not raw["advanced"]:
        sys.exit("Step 8's college files are missing. Run python scripts/load_college.py first.")
    build_and_save(conn, raw, live)
    college = pd.read_sql("SELECT * FROM college_player_seasons", conn)

    # 3. Model and honest test
    history = load_history(conn)
    model = fit_ridge(history)
    oos = out_of_sample(history)

    # 4. Recent draftees
    drafts = load_watch_drafts(RECENT_DRAFTS)
    recent = score_recent_draftees(model, history, college, drafts, load_aliases())
    stats = read_raw_stats(seasons=all_seasons())
    seasons = build_player_seasons(stats, set(drafts["player_id"]))
    _, so_far = nba_so_far(recent, seasons, STATS_LAST_SEASON_START)

    # 5. Board
    board_season = int(college["season"].max())
    board = build_board(model, history, college, board_season)
    everyone = build_board(model, history, college, board_season, size=10_000) if not board.empty else board

    report = build_prospect_report(
        live_results=live_results, college=college, history=history,
        weights=weights_table(model), oos=oos, recent=recent, so_far=so_far,
        benchmarks=benchmark_scores(model, history, BUST_BENCHMARKS),
        board=board.head(BOARD_SIZE), board_season=board_season)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    cols = ["player", "team", "conf", "exp", "inches", "g", "min_pct", "bpm", "ts", "ast_tov",
            "rec", "prospect_score", "comps"]
    if not everyone.empty:
        # Wing check (docs/analysis/05-wing-check.md, D67): the mispricing wing
        # model's score for every 6-6 to 6-8 regular; blank for everyone else.
        wing_history, _ = build_mispricing_table(conn)
        wing_history["size_group"] = size_group(wing_history["inches"])
        everyone["career_share"] = everyone["torvik_id"].map(board_career_share(college, board_season))
        everyone = add_wing_scores(everyone, wing_history,
                                   fit_group_model(wing_history, WINGS, NO_PICK_FEATURES))
        cols += ["wing_score", "wing_flag"]
    everyone[cols].to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    print(f"(Report saved to {REPORT_PATH}; all {len(everyone)} regulars in {CSV_PATH})")
    conn.close()
    failed = [s for s, o in live_results.items() if o.startswith("FAILED")]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
