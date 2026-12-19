"""Offline tests for step 5: baselines and grades.

Made-up players with made-up numbers, one test per rule, so each rule in
docs/steps/05-grades.md has a test that would fail if it broke.
"""

import pandas as pd
import pytest

from nba_draft.db import connect, init_db
from nba_draft.grade_checks import build_grades_report
from nba_draft.grades import (
    add_market_and_value, add_production_score, build_baselines, build_grade_tables,
    comparison_band, grade_picks, letter, share_beaten, share_below,
)


def player(pid, pick, minutes=0.0, pie=None, ts=None, verdict="out_of_league",
           cap_share=0.08, year=2015, seasons=4):
    """One row shaped like load_grade_inputs() returns."""
    return {
        "player_id": pid, "draft_year": year, "overall_pick": pick, "player_name": f"P{pid}",
        "window_first": f"{year}-{str(year + 1)[-2:]}",
        "window_last": f"{year + seasons - 1}-{str(year + seasons)[-2:]}",
        "min": minutes, "pie": pie, "ts_pct": ts, "verdict": verdict,
        "rookie_cap_share": cap_share,
    }


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def test_comparison_band_is_centred_and_slides_at_the_edges():
    assert comparison_band(12) == (10, 14)
    assert comparison_band(1) == (1, 5)      # can't go below #1: slides up
    assert comparison_band(2) == (1, 5)
    assert comparison_band(60) == (56, 60)   # can't go past #60: slides down
    assert comparison_band(3, last_pick=4) == (1, 4)   # tiny draft: band shrinks to fit


def test_share_beaten_counts_ties_as_half():
    group = pd.Series([1, 2, 3, 3])
    assert share_beaten(4, group) == 100.0
    assert share_beaten(0, group) == 0.0
    assert share_beaten(3, group) == 75.0     # beats 1 and 2, ties two 3s -> (2 + 1) / 4
    assert share_beaten(None, group) is None
    assert share_beaten(2, pd.Series([], dtype=float)) is None


def test_letter_grades():
    assert [letter(p) for p in (100, 80, 79.9, 60, 40, 20, 19.9, 0)] == \
        ["A", "A", "B", "B", "C", "D", "F", "F"]
    assert letter(None) is None


def test_share_below_gives_blanks_and_ties_at_the_bottom_zero():
    s = share_below(pd.Series([0.0, 0.0, 10.0, 20.0, None]))
    assert list(s) == [0.0, 0.0, pytest.approx(2 / 3), 1.0, 0.0]


# ---------------------------------------------------------------------------
# Production score
# ---------------------------------------------------------------------------

def test_rates_only_count_with_500_minutes():
    df = add_production_score(pd.DataFrame([
        player(1, 1, minutes=499, pie=0.20, ts=0.70),
        player(2, 2, minutes=500, pie=0.08, ts=0.50),
    ]))
    assert df["pie_used"].isna().iloc[0] and df["ts_used"].isna().iloc[0]
    assert df["pie_used"].iloc[1] == 0.08
    assert df["impact_minutes"].iloc[0] == 0    # under 500 minutes: no impact minutes either


def test_minutes_are_per_season_so_short_deals_are_not_marked_down():
    """A 2-season second-round deal with 1,500 a season = a 4-season deal with 1,500 a season."""
    df = add_production_score(pd.DataFrame([
        player(1, 35, minutes=3000, pie=0.10, ts=0.55, seasons=2),
        player(2, 15, minutes=6000, pie=0.10, ts=0.55, seasons=4),
    ]))
    assert list(df["min_per_season"]) == [1500.0, 1500.0]
    assert df["production_score"].iloc[0] == df["production_score"].iloc[1]


def test_production_score_weights():
    """Best at everything -> 100; never played -> 0; best minutes only -> 40."""
    df = add_production_score(pd.DataFrame([
        player(1, 1, minutes=8000, pie=0.15, ts=0.60),
        player(2, 2, minutes=0),
        player(3, 3, minutes=600, pie=0.05, ts=0.45),
    ]))
    assert list(df["production_score"]) == [100.0, 0.0, pytest.approx(20.0)]


