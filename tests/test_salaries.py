"""Offline tests for step 3: salary matching, rookie deals and verdicts.

Every test uses small made-up tables, so they run in about a second with no
internet. The made-up players are built to hit one rule each (a max
extension, a 2nd-rounder who gets paid early, someone who left the league...).
"""

import pandas as pd
import pytest

from nba_draft.db import connect, init_db
from nba_draft.salaries import (
    build_salary_tables, derive_contracts, download_salary_sources, match_to_players,
    normalize_name, season_end_year, season_label, tidy_current, tier_for,
)
from nba_draft.salary_checks import build_salary_report

# A flat $100M cap every season keeps the arithmetic easy: $25M = 25%.
CAP = pd.DataFrame({"season_end": range(2005, 2030), "salary_cap_usd": 100_000_000})


def salary_rows(player_id, pays, team="AAA", first_season_end=2011):
    """Rows for one player: pays[i] is his pay in season first_season_end + i (None = not paid)."""
    return [
        {"player_id": player_id, "season_end": first_season_end + i, "team": team, "salary_usd": p}
        for i, p in enumerate(pays) if p is not None
    ]


def verdicts_for(rows, picks, last=2025, covered=None):
    """Run derive_contracts. Unless told otherwise, pretend every season has data."""
    covered = set(range(2005, last + 1)) if covered is None else covered
    salaries = pd.DataFrame(rows)
    rookie, verdicts = derive_contracts(salaries, picks, CAP, last, covered)
    return rookie, verdicts.set_index("player_id")


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def test_season_labels():
    assert season_label(2016) == "2015-16"
    assert season_label(2000) == "1999-00"
    assert season_end_year("2015-16") == 2016


@pytest.mark.parametrize("raw, expected", [
    ("Dennis Schröder", "dennis schroder"),
    ("P.J. Tucker", "pj tucker"),
    ("Gary Payton II", "gary payton"),
    ("Michael Porter Jr.", "michael porter"),
    ("Sir'Dominic Pointer", "sirdominic pointer"),
    ("Luwawu-Cabarrot", "luwawu cabarrot"),
])
def test_normalize_name(raw, expected):
    assert normalize_name(raw) == expected


def test_tiers():
    assert tier_for(0.02) == "minimum"
    assert tier_for(0.08) == "rotation"
    assert tier_for(0.15) == "starter"
    assert tier_for(0.22) == "max"


def test_current_contracts_keep_first_season_only():
    raw = pd.DataFrame({
        "Player": ["A", "B"], "Team": ["X", "Y"],
        "2025-26": [5_000_000, 0], "2026-27": [6_000_000, 7_000_000], "index": [None, None],
    })
    out = tidy_current(raw)
    assert list(out["source_name"]) == ["A"]          # B has no 2025-26 pay
    assert list(out["season_end"]) == [2026]


# ---------------------------------------------------------------------------
# Matching salary rows to our players
# ---------------------------------------------------------------------------

PICKS = pd.DataFrame({
    "player_id": [1, 2, 3, 4, 5],
    "player_name": ["Ann Able", "Bob Baker", "Cal Cole", "Justin Jackson", "Justin Jackson"],
    "draft_year": [2010, 2010, 2010, 2017, 2018],
})


def source(rows):
    return pd.DataFrame(rows, columns=["source_name", "nba_id", "season_end", "team",
                                       "salary_usd", "source"]).astype({"nba_id": "Int64"})


def test_matching_rules():
    rows = source([
        ["Ann Able", 1, 2011, "X", 1e6, "h"],         # has the ID
        ["Ann Able", None, 2012, "X", 1e6, "h"],      # ID missing, but every other Ann Able row says 1
        ["Robert B", None, 2011, "X", 1e6, "h"],      # listed alias for player 2
        ["Cal Cole", None, 2011, "X", 1e6, "h"],      # no ID anywhere, one drafted Cal Cole
        ["Justin Jackson", None, 2019, "X", 1e6, "h"],  # two drafted Justin Jacksons: skip
        ["Ann Able", 1, 2009, "X", 1e6, "h"],         # before her draft: dropped
        ["Someone Else", 99, 2011, "X", 1e6, "h"],    # not one of our players
    ])
    out = match_to_players(rows, PICKS, aliases={normalize_name("Robert B"): 2})
    got = {(r.player_id, r.season_end): r.matched_by for r in out.itertuples()}
    assert got == {(1, 2011): "nba_id", (1, 2012): "id_by_name", (2, 2011): "alias", (3, 2011): "name"}


def test_name_used_by_an_older_player_is_not_matched():
    # 'Cal Cole' rows with someone else's ID mean there's another Cal Cole:
    # a row with no ID could be either, so it's left out.
    rows = source([
        ["Cal Cole", 555, 2008, "X", 1e6, "h"],
        ["Cal Cole", None, 2012, "X", 1e6, "h"],
    ])
    assert match_to_players(rows, PICKS).empty


# ---------------------------------------------------------------------------
# Rookie deals and verdicts
# ---------------------------------------------------------------------------

def test_first_rounder_gets_max_extension_with_same_team():
    picks = pd.DataFrame({"player_id": [1], "draft_year": [2010]})
    rows = salary_rows(1, [5e6, 5.2e6, 5.5e6, 7e6, 25e6])
    rookie, v = verdicts_for(rows, picks)
    assert list(rookie["season_number"]) == [1, 2, 3, 4]
    assert rookie["salary_usd"].sum() == 22_700_000
    assert v.at[1, "verdict"] == "max"
    assert v.at[1, "next_season"] == "2014-15"   # 4 seasons 2010-11 to 2013-14, then this
    assert v.at[1, "stayed_with_team"] == 1


