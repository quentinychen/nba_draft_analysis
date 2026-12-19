"""Offline tests for step 7 (draft combine). Made-up players, one test per rule."""

import pandas as pd
import pytest

from nba_draft.combine import (
    build_combine_table, combine_season_label, download_combines, match_combine_to_picks,
    size_group, tidy_combine,
)
from nba_draft.db import connect, init_db


def raw_row(pid, name="P", height=78.0, wingspan=82.0, vertical="35.5", **extra):
    row = {"SEASON": "2014-15", "PLAYER_ID": pid, "PLAYER_NAME": name, "POSITION": "SF",
           "HEIGHT_WO_SHOES": height, "WINGSPAN": wingspan, "STANDING_REACH": 104.0,
           "WEIGHT": 215, "MAX_VERTICAL_LEAP": vertical, "SPOT_NBA_TOP_KEY": "3-5"}
    row.update(extra)
    return row


def test_season_label_is_the_combine_year_and_the_next():
    assert combine_season_label(2014) == "2014-15"
    assert combine_season_label(2009) == "2009-10"


def test_tidy_turns_dashes_into_blanks_keeps_year_from_the_file_and_drops_shooting_spots():
    raw = pd.DataFrame([raw_row(1, vertical="-"), raw_row(2), raw_row(2)])   # 2 listed twice
    t = tidy_combine(2014, raw).set_index("player_id")
    assert len(t) == 2
    assert pd.isna(t.loc[1, "max_vertical"]) and t.loc[2, "max_vertical"] == 35.5
    assert (t["combine_year"] == 2014).all()
    assert "SPOT_NBA_TOP_KEY" not in t.columns and pd.isna(t.loc[1, "lane_agility_time"])


def test_empty_combine_year_gives_an_empty_table():
    assert build_combine_table({2014: pd.DataFrame()}).empty


def test_match_takes_latest_combine_before_the_draft_and_adds_ape_index():
    combine = build_combine_table({
        2013: pd.DataFrame([raw_row(1, wingspan=80.0)]),     # went back to school
        2014: pd.DataFrame([raw_row(1, wingspan=81.0)]),     # measured again: use this one
        2016: pd.DataFrame([raw_row(1, wingspan=99.0)]),     # after his draft: ignore
    })
    picks = pd.DataFrame({"player_id": [1, 2], "draft_year": [2014, 2014], "overall_pick": [5, 6]})
    m = match_combine_to_picks(picks, combine).set_index("player_id")
    assert m.loc[1, "wingspan"] == 81.0 and m.loc[1, "combine_offset"] == 0
    assert m.loc[1, "ape_index"] == pytest.approx(81.0 - 78.0)
    assert m.loc[1, "max_touch"] == pytest.approx(104.0 + 35.5)
    assert pd.isna(m.loc[2, "combine_year"])                # didn't attend: blank, not dropped


def test_download_skips_saved_years_retries_and_reports_failures(tmp_path):
    (tmp_path / "2010.csv").write_text("PLAYER_ID\n1\n")
    calls = {"n": 0}

    def flaky(year):
        calls["n"] += 1
        if year == 2011 and calls["n"] == 1:
            raise TimeoutError("slow")
        if year == 2012:
            raise TimeoutError("down")
        return pd.DataFrame([raw_row(7)])

    out = download_combines([2010, 2011, 2012], raw_dir=tmp_path, fetch=flaky,
                            max_attempts=2, sleep=lambda s: None)
    assert out[2010] == "saved earlier"
    assert out[2011].startswith("downloaded") and (tmp_path / "2011.csv").exists()
    assert out[2012].startswith("FAILED") and not (tmp_path / "2012.csv").exists()


def test_size_groups():
    assert size_group(74.0).startswith("guard")
    assert size_group(78.0).startswith("wing")
    assert size_group(81.0).startswith("big")
    assert size_group(float("nan")) is None


def test_table_loads_into_sqlite_including_players_we_did_not_draft(tmp_path):
    conn = connect(tmp_path / "t.db")
    init_db(conn)
    from nba_draft.combine import save_combine_table
    save_combine_table(conn, build_combine_table({2026: pd.DataFrame([raw_row(1642892, "Prospect")])}))
    assert conn.execute("SELECT player_name, wingspan FROM combine_measurements").fetchall() == [
        ("Prospect", 82.0)]
