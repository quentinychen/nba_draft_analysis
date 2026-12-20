"""Plain-text report for the wing check (scripts/wing_check.py)."""

from __future__ import annotations

import pandas as pd

from nba_draft.wing_check import BOARD_DRAFTABLE, BOARD_FLAG_PCTILE, PASS_CORR, WINGS


def build_wing_report(checks: pd.DataFrame, bench: pd.DataFrame, wings: pd.DataFrame,
                      luck: tuple[float, float, float], classes: pd.DataFrame, split: dict,
                      weights: pd.DataFrame, board: pd.DataFrame, season: int) -> str:
    lines: list[str] = []
    add = lines.append
    add("WING CHECK: DOES THE WING MODEL HOLD UP ON THE 2021-2024 WINGS?")
    add("=" * 68)
    add("Target: early beat-the-slot (team-adjusted early score percentile minus what picks")
    add("within 2 slots usually reached; 0 if he never reached 500 minutes). Points are")
    add(f"percentile points. Passes (D66) if beyond the pick is +{PASS_CORR:.2f} or more on the "
        "new wings.\n")

    add("BENCHMARK: the same model on the 2010-2020 wings, same early target (each half")
    add("scored by the other half's model). This is what 'it works' looks like here.")
    add(f"   {'tested':<10} {'n':>4} {'beyond':>7} {'top10':>7} {'topQ':>7} {'topQ-avg':>9}")
    for r in bench.itertuples():
        add(f"   {r.tested_on:<10} {r.n:>4} {r.beyond_pick:+7.2f} {r.top10:+7.1f} {r.top_quarter:+7.1f} "
            f"{r.vs_group:+9.1f}")

    add("\nTHE CHECK: models fit on all 2010-2020 players of a size group, scoring the")
    add("2021-2024 college picks of that group (guards and bigs failed step E; shown for")
    add("comparison).")
    add(f"   {'model':<13} {'group':<24} {'n':>4} {'beyond':>7} {'top10':>7} {'bot10':>7} "
        f"{'topQ-avg':>9}")
    for r in checks.itertuples():
        add(f"   {r.model:<13} {r.group:<24} {r.n:>4} {r.beyond_pick:+7.2f} {r.top10:+7.1f} "
            f"{r.bottom10:+7.1f} {r.vs_group:+9.1f}")
    verdict = "PASSES" if checks.attrs.get("passed") else "does not pass"
    add(f"   -> wing model on new wings: {verdict}")

    lo, mid, hi = luck
    add(f"\nHow much luck could move it (no-pick wing model, {len(wings)} wings resampled):")
    add(f"   beyond the pick, 90% range {lo:+.2f} to {hi:+.2f} (middle {mid:+.2f})")
    add("   One class at a time: " + ", ".join(
        f"{r.draft_year} {r.beyond_pick:+.2f} (n={r.n})" for r in classes.itertuples()))

    add("\nA clue, found after the test (not a pass):")
    add(f"   {split['never_share_all'] * 100:.0f}% of these wings never reached 500 NBA minutes in two "
        f"seasons; {split['never_share_top_quarter'] * 100:.0f}% of the model's top quarter didn't.")
    add(f"   Among the {split['n_played']} who did play: beyond the pick "
        f"{split['beyond_pick_played']:+.2f}.")

    add("\nNew wings the no-pick model liked most (pick, early score, early beat-the-slot):")
    cols = wings.sort_values("flag", ascending=False)
    for r in cols.head(12).itertuples():
        es = "never 500 min" if pd.isna(r.early_score_adj) else f"early {r.early_score_adj:4.0f}"
        add(f"   {r.player_name:<24} {r.draft_year} #{r.overall_pick:<3} {es:<14} "
            f"{r.early_beat_adj * 100:+5.0f}")
    add("...and liked least:")
    for r in cols.tail(6).itertuples():
        es = "never 500 min" if pd.isna(r.early_score_adj) else f"early {r.early_score_adj:4.0f}"
        add(f"   {r.player_name:<24} {r.draft_year} #{r.overall_pick:<3} {es:<14} "
            f"{r.early_beat_adj * 100:+5.0f}")

    add("\nWhat the no-pick wing model leans on (all 2010-2020 wings, per standard deviation):")
    for r in weights.head(8).itertuples():
        add(f"   {r.feature:<14} {r.weight:+.3f}")

    add(f"\n{season - 1}-{str(season)[2:]} BOARD: wings in the top {BOARD_DRAFTABLE} of step 10's "
        "prospect score, by wing score")
    add(f"(wing score = percentile among 2010-2020 drafted wings; FLAG = {BOARD_FLAG_PCTILE:.0f}+). "
        "The season is")
    add("only a month old, and the check above didn't confirm the model: read flags as 'look closer'.")
    add(f"   {'rank':>4} {'player':<22} {'team':<16} {'exp':<3} {'ht':>3} {'prosp':>6} {'wing':>5}  "
        f"{'3PA%':>5} {'a/to':>5} {'FT%':>5} {'dbpm':>5}")
    for r in board.itertuples():
        flag = " FLAG" if r.wing_flag == 1 else ""
        add(f"   {r.board_rank:>4} {r.player:<22} {str(r.team)[:16]:<16} {str(r.exp):<3} "
            f"{r.inches:>3.0f} {r.prospect_score:>6.0f} {r.wing_score:>5.0f}  "
            f"{r.three_rate * 100:>5.0f} {r.ast_tov:>5.2f} {r.ft_pct * 100:>5.0f} {r.dbpm:>5.1f}{flag}")
    if board.empty:
        add(f"   (no {WINGS} in the top {BOARD_DRAFTABLE})")
    return "\n".join(lines) + "\n"
