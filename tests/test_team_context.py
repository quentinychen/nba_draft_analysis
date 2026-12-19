"""Offline tests for step 13 (team context). Fake downloads, made-up teams."""

import numpy as np
import pandas as pd

from nba_draft.team_context import (
    coach_change_table, download_team_context, read_team_context, team_features,
)

STANDINGS = pd.DataFrame({"season": ["2014-15", "2015-16", "2016-17", "2015-16", "2016-17"],
                          "team_id": [1, 1, 1, 2, 2], "win_pct": [0.25, 0.30, 0.40, 0.70, 0.60]})
COACHES = pd.DataFrame({"season": ["2014-15", "2015-16", "2016-17", "2014-15", "2015-16", "2016-17"],
                        "team_id": [1, 1, 1, 2, 2, 2],
                        "head_coach": ["Ann", "Bob", "Bob", "Cy", "Cy", "Cy"]})


def test_coach_change_compares_with_the_season_before():
    c = coach_change_table(COACHES).set_index(["season", "team_id"])["changed"]
    assert np.isnan(c[("2014-15", 1)])           # no season before it to compare
    assert c[("2015-16", 1)] == 1 and c[("2016-17", 1)] == 0 and c[("2015-16", 2)] == 0


def test_team_features_for_a_pick():
    picks = pd.DataFrame({"player_id": [10, 11], "draft_year": 2015, "team_id": [1, 2]})
    seasons = pd.DataFrame({"player_id": [10, 10, 11], "season": ["2015-16", "2016-17", "2015-16"],
                            "team_id": [1, 2, 2]})
    f = team_features(picks, seasons, STANDINGS, COACHES).set_index("player_id")
    assert f.loc[10, "draft_team_prev_win"] == 0.25          # team 1 in 2014-15
    assert f.loc[10, "rookie_team_win"] == 0.30
    assert f.loc[10, "traded_early"] == 1 and np.isnan(f.loc[11, "traded_early"])
    assert f.loc[10, "coach_changes"] == 1                    # Ann -> Bob, then Bob stays
    assert f.loc[11, "coach_changes"] == 0                    # counted even though he left


def test_download_saves_each_file_once(tmp_path):
    calls = []

    def st(season):
        calls.append(season)
        return pd.DataFrame({"season": [season], "team_id": [1], "win_pct": [0.5]})

    def co(team, season):
        calls.append((team, season))
        if team == 2:
            raise TimeoutError
        return pd.DataFrame({"season": [season], "team_id": [team], "head_coach": ["X"]})

    c = download_team_context(2009, [1, 2], tmp_path, st, co, sleep=lambda s: None, max_attempts=2)
    assert c == {"saved earlier": 0, "downloaded": 2, "failed": 1}
    calls.clear()
    download_team_context(2009, [1], tmp_path, st, co, sleep=lambda s: None)
    assert calls == []
    standings, coaches = read_team_context(tmp_path)
    assert len(standings) == 1 and list(coaches["head_coach"]) == ["X"]
