"""Mispricing plan, steps A-E: can pre-draft numbers tell which picks will beat
their draft slot? See docs/analysis/03-mispricing-plan.md and
docs/analysis/04-mispricing-results.md.

Run from the repo root, with the virtual environment active, after steps 2-5,
8 and 14 (and step 10 for the 2024-2026 college seasons):
    python scripts/mispricing.py

On the laptop it also uses the 2021-2024 picks as extra training data for
step C (needs the draft files and stats step 9 saved); elsewhere C runs on
2010-2020 only. Prints the report and saves it to data/mispricing_report.txt.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.config import DATA_DIR, DB_PATH, RAW_DIR, STATS_LAST_SEASON_START  # noqa: E402
from nba_draft.db import connect  # noqa: E402
from nba_draft.mispricing import (  # noqa: E402
    BASE_FEATURES, build_mispricing_report, build_mispricing_table, build_recent_training,
    flagged_players, run_experiments,
)
from nba_draft.prospects import fit_ridge, weights_table  # noqa: E402

REPORT_PATH = DATA_DIR / "mispricing_report.txt"
RECENT_YEARS = list(range(2021, 2026))
WINGS = "wings (6-6 to 6-8)"


def load_recent(conn, all_picks):
    """2021-2024 picks with two NBA seasons, if this computer has their files."""
    if not all((RAW_DIR / f"draft_{y}.csv").exists() for y in RECENT_YEARS):
        print("(No 2021-2025 draft files here: step C uses 2010-2020 only.)\n")
        return None
    from nba_draft.stats import all_seasons, build_player_seasons, read_raw_stats
    from nba_draft.watch import load_watch_drafts

    drafts = load_watch_drafts(RECENT_YEARS)
    stats = read_raw_stats(seasons=all_seasons())
    if not stats:
        print("(No saved NBA stats here: step C uses 2010-2020 only.)\n")
        return None
    seasons = build_player_seasons(stats, set(drafts["player_id"]))
    return build_recent_training(conn, all_picks, drafts, seasons, STATS_LAST_SEASON_START)


def main() -> int:
    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-5 and 8 first (see README).")
    conn = connect()
    df, all_picks = build_mispricing_table(conn)
    recent = load_recent(conn, all_picks)
    experiments = run_experiments(df, recent)
    wings = df[df["size_group"] == WINGS]
    report = build_mispricing_report(
        df, experiments, weights_table(fit_ridge(wings, BASE_FEATURES, target="beat_slot")),
        flagged_players(df, WINGS))
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"(Report saved to {REPORT_PATH})")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
