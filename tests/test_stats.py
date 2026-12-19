"""Offline tests for step 4: production stats.

Made-up players and made-up stats.nba.com tables, so the tests run in about
a second with no internet. The fake tables use the same column names the
real LeagueDashPlayerStats endpoint sends.
"""

import pandas as pd
import pytest

from nba_draft.db import connect, init_db
from nba_draft.stats import (
    apply_verdict_fixes, build_player_seasons, build_rookie_production, build_stats_tables,
    download_stats, read_raw_stats, rookie_windows, season_from_start, seasons_between,
    settle_data_gaps, true_shooting,
)
from nba_draft.stats_checks import build_stats_report


def fake_base(rows):
    """rows: list of dicts with player_id, gp, min, pts, fga, fta (+ optional extras)."""
    out = []
    for r in rows:
        fga, fta = r.get("fga", 100), r.get("fta", 20)
        out.append({
            "PLAYER_ID": r["player_id"], "PLAYER_NAME": f"P{r['player_id']}",
            "TEAM_ID": 1610612737, "TEAM_ABBREVIATION": r.get("team", "AAA"), "AGE": 22.0,
            "GP": r.get("gp", 50), "MIN": r.get("min", 1000.0),
            "FGM": fga // 2, "FGA": fga, "FG3M": 10, "FG3A": 30, "FTM": fta * 3 // 4, "FTA": fta,
            "OREB": 10, "DREB": 40, "REB": 50, "AST": r.get("ast", 30), "STL": 10, "BLK": 5,
            "TOV": 15, "PF": 40, "PTS": r.get("pts", 400), "PLUS_MINUS": r.get("pm", 0),
        })
    return pd.DataFrame(out)


def fake_advanced(base: pd.DataFrame, pie=0.10):
    """The advanced table for the same players, with the NBA's own TS% (rounded like the NBA does)."""
    ts = (base["PTS"] / (2 * (base["FGA"] + 0.44 * base["FTA"]))).round(3)
    return pd.DataFrame({
        "PLAYER_ID": base["PLAYER_ID"], "USG_PCT": 0.20, "AST_PCT": 0.10, "REB_PCT": 0.08,
        "OREB_PCT": 0.03, "DREB_PCT": 0.12, "TM_TOV_PCT": 11.0, "OFF_RATING": 110.0,
        "DEF_RATING": 108.0, "NET_RATING": 2.0, "PACE": 99.0, "POSS": 2000, "PIE": pie,
        "TS_PCT": ts,
    })


def season_tables(rows, pie=0.10):
    base = fake_base(rows)
    return {"base": base, "advanced": fake_advanced(base, pie)}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def test_season_helpers():
    assert season_from_start(2015) == "2015-16"
    assert season_from_start(1999) == "1999-00"
    assert seasons_between("2015-16", "2017-18") == ["2015-16", "2016-17", "2017-18"]


def test_true_shooting():
    # 20 points on 10 shots and 0 free throws = 1 point per shot = 50% TS
    assert true_shooting(20, 10, 0) == pytest.approx(1.0)
    # Stephen Curry 2015-16: 2375 pts, 1598 FGA, 400 FTA -> .669
    assert true_shooting(2375, 1598, 400) == pytest.approx(0.669, abs=0.001)
    assert true_shooting(0, 0, 0) is None


# ---------------------------------------------------------------------------
# Download: cached, restartable, retries
# ---------------------------------------------------------------------------

