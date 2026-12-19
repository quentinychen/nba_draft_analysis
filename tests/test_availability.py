"""Offline tests for step 14 (games missed in college). Made-up players."""

import pandas as pd
import pytest

from nba_draft.availability import availability

COLLEGE = pd.DataFrame({
    "torvik_id": [1, 1, 2, 2, 3],
    "season":    [2014, 2015, 2014, 2015, 2015],
    "team":      ["Duke", "Duke", "Duke", "Duke", "Duke"],
    "g":         [30.0, 8.0, 32.0, 35.0, 20.0],
})
MATCHES = pd.DataFrame({"player_id": [10, 20], "torvik_id": [1, 2], "final_season": [2015, 2015]})


def test_shares_use_the_teams_most_games_as_its_schedule():
    a = availability(MATCHES, COLLEGE).set_index("player_id")
    assert a.loc[10, "final_share"] == pytest.approx(8 / 35)
    assert a.loc[10, "career_share"] == pytest.approx(38 / 67)
    assert a.loc[10, "missed_big"] == 1 and a.loc[20, "missed_big"] == 0
    assert a.loc[20, "final_share"] == 1.0


def test_seasons_after_the_draft_are_ignored():
    m = MATCHES.assign(final_season=[2014, 2014])
    a = availability(m, COLLEGE).set_index("player_id")
    assert a.loc[10, "final_share"] == pytest.approx(30 / 32) and a.loc[10, "missed_big"] == 0
