"""Offline tests for the mispricing plan (steps A-E). Made-up players."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.mispricing import add_college_changes, honest_test, passes, slot_expectation


def test_slot_expectation_uses_nearby_picks_and_leaves_the_player_out():
    allp = pd.DataFrame({"player_id": [1, 2, 3, 4], "overall_pick": [10, 11, 12, 20],
                         "v": [0.9, 0.5, 0.3, 0.0]})
    e = slot_expectation(allp, allp, "v")
    assert e.iloc[0] == pytest.approx(0.4)          # picks 11 and 12, not himself, not 20
    assert np.isnan(e.iloc[3])                       # nobody else within 2 slots of 20


def test_college_change_is_final_minus_previous_season():
    df = pd.DataFrame({"torvik_id": [1, 2], "season": [2015, 2015], "bpm": [8.0, 5.0],
                       "ft_pct": 0.8, "three_pct": 0.35, "usg": 25.0, "min_pct": 70.0, "ts": 55.0})
    college = pd.concat([df, df.assign(season=2014, bpm=[3.0, np.nan]).iloc[:1]])
    out = add_college_changes(df, college).set_index("torvik_id")
    assert out.loc[1, "bpm_chg"] == 5.0 and out.loc[1, "has_prev_season"]
    assert np.isnan(out.loc[2, "bpm_chg"]) and not out.loc[2, "has_prev_season"]


def test_passes_needs_both_directions():
    ok = pd.DataFrame({"beyond_pick": [0.12, 0.15], "top10_vs_slot": [12.0, 4.0],
                       "bottom10_vs_slot": [-11.0, -12.0]})
    assert passes(ok) == "beyond-pick, bottom-10% flags"
    assert passes(ok.assign(beyond_pick=[0.12, 0.05])) == "bottom-10% flags"


def test_honest_test_finds_a_planted_signal():
    rng = np.random.default_rng(3)
    n = 400
    df = pd.DataFrame({"draft_year": np.resize(np.arange(2010, 2021), n),
                       "overall_pick": rng.integers(1, 61, n), "x": rng.normal(0, 1, n),
                       "noise": rng.normal(0, 1, n)})
    df["beat_slot"] = 0.15 * df["x"] + rng.normal(0, 0.1, n)
    df["later_impact"] = -df["overall_pick"] / 60 + df["beat_slot"]
    t = honest_test(df, ["x", "noise", "overall_pick"])
    assert "beyond-pick" in t.attrs["passed"] and (t["top10_vs_slot"] > 10).all()
    t0 = honest_test(df, ["noise"])
    assert t0.attrs["passed"] == ""