def test_download_skips_saved_files_and_retries(tmp_path):
    calls, fails = [], {"2011-12 base": 1}    # this one fails once, then works

    def fake_fetch(season, measure):
        key = f"{season} {measure}"
        calls.append(key)
        if fails.get(key):
            fails[key] -= 1
            raise TimeoutError("slow site")
        return season_tables([{"player_id": 1}])[measure]

    seasons = ["2010-11", "2011-12"]
    out = download_stats(seasons, tmp_path, fetch=fake_fetch, sleep=lambda s: None)
    assert out["2011-12 base"].startswith("downloaded")
    assert calls.count("2011-12 base") == 2          # retried once
    assert len(list(tmp_path.glob("*.csv"))) == 4    # 2 seasons x base + advanced

    calls.clear()
    download_stats(seasons, tmp_path, fetch=fake_fetch, sleep=lambda s: None)
    assert calls == []                               # second run: nothing downloaded
    assert set(read_raw_stats(tmp_path, seasons)) == set(seasons)


def test_failed_download_does_not_stop_the_rest(tmp_path):
    def fake_fetch(season, measure):
        if season == "2010-11":
            raise ConnectionError("blocked")
        return season_tables([{"player_id": 1}])[measure]

    out = download_stats(["2010-11", "2011-12"], tmp_path, fetch=fake_fetch, sleep=lambda s: None)
    assert out["2010-11 base"].startswith("FAILED")
    assert out["2011-12 advanced"].startswith("downloaded")
    # A season with a missing file isn't used at all.
    assert set(read_raw_stats(tmp_path, ["2010-11", "2011-12"])) == {"2011-12"}


# ---------------------------------------------------------------------------
# player_seasons and rookie_production
# ---------------------------------------------------------------------------

def test_player_seasons_keeps_only_our_players_and_computes_ts():
    raw = {"2015-16": season_tables([{"player_id": 1, "pts": 500, "fga": 400, "fta": 100},
                                     {"player_id": 999}])}      # 999 isn't one of our picks
    df = build_player_seasons(raw, {1})
    assert list(df["player_id"]) == [1]
    row = df.iloc[0]
    assert row["ts_pct"] == pytest.approx(500 / (2 * (400 + 44)), abs=1e-4)
    assert row["ts_pct"] == pytest.approx(row["nba_ts_pct"], abs=0.001)
    assert row["pie"] == 0.10 and row["season"] == "2015-16"


def test_rookie_window_from_salary_or_draft():
    picks = pd.DataFrame({"player_id": [1, 2], "draft_year": [2015, 2016]})
    verdicts = pd.DataFrame({"player_id": [1], "rookie_first_season": ["2017-18"],   # stashed abroad 2 years
                             "rookie_last_season": ["2020-21"]})
    w = rookie_windows(picks, verdicts).set_index("player_id")
    assert tuple(w.loc[1]) == ("2017-18", "2020-21", "salary")
    assert tuple(w.loc[2]) == ("2016-17", "2019-20", "draft")   # no salary: 4 seasons after the draft


def test_rookie_production_sums_window_and_weights_by_minutes():
    seasons = pd.concat([
        build_player_seasons({"2015-16": season_tables([{"player_id": 1, "min": 100.0, "gp": 10, "pts": 50}],
                                                       pie=0.30)}, {1}),
        build_player_seasons({"2016-17": season_tables([{"player_id": 1, "min": 1900.0, "gp": 70, "pts": 950}],
                                                       pie=0.10)}, {1}),
        # outside the window: must not count
        build_player_seasons({"2019-20": season_tables([{"player_id": 1, "min": 3000.0, "pts": 2000}])}, {1}),
    ])
    windows = pd.DataFrame({"player_id": [1, 2], "window_first": ["2015-16", "2015-16"],
                            "window_last": ["2018-19", "2018-19"], "window_source": ["salary", "draft"]})
    prod = build_rookie_production(windows, seasons).set_index("player_id")
    p = prod.loc[1]
    assert p["gp"] == 80 and p["min"] == 2000 and p["pts"] == 1000 and p["seasons_played"] == 2
    assert p["pts_per36"] == pytest.approx(18.0)
    assert p["mpg"] == pytest.approx(25.0)
    # (0.30 x 100 + 0.10 x 1900) / 2000 = 0.11: the short hot stretch barely moves it
    assert p["pie"] == pytest.approx(0.11)
    # Player 2 never played: still has a row, with zeros
    assert prod.loc[2, "gp"] == 0 and prod.loc[2, "seasons_played"] == 0


