"""Offline tests for analysis 1 (early signals). Made-up players, one test per rule."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.signals import (
    add_early_score, add_outcome_labels, build_signal_table, early_profile, later_outcome,
    pick_adjusted_correlation,
)


def season(pid, label, minutes, gp=50, pie=0.10, age=20.0, pts=None, poss=None, pm=0):
    """One player_seasons row with simple, round numbers."""
    pts = pts if pts is not None else minutes / 2
    return {"player_id": pid, "season": label, "age": age, "gp": gp, "min": minutes,
            "pts": pts, "reb": 0, "ast": 0, "stl": 0, "blk": 0, "tov": 0, "pf": 0,
            "fga": pts / 2, "fta": 0, "ftm": 0, "fg3a": 0,
            "poss": poss if poss is not None else minutes * 2, "plus_minus": pm,
            "usg_pct": 0.2, "ast_pct": 0.1, "reb_pct": 0.1, "tov_pct": 10.0,
            "net_rating": 0.0, "def_rating": 110.0, "pie": pie}


PICKS = pd.DataFrame([
    {"player_id": 1, "draft_year": 2014, "overall_pick": 41, "player_name": "Stash",
     "verdict": "max", "next_cap_share": 0.25},
    {"player_id": 2, "draft_year": 2014, "overall_pick": 1, "player_name": "Never played",
     "verdict": "out_of_league", "next_cap_share": None},
])


def test_early_seasons_are_the_first_two_he_played_not_the_first_two_after_the_draft():
    # Drafted 2014, stashed a year, so his first NBA season is 2015-16.
    s = pd.DataFrame([season(1, "2015-16", 1000, age=20), season(1, "2016-17", 2000, age=21),
                      season(1, "2017-18", 3000, age=22)])
    e = early_profile(s, PICKS).set_index("player_id")
    assert e.loc[1, "early_min"] == 3000          # 1000 + 2000, not the third season
    assert e.loc[1, "first_start"] == 2015
    assert e.loc[1, "draft_age"] == 19            # 20 in his first season, minus the stash year


def test_rates_are_rebuilt_from_totals_and_weighted_by_minutes():
    s = pd.DataFrame([season(1, "2015-16", 1000, pie=0.05), season(1, "2016-17", 3000, pie=0.15)])
    e = early_profile(s, PICKS).set_index("player_id")
    assert e.loc[1, "pie"] == pytest.approx((1000 * 0.05 + 3000 * 0.15) / 4000)
    assert e.loc[1, "mpg"] == pytest.approx(4000 / 100)
    assert e.loc[1, "pts_100"] == pytest.approx(2000 / (8000 / 100))


def test_later_outcome_counts_years_3_to_6_and_zero_for_players_who_never_played():
    # 2014 draft: year 1 = 2014-15, so years 3-6 are 2016-17 .. 2019-20.
    s = pd.DataFrame([season(1, "2015-16", 999, pie=0.2),     # year 2: not counted
                      season(1, "2016-17", 1000, pie=0.2),    # year 3
                      season(1, "2019-20", 500, pie=-0.1),    # year 6, negative PIE counts as 0
                      season(1, "2020-21", 999, pie=0.2)])    # year 7: not counted
    out = later_outcome(s, PICKS).set_index("player_id")
    assert out.loc[1, "later_min"] == 1500
    assert out.loc[1, "later_impact"] == pytest.approx(1000 * 0.2 / 0.10)
    assert out.loc[2, "later_min"] == 0 and out.loc[2, "later_impact"] == 0


def test_never_paid_again_counts_as_zero_percent_of_the_cap():
    s = pd.DataFrame([season(1, "2015-16", 1000)])
    df = build_signal_table(PICKS, s).set_index("player_id")
    assert df.loc[2, "next_cap_share"] == 0
    assert np.isnan(df.loc[2, "early_min"])       # never played: no early numbers


def test_pick_adjusted_correlation_ignores_what_draft_position_already_explains():
    rng = np.random.default_rng(0)
    pick = np.arange(1, 201)
    # Feature and outcome both just follow the pick, plus unrelated noise:
    # raw they look linked, but among players at the same pick they're not.
    df = pd.DataFrame({"overall_pick": pick,
                       "x": -pick + rng.normal(0, 5, 200),
                       "y": -pick + rng.normal(0, 5, 200)})
    raw, adj, n = pick_adjusted_correlation(df, "x", "y")
    assert n == 200 and raw > 0.9 and abs(adj) < 0.2
    # A feature that really does predict the outcome beyond the pick survives.
    df["y2"] = -pick + 10 * (df["x"] + pick)
    _, adj2, _ = pick_adjusted_correlation(df, "x", "y2")
    assert adj2 > 0.5


def test_early_score_only_for_500_plus_minutes_and_labels_follow_the_rules():
    df = pd.DataFrame({
        "player_id": range(1, 12), "early_min": [400] + [1000] * 10,
        "mpg": range(11), "pie": range(11), "ts_pct": range(11),
        "plus_minus_100": range(11), "ft_pct": range(11),
        "later_min": [0, 999, 1000, 5399, 5400] + [6000] * 6,
        "later_impact_pctile": [0.1] * 10 + [0.95],
    })
    out = add_outcome_labels(add_early_score(df)).set_index("player_id")
    assert np.isnan(out.loc[1, "early_score"])            # under 500 early minutes
    assert out.loc[11, "early_score"] == 100 and out.loc[11, "early_fifth"] == "top 20%"
    assert out.loc[2, "washed_out"] and not out.loc[3, "washed_out"]
    assert not out.loc[4, "starter"] and out.loc[5, "starter"]
    assert out.loc[11, "star"] and not out.loc[10, "star"]