def test_impact_minutes_scale_with_pie():
    df = add_production_score(pd.DataFrame([player(1, 1, minutes=1000, pie=0.15, ts=0.5),
                                            player(2, 2, minutes=1000, pie=-0.02, ts=0.4)]))
    assert list(df["impact_minutes"]) == [1500.0, 0.0]   # negative PIE counts as 0


# ---------------------------------------------------------------------------
# Market and value
# ---------------------------------------------------------------------------

def test_market_ladder_and_unknown_verdicts():
    df = add_market_and_value(add_production_score(pd.DataFrame([
        player(1, 1, verdict="max"), player(2, 2, verdict="never_paid", cap_share=None),
        player(3, 3, verdict="played_pay_unknown"), player(4, 4, verdict="too_early"),
    ])))
    assert df["market_rung"].iloc[0] == 4 and df["market_rung"].iloc[1] == 0
    assert df["market_rung"].iloc[2:].isna().all()


def test_cost_floor_and_never_paid_has_no_value():
    df = add_market_and_value(add_production_score(pd.DataFrame([
        player(1, 50, minutes=1000, pie=0.10, ts=0.5, cap_share=0.002, seasons=2),  # two-way pay
        player(2, 51, minutes=1000, pie=0.10, ts=0.5, cap_share=None),               # never paid
    ])))
    assert df["rookie_cap_pct"].iloc[0] == 0.2
    assert df["cost_cap_pct"].iloc[0] == 2.0          # floor: 1% x 2 seasons
    assert df["value_per_cap"].iloc[0] == 500.0       # 1,000 impact minutes / 2
    assert pd.isna(df["value_per_cap"].iloc[1])


# ---------------------------------------------------------------------------
# Grading against the band
# ---------------------------------------------------------------------------

def draft_of(n_years=3, n_picks=10, **overrides):
    """Several drafts where production falls steadily with the pick."""
    rows = []
    pid = 0
    for year in range(2010, 2010 + n_years):
        for pick in range(1, n_picks + 1):
            pid += 1
            rows.append(player(pid, pick, minutes=3000 - 250 * pick + year, pie=0.12 - 0.003 * pick,
                               ts=0.55, verdict="rotation", year=year))
    return pd.DataFrame(rows)


def test_a_player_is_compared_with_his_band_not_himself():
    df = draft_of()
    graded = grade_picks(df)
    p = graded[(graded["draft_year"] == 2012) & (graded["overall_pick"] == 10)].iloc[0]
    assert (p["band_first"], p["band_last"]) == (6, 10)
    # Group = picks 6-10 in 3 drafts minus himself = 14 players. Every pick 6-9
    # out-produces him (12), and 2 of the other #10s have fewer minutes.
    assert p["production_pct"] == pytest.approx(100 * 2 / 14, abs=0.1)


def test_late_pick_who_produces_like_a_top_pick_grades_A():
    df = draft_of()
    df.loc[(df["draft_year"] == 2011) & (df["overall_pick"] == 10), ["min", "pie"]] = [3000, 0.12]
    graded = grade_picks(df)
    p = graded[(graded["draft_year"] == 2011) & (graded["overall_pick"] == 10)].iloc[0]
    assert p["production_grade"] == "A"


def test_same_deal_grades_better_from_a_later_pick():
    df = draft_of()
    df["verdict"] = ["max" if pk <= 5 else "minimum" for pk in df["overall_pick"]]
    df.loc[df["player_id"] == 1, "verdict"] = "rotation"     # 2010 #1
    df.loc[df["player_id"] == 10, "verdict"] = "rotation"    # 2010 #10
    graded = grade_picks(df).set_index("player_id")
    assert graded.at[10, "market_pct"] > graded.at[1, "market_pct"]


