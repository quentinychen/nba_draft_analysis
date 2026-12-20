"""Wing check: test the mispricing wing model (step E) on the 2021-2024 wings,
then flag the 2026-27 college wings it likes. See
docs/analysis/05-wing-check.md.

Run from the repo root, with the virtual environment active, after the
mispricing step (scripts/mispricing.py), the steal watch with team files
(steps 9, 13, 15) and the prospect board (step 10):
    python scripts/wing_check.py

Needs only saved files (no downloads): the database, data/raw/draft_2021..2025.csv,
data/raw/stats/ and data/raw/team_context/standings_*.csv. Takes a few seconds.
Prints the report, saves it to data/wing_check_report.txt, and writes the
board's wings with their wing score to data/wing_board.csv (open in Excel).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from nba_draft.config import DATA_DIR, DB_PATH, RAW_DIR, STATS_LAST_SEASON_START  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.mispricing import build_mispricing_table, build_recent_training  # noqa: E402
from nba_draft.prospects import build_board, fit_ridge, load_history  # noqa: E402
from nba_draft.shot_profile import size_group  # noqa: E402
from nba_draft.signals import load_signal_inputs  # noqa: E402
from nba_draft.stats import all_seasons, build_player_seasons, read_raw_stats  # noqa: E402
from nba_draft.team_adjust import ADJUSTED_PARTS, prepare_history  # noqa: E402
from nba_draft.team_context import read_team_context  # noqa: E402
from nba_draft.watch import build_history, build_watch_list, load_watch_drafts  # noqa: E402
from nba_draft.wing_check import (  # noqa: E402
    WINGS, add_team_adjusted_target, benchmark, bootstrap_range, by_class, played_split,
    recent_check, score_recent, wing_board, wing_weights, NO_PICK_FEATURES,
)
from nba_draft.wing_check_report import build_wing_report  # noqa: E402

RECENT_YEARS = list(range(2021, 2026))      # 2025 is loaded but has one season: left out below
CHECK_LAST_DRAFT = STATS_LAST_SEASON_START - 1   # 2024: the last class with two NBA seasons
REPORT_PATH = DATA_DIR / "wing_check_report.txt"
CSV_PATH = DATA_DIR / "wing_board.csv"


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5, 8 and 10 first (see README).")
    if not all((RAW_DIR / f"draft_{y}.csv").exists() for y in RECENT_YEARS):
        sys.exit("The 2021-2025 draft files are missing. Run python scripts/watch_list.py first.")
    standings, _ = read_team_context()
    if standings.empty:
        sys.exit("Step 13's team files are missing. Run python scripts/team_context.py first.")
    conn = connect()

    # 1. History (2010-2020 college picks, with step E's inputs and targets)
    history, all_picks = build_mispricing_table(conn)
    history["size_group"] = size_group(history["inches"])

    # 2. The 2021-2024 college picks, same inputs, with the team-adjusted early target
    drafts = load_watch_drafts(RECENT_YEARS)
    stats = read_raw_stats(seasons=all_seasons())
    seasons = build_player_seasons(stats, set(drafts["player_id"]))
    recent = build_recent_training(conn, all_picks, drafts, seasons, STATS_LAST_SEASON_START)
    recent = recent[recent["draft_year"] <= CHECK_LAST_DRAFT].copy()
    hist_adj, adj = prepare_history(build_history(conn), load_signal_inputs(conn)[1], standings)
    watch_adj = build_watch_list(hist_adj, drafts, seasons, STATS_LAST_SEASON_START,
                                 ADJUSTED_PARTS, standings, adj)
    recent = add_team_adjusted_target(recent, hist_adj, watch_adj)
    recent["size_group"] = size_group(recent["inches"])

    # 3. The check
    checks = recent_check(recent, history)
    bench = benchmark(history)
    wings_scored = score_recent(recent, history, WINGS, NO_PICK_FEATURES)
    luck = bootstrap_range(wings_scored)
    classes = by_class(wings_scored)
    split = played_split(wings_scored)

    # 4. The board: step 10's board for the current season, then the wings on it
    college = pd.read_sql("SELECT * FROM college_player_seasons", conn)
    season = int(college["season"].max())
    step10 = load_history(conn)
    everyone = build_board(fit_ridge(step10), step10, college, season, size=10_000)
    board = wing_board(everyone, college, history, season)

    report = build_wing_report(checks, bench, wings_scored, luck, classes, split,
                               wing_weights(history), board, season)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    cols = ["board_rank", "player", "team", "conf", "exp", "inches", "g", "min_pct", "prospect_score",
            "wing_score", "wing_flag", "three_rate", "ast_tov", "ft_pct", "dbpm", "rec"]
    board[cols].to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    print(f"(Report saved to {REPORT_PATH}; the board's {len(board)} wings in {CSV_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
