"""Offline tests for the mispricing plan (steps A-E). Made-up players."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.mispricing import add_college_changes, honest_test, passes, slot_expectation


def test_slot_expectation_uses_nearby_picks_and_leaves_the_player_out():
    allp = pd.DataFrame({"player_id": [1, 2, 3, 4], "overall_pick": [10, 11, 12, 20],
                         "v": [0.9, 0.5, 0.3, 0.0]})
    e = slot_expectation(allp, allp, "v")
    assert e.iloc[0] == pytest.approx(0.4)          # picks 11 and 12, not himself, not 20
    assert np.isnan(e.iloc[3])                       # nobody else within 2 slots of 20


def test_college_change_is_final_minus_previous_season():
    df = pd.DataFrame({"torvik_id": [1, 2], "season": [2015, 2015], "bpm": [8.0, 5.0],
                       "ft_pct": 0.8, "three_pct": 0.35, "usg": 25.0, "min_pct": 70.0, "ts": 55.0})
    college = pd.concat([df, df.assign(season=2014, bpm=[3.0, np.nan]).iloc[:1]])
    out = add_college_changes(df, college).set_index("torvik_id")
    assert out.loc[1, "bpm_chg"] == 5.0 and out.loc[1, "has_prev_season"]
    assert np.isnan(out.loc[2, "bpm_chg"]) and not out.loc[2, "has_prev_season"]


def test_passes_needs_both_directions():
    ok = pd.DataFrame({"beyond_pick": [0.12, 0.15], "top10_vs_slot": [12.0, 4.0],
                       "bottom10_vs_slot": [-11.0, -12.0]})
    assert passes(ok) == "beyond-pick, bottom-10% flags"
    assert passes(ok.assign(beyond_pick=[0.12, 0.05])) == "bottom-10% flags"


def test_honest_test_finds_a_planted_signal():
    rng = np.random.default_rng(3)
    n = 400
    df = pd.DataFrame({"draft_year": np.resize(np.arange(2010, 2021), n),
                       "overall_pick": rng.integers(1, 61, n), "x": rng.normal(0, 1, n),
                       "noise": rng.normal(0, 1, n)})
    df["beat_slot"] = 0.15 * df["x"] + rng.normal(0, 0.1, n)
    df["later_impact"] = -df["overall_pick"] / 60 + df["beat_slot"]
    t = honest_test(df, ["x", "noise", "overall_pick"])
    assert "beyond-pick" in t.attrs["passed"] and (t["top10_vs_slot"] > 10).all()
    t0 = honest_test(df, ["noise"])
    assert t0.attrs["passed"] == ""


def _nba_seasons(player_ids, start=2021):
    """Two made-up NBA seasons per player, with every column early_profile reads."""
    from nba_draft.stats import PLAYER_SEASON_COLUMNS
    rows = []
    for i, pid in enumerate(player_ids):
        for k in range(2):
            r = {c: 1.0 for c in PLAYER_SEASON_COLUMNS}
            r.update({"player_id": pid, "season": f"{start + k}-{str(start + k + 1)[2:]}",
                      "team_id": 1, "age": 20.0 + k, "gp": 60, "min": 900.0 + 300 * i,
                      "pts": 400.0 + 100 * i, "fga": 350.0, "fta": 80.0, "ftm": 60.0,
                      "poss": 1800.0, "plus_minus": -20.0 + 10 * i, "pie": 0.08 + 0.01 * i})
            rows.append(r)
    return pd.DataFrame(rows)


def test_recent_picks_get_an_early_target_from_nba_numbers_not_college_ones():
    """The laptop path (step C with 2021-2024 picks), end to end on a tiny database.

    College rows carry columns named like NBA ones (mpg, ft_pct); the early
    score must come from the NBA seasons. This crashed with KeyError 'mpg'.
    """
    import sqlite3
    from nba_draft.db import init_db
    from nba_draft.mispricing import build_recent_training

    conn = sqlite3.connect(":memory:")
    init_db(conn)
    names = ["Al Wing", "Bo Guard", "Cy Big"]
    conn.executemany(
        "INSERT INTO college_player_seasons (torvik_id, season, player, team, conf, exp, g, "
        "min_pct, mpg, ft_pct, ts, bpm, ast, tov, three_a, two_a, rim_a, inches) "
        "VALUES (?, 2021, ?, 'State', 'ACC', 'So', 30, 70, 31.5, 0.8, 57, 6, 15, 10, 100, 200, 80, 79)",
        [(i + 1, n) for i, n in enumerate(names)])
    drafts = pd.DataFrame({"player_id": [10, 11, 12], "player_name": names, "draft_year": 2021,
                           "overall_pick": [5, 6, 7], "organization_type": "College/University"})
    rng = np.random.default_rng(0)
    hist = pd.DataFrame({"player_id": range(100, 160), "overall_pick": np.resize(np.arange(1, 61), 60),
                         "early_min": 1500.0, "mpg": rng.uniform(10, 30, 60),
                         "pie": rng.uniform(0.05, 0.13, 60), "ts_pct": rng.uniform(0.48, 0.6, 60),
                         "plus_minus_100": rng.normal(0, 5, 60), "ft_pct": rng.uniform(0.6, 0.9, 60)})
    hist["early_score"] = rng.uniform(0, 100, 60)
    hist["early_pct"] = hist["early_score"].rank(pct=True)

    out = build_recent_training(conn, hist, drafts, _nba_seasons([10, 11, 12]), 2025)
    assert list(out["player_id"]) == [10, 11, 12]
    assert out["early_beat_slot"].notna().all() and out["early_pct"].between(0, 1).all()
    assert (out["mpg"] == 31.5).all()                       # college minutes left untouched
    assert out.set_index("player_id")["early_pct"].is_monotonic_increasing   # better NBA numbers, higher