# ---------------------------------------------------------------------------
# Settling data_gap verdicts
# ---------------------------------------------------------------------------

def test_settle_data_gaps():
    gaps = pd.DataFrame({"player_id": [1, 2, 3], "rookie_last_season": ["2023-24", "2023-24", "2024-25"]})
    seasons = pd.DataFrame({"player_id": [1], "season": ["2024-25"], "gp": [12], "team_abbreviation": ["AAA"]})
    loaded = {"2023-24", "2024-25", "2025-26"}
    fixes = settle_data_gaps(gaps, seasons, loaded).set_index("player_id")
    assert fixes.loc[1, "verdict_after"] == "played_pay_unknown"
    assert fixes.loc[1, "next_season"] == "2024-25"
    assert fixes.loc[2, "verdict_after"] == "out_of_league"
    assert 3 not in fixes.index     # would need 2026-27, which we don't have: stays data_gap


# ---------------------------------------------------------------------------
# The whole thing, on a tiny database
# ---------------------------------------------------------------------------

@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "test.db")
    init_db(c)
    c.executemany("INSERT INTO players VALUES (?, ?)", [(1, "Ann Able"), (2, "Bob Baker"), (3, "Cy Cole")])
    c.executemany(
        "INSERT INTO draft_picks (draft_year, overall_pick, round_number, round_pick, player_id)"
        " VALUES (?, ?, ?, ?, ?)",
        [(2020, 1, 1, 1, 1), (2020, 2, 1, 2, 2), (2020, 31, 2, 1, 3)])
    # Step 3's results: Ann and Bob are data_gap (rookie deals end 2023-24,
    # and the salary source has no 2024-25). Cy was never paid.
    c.executemany("INSERT INTO second_contracts (player_id, verdict, rookie_first_season, rookie_last_season)"
                  " VALUES (?, ?, ?, ?)",
                  [(1, "data_gap", "2020-21", "2023-24"), (2, "data_gap", "2020-21", "2023-24"),
                   (3, "never_paid", None, None)])
    c.commit()
    yield c
    c.close()


def test_build_tables_fixes_verdicts_and_report(conn):
    raw = {}
    for start in range(2020, 2026):
        rows = [{"player_id": 2, "min": 1500.0}] if start < 2024 else []   # Bob stops after his rookie deal
        rows.append({"player_id": 1, "min": 2000.0})                       # Ann plays every season
        raw[season_from_start(start)] = season_tables(rows)

    build_stats_tables(conn, raw)
    assert conn.execute("SELECT COUNT(*) FROM rookie_production").fetchone()[0] == 3
    assert conn.execute("SELECT gp FROM rookie_production WHERE player_id = 3").fetchone()[0] == 0
    verdicts = dict(conn.execute("SELECT player_id, verdict FROM second_contracts"))
    assert verdicts == {1: "played_pay_unknown", 2: "out_of_league", 3: "never_paid"}

    # Running again gives the same answer, not duplicates or lost fixes.
    build_stats_tables(conn, raw)
    assert dict(conn.execute("SELECT player_id, verdict FROM second_contracts")) == verdicts
    assert conn.execute("SELECT COUNT(*) FROM verdict_fixes").fetchone()[0] == 2

    # A real salary found later wins over our fix.
    conn.execute("UPDATE second_contracts SET verdict = 'rotation' WHERE player_id = 1")
    apply_verdict_fixes(conn)
    assert conn.execute("SELECT verdict FROM second_contracts WHERE player_id = 1").fetchone()[0] == "rotation"

    report, _ = build_stats_report(conn)
    assert "Stats report:" in report
    assert "Our TS% matches the NBA's" in report
    assert "data_gap' verdicts settled" in report
