"""Step 10: the printed report for scripts/prospect_board.py (plain text)."""

from __future__ import annotations

import pandas as pd

from nba_draft.college import COLLEGE_FEATURES
from nba_draft.config import BOARD_MIN_GAMES, BOARD_MIN_MINUTES_PCT


def _season_label(season: int) -> str:
    return f"{season - 1}-{str(season)[2:]}"


def build_prospect_report(*, live_results: dict, college: pd.DataFrame, history: pd.DataFrame,
                          weights: pd.DataFrame, oos: pd.DataFrame, recent: pd.DataFrame,
                          so_far: dict, benchmarks: pd.DataFrame, board: pd.DataFrame,
                          board_season: int) -> str:
    lines: list[str] = []
    add = lines.append

    add("STEP 10: PRE-DRAFT PROSPECT SCORE AND BEST-PLAYER-AVAILABLE BOARD")
    add("=" * 68)
    add("\n1. College seasons loaded")
    counts = college.groupby("season").size()
    add(f"   {len(college):,} player-seasons, {counts.index.min()}-{counts.index.max()}.")
    for season, outcome in sorted(live_results.items()):
        add(f"   {season} ({_season_label(season)}) from barttorvik.com: {outcome}; "
            f"{counts.get(season, 0):,} rows")

    add(f"\n2. What the model leans on (trained on {len(history)} college picks, 2010-2020)")
    add("   Weight = change in outcome percentile (0-1) per standard deviation; + helps, - hurts.")
    for r in weights.itertuples():
        add(f"   {r.feature:<12} {r.weight:+.3f}  {COLLEGE_FEATURES.get(r.feature, '')}")

    add("\n3. Honest test: train on one half of the drafts, score the other half")
    add("   corr = Spearman with NBA impact in years 3-6; top5 = average outcome percentile")
    add("   of each class's top 5 college players by that ordering (50 = average pick).")
    for r in oos.itertuples():
        add(f"   trained {r.trained_on}, tested {r.tested_on} (n={r.n}):")
        add(f"     our score alone     corr {r.model_corr:+.2f}   top5 {r.model_top5:.0f}")
        add(f"     real draft order    corr {r.pick_order_corr:+.2f}   top5 {r.pick_order_top5:.0f}")
        add(f"     blend of the two    corr {r.blend_corr:+.2f}   top5 {r.blend_top5:.0f}")
        add(f"     our score after removing the pick's effect: corr {r.model_beyond_pick:+.2f}")
    beat = (oos["model_corr"] > oos["pick_order_corr"]).sum()
    helps = (oos["blend_corr"] > oos["pick_order_corr"]).sum()
    add(f"   Score beat the real order in {beat} of 2 tests; the blend beat it in {helps} of 2.")

    add("\n4. Players drafted 2021 onward (never seen by the model)")
    if so_far.get("n", 0) >= 10:
        add(f"   {so_far['n']} college picks with NBA seasons: minutes per season so far vs")
        add(f"   our score {so_far['score_corr']:+.2f}, real pick {so_far['pick_corr']:+.2f}, "
            f"score after removing pick {so_far['score_beyond_pick']:+.2f}.")
    else:
        add("   Not enough matched players with NBA seasons yet.")
    if not recent.empty:
        for year, g in recent.groupby("draft_year"):
            if year < recent["draft_year"].max() - 2:
                continue
            add(f"   {year} draft, our top 8 among college picks (score, real pick):")
            for r in g.nlargest(8, "prospect_score").itertuples():
                add(f"     {r.player_name:<24} {r.prospect_score:5.0f}   #{r.overall_pick}")

    add("\n5. Bust benchmarks (in-sample, so only a sanity check)")
    for r in benchmarks.itertuples():
        add(f"   {r.player_name:<20} #{r.overall_pick} {r.draft_year}: score {r.prospect_score:.0f}, "
            f"NBA outcome percentile {r.later_impact_pctile * 100:.0f}")

    add(f"\n6. Board: {_season_label(board_season)} college regulars "
        f"({BOARD_MIN_MINUTES_PCT:.0f}%+ of team minutes, {BOARD_MIN_GAMES}+ games)")
    add("   Score 0-100 = where his predicted outcome ranks among the 2010-2020 picks.")
    add("   Comps = past picks with the most similar final college season (pick, outcome pctile).")
    for i, r in enumerate(board.itertuples(), 1):
        add(f"   {i:>2}. {r.player:<22} {str(r.team):<16} {str(r.exp):<3} {r.prospect_score:4.0f}  "
            f"bpm {r.bpm:+.1f}  rec {'' if pd.isna(r.rec) else f'{r.rec:.0f}'}")
        add(f"       like: {r.comps}")
    return "\n".join(lines) + "\n"
