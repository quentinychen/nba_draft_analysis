"""Offline tests for step 2: the multi-year loader and the data checks.

Instead of calling stats.nba.com, we hand the loader a fake downloader that
makes up a 60-pick draft, and a fake `sleep` that doesn't actually wait.
So these tests run in about a second with no internet.
"""

import pandas as pd
import pytest

from nba_draft.checks import (
    check_all_years_present, check_duplicate_players, check_pick_numbers,
    check_picks_per_year, check_player_ids, load_picks, run_checks, summarize,
)
from nba_draft.db import connect, init_db
from nba_draft.fetch_draft import clean_draft_frame, fetch_and_save_years, fetch_with_retries


def fake_draft(year: int, n_picks: int = 60) -> pd.DataFrame:
    """A made-up draft class shaped like nba_api's output, already cleaned."""
    picks = range(1, n_picks + 1)
    raw = pd.DataFrame({
        "PERSON_ID": [year * 100 + p for p in picks],   # unique id per player
        "PLAYER_NAME": [f"Player {year}-{p}" for p in picks],
        "SEASON": [str(year)] * n_picks,
        "ROUND_NUMBER": [1 if p <= 30 else 2 for p in picks],
        "ROUND_PICK": [p if p <= 30 else p - 30 for p in picks],
        "OVERALL_PICK": list(picks),
        "TEAM_ID": [1610612700 + (p % 30) for p in picks],
        "TEAM_ABBREVIATION": [f"T{p % 30:02d}" for p in picks],
        "ORGANIZATION": ["State U" if p % 4 else "Club X" for p in picks],
        "ORGANIZATION_TYPE": ["College/University" if p % 4 else "Other Team/Club" for p in picks],
    })
    return clean_draft_frame(raw)


class FakeClock:
    """Stands in for time.sleep: records how long we *would* have waited."""
    def __init__(self):
        self.waits = []

    def __call__(self, seconds):
        self.waits.append(seconds)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    init_db(c)
    yield c
    c.close()


# --- retries ---------------------------------------------------------------

def test_retry_succeeds_after_two_failures():
    calls = []

    def flaky(year):
        calls.append(year)
        if len(calls) < 3:
            raise TimeoutError("site is slow")
        return fake_draft(year)

    clock = FakeClock()
    df = fetch_with_retries(2015, fetch=flaky, sleep=clock)
    assert len(df) == 60
    assert len(calls) == 3              # failed, failed, worked
    assert clock.waits == [5.0, 10.0]   # waits double each time


def test_retry_gives_up_eventually():
    def always_fails(year):
        raise ConnectionError("blocked")

    with pytest.raises(ConnectionError):
        fetch_with_retries(2015, fetch=always_fails, max_attempts=3, sleep=FakeClock())


# --- loading several years -------------------------------------------------

def test_load_years_pauses_and_saves(conn, tmp_path):
    clock = FakeClock()
    results = fetch_and_save_years(conn, range(2010, 2013), pause_seconds=3,
                                   fetch=fake_draft, sleep=clock, raw_dir=tmp_path / "raw")
    assert all(v == "saved 60 picks" for v in results.values())
    assert conn.execute("SELECT COUNT(*) FROM draft_picks").fetchone()[0] == 180
    assert clock.waits == [3, 3]                      # a pause between each of 3 years
    assert (tmp_path / "raw" / "draft_2011.csv").exists()


def test_rerun_skips_loaded_years(conn):
    fetch_and_save_years(conn, [2010, 2011], fetch=fake_draft, sleep=FakeClock(), raw_dir=None)

    downloaded = []

    def tracking_fetch(year):
        downloaded.append(year)
        return fake_draft(year)

    results = fetch_and_save_years(conn, [2010, 2011, 2012], fetch=tracking_fetch,
                                   sleep=FakeClock(), raw_dir=None)
    assert downloaded == [2012]                      # only the new year
    assert results[2010].startswith("skipped")


def test_one_bad_year_does_not_stop_the_rest(conn):
    def broken_2011(year):
        if year == 2011:
            raise ConnectionError("blocked")
        return fake_draft(year)

    results = fetch_and_save_years(conn, [2010, 2011, 2012], fetch=broken_2011,
                                   sleep=FakeClock(), raw_dir=None)
    assert results[2011].startswith("FAILED")
    assert results[2012] == "saved 60 picks"


# --- data checks -----------------------------------------------------------

def load_clean_years(conn, years):
    fetch_and_save_years(conn, years, fetch=fake_draft, sleep=FakeClock(), raw_dir=None)
    return load_picks(conn)


def test_clean_data_passes_every_check(conn):
    picks = load_clean_years(conn, range(2010, 2021))
    results = run_checks(picks)
    assert all(r.passed for r in results), [r for r in results if not r.passed]


def test_checks_catch_missing_year_and_short_draft(conn):
    picks = load_clean_years(conn, [2010, 2012])
    picks = picks[~((picks.draft_year == 2012) & (picks.overall_pick == 47))]  # "forfeited" pick

    assert check_all_years_present(picks, 2010, 2012).details == ["missing year: 2011"]
    assert check_picks_per_year(picks).details == ["2012: 59 picks"]
    assert check_pick_numbers(picks).details == ["2012: no pick number [47]"]


def test_checks_catch_bad_ids_and_duplicates(conn):
    picks = load_clean_years(conn, [2010])
    picks.loc[picks.overall_pick == 5, "player_id"] = 0                 # missing ID
    picks.loc[picks.overall_pick == 9, ["player_id", "player_name"]] = (
        picks.loc[picks.overall_pick == 8, ["player_id", "player_name"]].values  # same person twice
    )
    assert not check_player_ids(picks).passed
    dup = check_duplicate_players(picks)
    assert not dup.passed and "2010 #8, 2010 #9" in dup.details[0]


def test_summary_tables(conn):
    picks = load_clean_years(conn, [2010, 2011])
    s = summarize(picks)
    assert list(s["picks_per_year"]["total"]) == [60, 60]
    assert s["where_from"].loc["College/University", "picks"] == 90   # 3 of every 4 picks


def test_summary_labels_empty_sources(conn):
    # The real data has a couple of picks whose source is "" rather than missing.
    picks = load_clean_years(conn, [2010])
    picks.loc[picks.overall_pick == 3, "organization_type"] = ""
    assert summarize(picks)["where_from"].loc["(blank)", "picks"] == 1