def test_market_vs_production_flags():
    df = draft_of()
    # 2010 #1 (top producer in his band) got only a minimum deal while the
    # rest of picks 1-5 got starter deals -> paid less than he produced.
    df.loc[df["overall_pick"].between(1, 5), "verdict"] = "starter"
    df.loc[df["player_id"] == 1, "verdict"] = "minimum"
    # 2010 #10 (bottom producer in his band) got a max -> paid more than he produced.
    df.loc[df["player_id"] == 10, "verdict"] = "max"
    graded = grade_picks(df).set_index("player_id")
    assert graded.at[1, "market_vs_production"] == "paid_less_than_produced"
    assert graded.at[10, "market_vs_production"] == "paid_more_than_produced"
    assert graded.at[2, "market_vs_production"] == "agrees"


def test_flags_need_real_production_or_real_money():
    """A pick-10 who barely played but beat his (even worse) band isn't a market miss,
    and a minimum deal is never 'paid more than he produced'."""
    df = draft_of()
    df["verdict"] = "rotation"
    df.loc[df["overall_pick"] >= 6, ["min", "pie", "ts_pct"]] = [0, None, None]
    df.loc[df["player_id"] == 10, ["min", "pie", "ts_pct"]] = [100, None, None]  # 25 min/season
    df.loc[df["player_id"] == 10, "verdict"] = "out_of_league"
    df.loc[df["player_id"] == 9, "verdict"] = "minimum"
    graded = grade_picks(df).set_index("player_id")
    assert graded.at[10, "production_grade"] == "A"            # beat his band...
    assert graded.at[10, "market_vs_production"] == "agrees"   # ...but too little to flag
    assert graded.at[9, "market_vs_production"] == "agrees"    # minimum deal: never 'paid more'


def test_baselines_one_row_per_pick():
    b = build_baselines(grade_picks(draft_of()))
    assert list(b["overall_pick"]) == list(range(1, 11))
    assert (b["players"] == 15).all()                 # 5 slots x 3 drafts
    assert b["median_production"].iloc[0] > b["median_production"].iloc[-1]
    assert b["pct_second_deal"].iloc[0] == 100.0      # all 'rotation'


# ---------------------------------------------------------------------------
# The whole thing on a database
# ---------------------------------------------------------------------------

def test_build_grade_tables_on_a_database(tmp_path):
    conn = connect(tmp_path / "test.db")
    init_db(conn)
    df = draft_of(n_years=2, n_picks=60)
    for r in df.itertuples():
        conn.execute("INSERT INTO players VALUES (?, ?)", (r.player_id, r.player_name))
        conn.execute("INSERT INTO draft_picks (draft_year, overall_pick, round_number, round_pick,"
                     " player_id) VALUES (?, ?, ?, ?, ?)",
                     (r.draft_year, r.overall_pick, 1 if r.overall_pick <= 30 else 2,
                      (r.overall_pick - 1) % 30 + 1, r.player_id))
        conn.execute("INSERT INTO rookie_production (player_id, window_first, window_last,"
                     " window_source, seasons_played, min, pie, ts_pct)"
                     " VALUES (?, ?, ?, 'salary', 4, ?, ?, ?)",
                     (r.player_id, r.window_first, r.window_last, max(r.min, 0), r.pie, r.ts_pct))
        conn.execute("INSERT INTO second_contracts (player_id, verdict) VALUES (?, ?)",
                     (r.player_id, r.verdict))
        conn.execute("INSERT INTO rookie_contracts (player_id, season, season_number, salary_usd,"
                     " cap_share) VALUES (?, ?, 1, 1000000, 0.02)", (r.player_id, r.window_first))
    conn.commit()

    build_grade_tables(conn)
    build_grade_tables(conn)   # running twice replaces, never doubles up
    assert conn.execute("SELECT COUNT(*) FROM rookie_grades").fetchone()[0] == 120
    assert conn.execute("SELECT COUNT(*) FROM pick_baselines").fetchone()[0] == 60
    report, _ = build_grades_report(conn)
    assert "[PASS] Every pick has a production grade" in report
