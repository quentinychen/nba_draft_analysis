"""Offline tests for step 9 (steal-and-bust watch). Made-up players, one test per rule."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.watch import (
    closest_comps, load_watch_drafts, out_of_sample_check, percentile_against,
    score_against_history, zone,
)

PARTS = ["mpg", "pie", "ts_pct", "plus_minus_100", "ft_pct"]


def history(n=11):
    """n qualified historical players whose five numbers are 0, 1, ..., n-1."""
    df = pd.DataFrame({p: np.arange(n, dtype=float) for p in PARTS})
    df["early_min"] = 1000
    df["player_name"] = [f"H{i}" for i in range(n)]
    df["overall_pick"] = 10
    df["draft_year"] = 2015
    return df


def test_percentile_against_history_counts_ties_half_and_keeps_blanks():
    h = pd.Series([1.0, 2.0, 3.0, 4.0])
    got = percentile_against(h, pd.Series([0.0, 2.0, 5.0, np.nan]))
    assert got.iloc[0] == 0 and got.iloc[1] == pytest.approx(1.5 / 4) and got.iloc[2] == 1
    assert np.isnan(got.iloc[3])


def test_score_is_ranked_against_history_not_the_new_class():
    cur = pd.DataFrame({p: [10.0, 0.0, 5.0] for p in PARTS})
    cur["early_min"] = [1000, 1000, 400]
    out = score_against_history(history(), cur)
    assert out.loc[0, "early_score"] == pytest.approx(100 * 10.5 / 11)   # tops history
    assert out.loc[1, "early_score"] == pytest.approx(100 * 0.5 / 11)
    assert np.isnan(out.loc[2, "early_score"])                           # under 500 minutes


def test_closest_comps_and_limiting_to_benchmarks():
    h = history()
    me = pd.Series({p: 7.0 for p in PARTS})
    assert closest_comps(h, me, n=1).iloc[0]["player_name"] == "H7"
    only = h["player_name"].isin(["H1", "H9"])
    assert closest_comps(h, me, n=1, among=only).iloc[0]["player_name"] == "H9"


def test_zones():
    assert zone(20, 3) == "bust warning"
    assert zone(20, 40) == "struggling"
    assert zone(80, 25) == "steal watch"
    assert zone(80, 5) == "living up to it"
    assert zone(50, 5) == "in between"
    assert zone(float("nan"), 5) == "not enough minutes yet"


def test_drafts_read_from_saved_csv_and_download_only_missing(tmp_path):
    pd.DataFrame({"player_id": [1], "player_name": ["Saved"], "draft_year": [2021],
                  "overall_pick": [1]}).to_csv(tmp_path / "draft_2021.csv", index=False)
    calls = []

    def fake_fetch(year):
        calls.append(year)
        return pd.DataFrame({"player_id": [2], "player_name": ["New"], "draft_year": [year],
                             "overall_pick": [1]})

    out = load_watch_drafts([2021, 2022], raw_dir=tmp_path, fetch=fake_fetch, sleep=lambda s: None)
    assert calls == [2022] and list(out["player_name"]) == ["Saved", "New"]
    assert (tmp_path / "draft_2022.csv").exists()


def test_out_of_sample_counts_only_seasons_3_and_later():
    watch = pd.DataFrame({"player_id": range(12), "draft_year": 2021,
                          "early_score": np.linspace(10, 90, 12)})
    # 2021 draft: year 3 = 2023-24. Through 2025-26 that's 3 seasons since.
    rows = [{"player_id": i, "season": s, "min": 100.0 * i}
            for i in range(12) for s in ["2022-23", "2023-24", "2024-25", "2025-26"]]
    table, rho, n = out_of_sample_check(watch, pd.DataFrame(rows), last_season_start=2025)
    assert n == 12 and rho == pytest.approx(1.0)
    assert table.set_index("player_id").loc[3, "later_min_per_season"] == pytest.approx(300.0)