def test_big_raise_inside_four_years_ends_rookie_deal_early():
    # A 2nd-rounder on ~$1M who signs a $20M deal in his 3rd season.
    picks = pd.DataFrame({"player_id": [2], "draft_year": [2010]})
    rows = salary_rows(2, [1e6, 1.1e6, 20e6, 21e6])
    rookie, v = verdicts_for(rows, picks)
    assert list(rookie["season_number"]) == [1, 2]
    assert v.at[2, "next_season"] == "2012-13"
    assert v.at[2, "verdict"] == "max"


def test_raise_from_partial_salary_is_not_a_new_deal():
    # $50k (10-day contract) then a $1M minimum: more than double, but tiny.
    picks = pd.DataFrame({"player_id": [3], "draft_year": [2010]})
    rookie, v = verdicts_for(salary_rows(3, [50e3, 1e6, 1e6, 1e6, 1.2e6]), picks)
    assert len(rookie) == 4
    assert v.at[3, "verdict"] == "minimum"


def test_out_of_league_never_paid_and_traded():
    picks = pd.DataFrame({"player_id": [4, 5, 6], "draft_year": [2010] * 3})
    rows = (salary_rows(4, [1e6, 1e6])                               # gone after 2 years
            + salary_rows(6, [2e6, 2e6, 2e6, 2e6]) + salary_rows(6, [None] * 4 + [8e6], team="BBB"))
    _, v = verdicts_for(rows, picks)
    assert v.at[4, "verdict"] == "out_of_league"
    assert v.at[5, "verdict"] == "never_paid"
    assert v.at[6, "verdict"] == "rotation" and v.at[6, "stayed_with_team"] == 0


def test_one_missing_season_after_rookie_deal_is_skipped_over():
    picks = pd.DataFrame({"player_id": [7], "draft_year": [2010]})
    _, v = verdicts_for(salary_rows(7, [1e6] * 4 + [None, 9e6]), picks)
    assert v.at[7, "verdict"] == "rotation"
    assert v.at[7, "next_season"] == "2015-16"   # 2014-15 had no pay, so it looks one further


def test_too_early_and_data_gap():
    picks = pd.DataFrame({"player_id": [8, 9], "draft_year": [2020, 2010]})
    rows = salary_rows(8, [1e6] * 4, first_season_end=2022)          # rookie deal ends 2024-25
    rows += salary_rows(9, [1e6] * 4)                                 # ends 2013-14
    covered = set(range(2005, 2026)) - {2015}                         # pretend 2014-15 is missing
    _, v = verdicts_for(rows, picks, last=2025, covered=covered)
    assert v.at[8, "verdict"] == "too_early"
    assert v.at[9, "verdict"] == "data_gap"


# ---------------------------------------------------------------------------
# End to end: raw files -> database -> report
# ---------------------------------------------------------------------------

def test_download_skips_files_already_saved(tmp_path):
    calls = []

    def fake_download(url, dest):
        calls.append(url)
        dest.write_text("x")

    download_salary_sources(tmp_path, download=fake_download)
    download_salary_sources(tmp_path, download=fake_download)          # second run: nothing new
    assert len(calls) == 3
    download_salary_sources(tmp_path, refresh=True, download=fake_download)
    assert len(calls) == 6


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    init_db(c)
    c.executemany("INSERT INTO players VALUES (?, ?)", [(1, "Ann Able"), (2, "Bob Baker")])
    c.executemany(
        "INSERT INTO draft_picks (draft_year, overall_pick, round_number, round_pick, player_id, team_abbreviation)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(2010, 1, 1, 1, 1, "AAA"), (2010, 31, 2, 1, 2, "BBB")])
    c.commit()
    yield c
    c.close()


def test_build_tables_and_report(conn, tmp_path):
    frames = {
        "salaries_history": pd.DataFrame({
            # "Old Vet" isn't one of our picks; his rows show the source covers
            # every season 2011-2016, so Bob's missing pay means he left the league.
            "player": ["Ann Able"] * 5 + ["Bob Baker"] + ["Old Vet"] * 6,
            "salary": [5e6, 5.2e6, 5.5e6, 7e6, 25e6, 1e6] + [3e6] * 6,
            "team": ["AAA"] * 5 + ["BBB"] + ["CCC"] * 6,
            "year": [2011, 2012, 2013, 2014, 2015, 2011] + list(range(2011, 2017)),
            "nba_id": [1.0] * 5 + [2.0] + [99.0] * 6,
        }),
        "current_contracts": pd.DataFrame({
            "Player": ["Ann Able"], "Team": ["AAA"], "2025-26": [30e6], "index": [None]}),
        "salary_cap": pd.DataFrame({"Salary Cap": [100e6] * 25, "year": list(range(2005, 2030))}),
    }
    build_salary_tables(conn, frames, aliases={})
    verdicts = dict(conn.execute("SELECT player_id, verdict FROM second_contracts"))
    assert verdicts == {1: "max", 2: "out_of_league"}
    assert conn.execute("SELECT COUNT(*) FROM rookie_contracts").fetchone()[0] == 5   # 4 + 1
    assert conn.execute("SELECT salary_cap_usd FROM salary_cap WHERE season = '2015-16'").fetchone()[0] == 100_000_000

    # Running it again rebuilds rather than duplicating.
    build_salary_tables(conn, frames, aliases={})
    assert conn.execute("SELECT COUNT(*) FROM second_contracts").fetchone()[0] == 2

    report, _ = build_salary_report(conn)
    assert "Salary report: 2 picks" in report
    assert "Verdict by round" in report
