"""Offline tests: check the database code without touching the internet.

We build a tiny fake draft (2 picks) that looks like nba_api's output, then
check that it's cleaned, saved and read back correctly. Run with:
    pytest
"""

import pandas as pd

from nba_draft.db import connect, init_db
from nba_draft.fetch_draft import clean_draft_frame, save_draft_class


def fake_raw_draft() -> pd.DataFrame:
    """Two made-up rows shaped like nba_api's DraftHistory table."""
    return pd.DataFrame(
        {
            "PERSON_ID": [2, 1],
            "PLAYER_NAME": ["Player Two", "Player One"],
            "SEASON": ["2015", "2015"],
            "ROUND_NUMBER": [1, 1],
            "ROUND_PICK": [2, 1],
            "OVERALL_PICK": [2, 1],
            "DRAFT_TYPE": ["Draft", "Draft"],
            "TEAM_ID": [10, 20],
            "TEAM_CITY": ["A", "B"],
            "TEAM_NAME": ["Alphas", "Betas"],
            "TEAM_ABBREVIATION": ["AAA", "BBB"],
            "ORGANIZATION": ["State U", "Club X"],
            "ORGANIZATION_TYPE": ["College/University", "Other Team/Club"],
        }
    )


def test_clean_renames_and_sorts():
    df = clean_draft_frame(fake_raw_draft())
    assert list(df["overall_pick"]) == [1, 2]          # sorted by pick
    assert "player_name" in df.columns                 # renamed
    assert df["draft_year"].dtype.kind == "i"          # '2015' text -> integer


def test_save_and_read_back(tmp_path):
    # tmp_path is a throwaway folder pytest gives each test
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    df = clean_draft_frame(fake_raw_draft())

    save_draft_class(conn, df)
    save_draft_class(conn, df)  # saving twice must not duplicate rows

    assert conn.execute("SELECT COUNT(*) FROM draft_picks").fetchone()[0] == 2
    name = conn.execute(
        "SELECT p.player_name FROM draft_picks d JOIN players p USING (player_id) "
        "WHERE d.overall_pick = 1"
    ).fetchone()[0]
    assert name == "Player One"
