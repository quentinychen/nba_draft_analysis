"""Offline tests for step 11 (college shot profile). Made-up players."""

import numpy as np
import pandas as pd

from nba_draft.college import add_college_features
from nba_draft.shot_profile import (
    add_size_hints, by_size, consistency_table, consistent_hints, size_group,
)


def test_shot_shares_add_up_to_one():
    df = pd.DataFrame({"exp": ["Fr"], "conf": ["ACC"], "ast": [10.0], "tov": [10.0],
                       "three_a": [100.0], "two_a": [300.0], "rim_a": [150.0]})
    f = add_college_features(df).iloc[0]
    assert f["three_rate"] == 0.25 and f["rim_rate"] == 0.375 and f["mid_rate"] == 0.375


def test_size_groups_use_listed_height():
    g = size_group(pd.Series([75.0, 77.0, 78.0, 80.0, 81.0, np.nan]))
    assert list(g[:5]) == ["guards (6-5 and under)", "guards (6-5 and under)",
                           "wings (6-6 to 6-8)", "wings (6-6 to 6-8)", "bigs (6-9 and up)"]
    assert pd.isna(g.iloc[5])


def fake(n=3000, seed=1):
    """Wings' FT% drives the outcome beyond the pick; nothing else does."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "draft_year": np.resize(np.arange(2010, 2021), n),
        "overall_pick": rng.integers(1, 61, n),
        "inches": np.resize([76.0, 79.0, 82.0], n),
    })
    for f in ["three_rate", "rim_rate", "mid_rate", "ftr", "rim_pct", "three_pct", "ft_pct"]:
        df[f] = rng.normal(0, 1, n)
    wing = df["inches"] == 79.0
    df["later_impact"] = -df["overall_pick"] + 40 * df["ft_pct"].where(wing, 0) + rng.normal(0, 5, n)
    df["later_min"] = df["later_impact"]
    df["next_cap_share"] = df["later_impact"]
    return df


def test_consistency_rule_finds_the_planted_signal_only_where_planted():
    tables = by_size(fake())
    assert consistent_hints(tables) == [("ft_pct", "wings (6-6 to 6-8)")]
    assert not consistency_table(fake())["consistent"]["three_rate"]


def test_size_hint_is_zero_outside_its_group():
    d = add_size_hints(fake(), [("ft_pct", "wings (6-6 to 6-8)")])
    col = d["ft_pct@wings"]
    assert (col[d["inches"] != 79.0] == 0).all() and (col[d["inches"] == 79.0] != 0).any()
