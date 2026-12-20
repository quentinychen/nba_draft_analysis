"""Offline tests for the wing check. Made-up players."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.wing_check import (
    BASE_FEATURES, WINGS, add_team_adjusted_target, add_wing_scores, board_career_share,
    fit_group_model, judge, played_split, recent_check,
)


def _history(n=300, seed=1):
    """Made-up 2010-2020 picks in three size groups, with a planted wing signal on `x`."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({f: rng.normal(0, 1, n) for f in BASE_FEATURES})
    df["overall_pick"] = rng.integers(1, 61, n)
    df["draft_year"] = np.resize(np.arange(2010, 2021), n)
    df["inches"] = rng.choice([76.0, 79.0, 82.0], n)
    df["size_group"] = df["inches"].map({76.0: "guards (6-5 and under)", 79.0: WINGS,
                                         82.0: "bigs (6-9 and up)"})
    df["beat_slot"] = np.where(df["size_group"] == WINGS, 0.2 * df["ast_tov"], 0) + rng.normal(0, 0.05, n)
    return df


def test_judge_reads_the_top_and_bottom_of_the_flag():
    t = pd.DataFrame({"flag": np.arange(20.0), "target": np.arange(20.0) / 100,
                      "pct": np.arange(20.0), "overall_pick": 10})
    j = judge(t, "target", "pct")
    assert j["n"] == 20 and j["top10"] == pytest.approx(18.5) and j["bottom10"] == pytest.approx(0.5)
    assert j["vs_group"] == pytest.approx(17.0 - 9.5)     # top 5 average minus everyone's


def test_recent_check_passes_when_the_signal_carries_over_and_not_when_it_doesnt():
    hist = _history()
    rng = np.random.default_rng(2)
    new = _history(n=150, seed=3).drop(columns=["beat_slot"])
    new["early_pct_adj"] = (new["ast_tov"] * (new["size_group"] == WINGS) + rng.normal(0, 0.3, 150)).rank(pct=True)
    new["early_beat_adj"] = new["early_pct_adj"] - 0.5
    assert recent_check(new, hist).attrs["passed"]
    shuffled = new.assign(early_pct_adj=rng.permutation(new["early_pct_adj"].to_numpy()))
    shuffled["early_beat_adj"] = shuffled["early_pct_adj"] - 0.5
    assert not recent_check(shuffled, hist).attrs["passed"]


def test_team_adjusted_target_counts_never_played_as_bottom():
    hist = pd.DataFrame({"player_id": [1, 2, 3, 4], "overall_pick": [10, 11, 12, 13],
                         "early_score": [20.0, 40.0, 60.0, np.nan]})
    recent = pd.DataFrame({"player_id": [9, 8], "overall_pick": [11, 12]})
    watch = pd.DataFrame({"player_id": [9, 8], "early_score": [50.0, np.nan]})
    out = add_team_adjusted_target(recent, hist, watch).set_index("player_id")
    assert out.loc[9, "early_pct_adj"] == pytest.approx(2 / 3)   # above 20 and 40, below 60
    assert out.loc[8, "early_pct_adj"] == 0.0 and np.isnan(out.loc[8, "early_score_adj"])
    assert out.loc[9, "early_beat_adj"] == pytest.approx(out.loc[9, "early_pct_adj"]
                                                         - out.loc[9, "early_slot_adj"])


def test_played_split_counts_who_never_reached_500_minutes():
    t = pd.DataFrame({"flag": np.arange(12.0), "early_score_adj": [np.nan] * 3 + list(range(9)),
                      "early_pct_adj": np.arange(12.0), "overall_pick": 30})
    s = played_split(t)
    assert s["never_share_all"] == pytest.approx(0.25) and s["n_played"] == 9
    assert s["never_share_top_quarter"] == 0.0       # the 3 highest flags all played


def test_board_scores_only_wings_and_flags_the_top():
    hist = _history()
    model = fit_group_model(hist, WINGS, [f for f in BASE_FEATURES if f != "overall_pick"])
    rows = pd.DataFrame({f: 0.0 for f in BASE_FEATURES}, index=range(3))
    rows["inches"] = [79.0, 79.0, 84.0]
    rows.loc[0, "ast_tov"] = 5.0        # far above any past wing
    out = add_wing_scores(rows, hist, model)
    assert out.loc[0, "wing_flag"] == 1.0 and out.loc[0, "wing_score"] > 95
    assert out.loc[1, "wing_flag"] == 0.0
    assert np.isnan(out.loc[2, "wing_score"]) and np.isnan(out.loc[2, "wing_flag"])


def test_board_career_share_uses_seasons_up_to_the_board_season():
    college = pd.DataFrame({"torvik_id": [1, 1, 3, 2, 2, 4], "season": [2026, 2027, 2027, 2027, 2027, 2028],
                            "team": ["A", "A", "A", "B", "C", "A"], "g": [30, 5, 10, 12, 3, 40]})
    cs = board_career_share(college, 2027)
    assert cs.loc[1] == pytest.approx((30 + 5) / (30 + 10))     # team A's most games: 30, then 10
    assert cs.loc[2] == pytest.approx(1.0)                      # listed twice: his 12-game team kept
