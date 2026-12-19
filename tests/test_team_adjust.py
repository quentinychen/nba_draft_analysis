"""Offline tests for step 15 (rookie minutes adjusted for team quality). Made-up players."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.team_adjust import add_adjusted_minutes, early_team_win, fit_minutes_adjustment

STANDINGS = pd.DataFrame({"season": ["2015-16", "2016-17", "2015-16", "2016-17"],
                          "team_id": [1, 1, 2, 2], "win_pct": [0.20, 0.30, 0.70, 0.60]})


def test_team_win_is_weighted_by_his_minutes_over_his_first_two_seasons():
    seasons = pd.DataFrame({"player_id": [9, 9, 9], "season": ["2015-16", "2016-17", "2017-18"],
                            "team_id": [1, 2, 2], "min": [1000.0, 3000.0, 3000.0]})
    w = early_team_win(seasons, STANDINGS)
    assert w[9] == pytest.approx((0.20 * 1000 + 0.60 * 3000) / 4000)   # 2017-18 not counted


def test_bad_team_minutes_are_marked_down_and_good_team_minutes_up():
    rng = np.random.default_rng(0)
    win = rng.uniform(0.2, 0.8, 300)
    h = pd.DataFrame({"early_min": 1500.0, "early_team_win": win,
                      "mpg": 30 - 20 * win + rng.normal(0, 1, 300)})
    adj = fit_minutes_adjustment(h)
    assert adj["slope"] == pytest.approx(-20, abs=1.5)
    two = add_adjusted_minutes(pd.DataFrame({"mpg": [20.0, 20.0, 20.0],
                                             "early_team_win": [0.25, 0.75, np.nan]}), adj)
    bad, good, unknown = two["mpg_team_adj"]
    assert bad < 20 < good and unknown == 20
