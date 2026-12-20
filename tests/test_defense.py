"""Offline tests for step 16 (NBA defense tracking and on/off). Made-up players."""

import pandas as pd
import pytest

from nba_draft.defense import (
    add_two_way_outcome, build_defense_seasons, defend_seasons, defense_jobs, download_defense,
    early_defense, later_onoff, onoff_seasons,
)


def _onoff(rows):
    return pd.DataFrame(rows, columns=["VS_PLAYER_ID", "TEAM_ID", "SEASON", "COURT_STATUS",
                                       "MIN", "DEF_RATING", "NET_RATING"])


def test_onoff_signs_make_bigger_better():
    o = _onoff([(1, 10, "2015-16", "On", 1000, 105.0, 4.0),
                (1, 10, "2015-16", "Off", 2000, 110.0, -1.0)])
    t = onoff_seasons(o).iloc[0]
    assert t["def_onoff"] == pytest.approx(5.0)     # team allows 5 fewer with him on
    assert t["net_onoff"] == pytest.approx(5.0)


def test_traded_player_is_minute_weighted_and_tiny_minutes_dropped():
    o = _onoff([(1, 10, "2015-16", "On", 300, 100.0, 0.0), (1, 10, "2015-16", "Off", 1000, 110.0, 0.0),
                (1, 20, "2015-16", "On", 900, 110.0, 0.0), (1, 20, "2015-16", "Off", 1000, 110.0, 0.0),
                (2, 10, "2015-16", "On", 100, 90.0, 0.0), (2, 10, "2015-16", "Off", 1000, 110.0, 0.0)])
    t = onoff_seasons(o).set_index("player_id")
    assert t.loc[1, "def_onoff"] == pytest.approx((10 * 300 + 0 * 900) / 1200)
    assert t.loc[1, "on_min"] == 1200
    assert 2 not in t.index                          # 100 minutes on is noise


def test_defended_fg_combines_teams_as_expected_makes():
    d = pd.DataFrame({"CLOSE_DEF_PERSON_ID": [1, 1], "SEASON": ["2015-16"] * 2,
                      "D_FGM": [40, 10], "D_FGA": [100, 50], "NORMAL_FG_PCT": [0.45, 0.40]})
    t = defend_seasons(d, "all").iloc[0]
    assert t["all_dfga"] == 150
    assert t["all_dfg_diff"] == pytest.approx((0.45 * 100 + 0.40 * 50 - 50) / 150)


def test_rim_file_uses_its_own_column_names():
    # Real header of defend_rim_<season>.csv (LeagueDashPtDefend, "Less Than 6Ft").
    d = pd.DataFrame({"CLOSE_DEF_PERSON_ID": [1], "SEASON": ["2015-16"], "FGM_LT_06": [300],
                      "FGA_LT_06": [642], "LT_06_PCT": [0.467], "NS_LT_06_PCT": [0.594]})
    t = defend_seasons(d, "rim").iloc[0]
    assert t["rim_dfga"] == 642
    assert t["rim_dfg_diff"] == pytest.approx((0.594 * 642 - 300) / 642)


def _raw():
    onoff = _onoff([(1, 10, s, st, m, dr, nr) for s in ["2014-15", "2015-16", "2016-17", "2018-19"]
                    for st, m, dr, nr in [("On", 1000, 104.0, 3.0), ("Off", 2000, 108.0, -1.0)]])
    defend = pd.DataFrame({"CLOSE_DEF_PERSON_ID": [1], "SEASON": ["2015-16"], "D_FGM": [40],
                           "D_FGA": [100], "NORMAL_FG_PCT": [0.45]})
    hustle = pd.DataFrame({"PLAYER_ID": [1], "SEASON": ["2016-17"], "MIN": [1000],
                           "DEFLECTIONS": [50], "CONTESTED_SHOTS": [200]})
    return {"onoff": onoff, "defend_overall": defend, "defend_rim": defend.iloc[0:0], "hustle": hustle}


def test_early_defense_uses_his_first_two_nba_seasons():
    ds = build_defense_seasons(_raw())
    seasons = pd.DataFrame({"player_id": [1, 1, 1], "season": ["2015-16", "2016-17", "2018-19"]})
    e = early_defense(ds, seasons).set_index("player_id").loc[1]
    assert e["def_onoff"] == pytest.approx(4.0)
    assert e["dfg_diff"] == pytest.approx(0.05)
    assert e["deflections_36"] == pytest.approx(50 / 1000 * 36)


def test_later_onoff_counts_years_3_to_6_and_zero_for_no_shows():
    ds = build_defense_seasons(_raw())
    picks = pd.DataFrame({"player_id": [1, 2], "draft_year": [2014, 2014]})
    t = later_onoff(ds, picks).set_index("player_id")
    # 2014 draft: year 3 = 2016-17, year 5 = 2018-19 -> two seasons of 1000 min x +4 net
    assert t.loc[1, "later_net_onoff"] == pytest.approx(2 * 1000 * 4 / 100)
    assert t.loc[2, "later_net_onoff"] == 0.0
    two = add_two_way_outcome(t.reset_index().assign(later_impact=[5.0, 0.0]))
    assert two["later_two_way"].iloc[0] > two["later_two_way"].iloc[1]


def test_download_skips_saved_files_and_retries(tmp_path):
    calls = {"n": 0}

    def flaky(season):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("slow")
        return pd.DataFrame({"PLAYER_ID": [1], "SEASON": [season]})

    jobs = defense_jobs(2017, [10], raw_dir=tmp_path, fetch_onoff=lambda s, t: pd.DataFrame({"x": [1]}),
                        fetch_defend=lambda s, c: pd.DataFrame({"x": [1]}), fetch_hustle=flaky)
    assert jobs[0][0].name == "hustle_2016-17.csv"           # small league-wide files first
    counts = download_defense(jobs, sleep=lambda s: None)
    assert counts["failed"] == 0 and counts["downloaded"] == len(jobs)
    again = download_defense(jobs, sleep=lambda s: None)
    assert again["saved earlier"] == len(jobs)
