"""Offline tests for step 10 (barttorvik.com seasons, prospect score, board). Made-up data."""

import numpy as np
import pandas as pd
import pytest

from nba_draft.college import TABLE_COLUMNS, add_live_seasons
from nba_draft.prospects import (
    build_board, fit_ridge, nba_so_far, out_of_sample, predict, weights_table,
)
from nba_draft.torvik_live import (
    TORVIK_CSV_COLUMNS, download_live, looks_like_csv, parse_torvik_csv,
)


def torvik_line(pid, season, player="Cooper Test", **over):
    """One row of Torvik's headerless CSV, built from column names."""
    row = {c: "" for c in TORVIK_CSV_COLUMNS}
    row.update({"player": player, "team": "Duke", "conf": "ACC", "gp": "30", "min_per": "75",
                "usg": "27", "ts_per": "58.3", "ft_per": "0.81", "tpa": "150", "two_a": "300",
                "ast_per": "20", "to_per": "12", "yr": "Fr", "ht": "6-8", "year": str(season),
                "pid": str(pid), "rec_rank": "98.5", "bpm": "9.5", "obpm": "6", "dbpm": "3.5",
                "mp": "31.2", "role": "Wing F"})
    row.update({k: str(v) for k, v in over.items()})
    return ",".join(f'"{row[c]}"' if "," in row[c] else row[c] for c in TORVIK_CSV_COLUMNS)


def test_parse_puts_columns_in_our_layout_and_units():
    text = "\n".join([torvik_line(1, 2025), torvik_line(2, 2025, "Other Guy", ht="7-0")])
    t = parse_torvik_csv(text, 2025)
    assert list(t["torvik_id"]) == [1, 2]
    one = t.iloc[0]
    assert one["season"] == 2025 and one["inches"] == 80 and t.iloc[1]["inches"] == 84
    assert one["ts"] == 58.3 and one["ft_pct"] == 0.81 and one["three_a"] == 150
    assert one["ast"] == 20 and one["tov"] == 12 and one["pos"] == "Wing F" and one["exp"] == "Fr"
    assert set(TABLE_COLUMNS) <= set(t.columns)


def test_parse_stops_if_torvik_moves_his_columns():
    bad = "\n".join(torvik_line(i, 2025, ft_per="81") for i in range(5))   # FT% not 0-1
    with pytest.raises(ValueError, match="layout"):
        parse_torvik_csv(bad, 2025)
    with pytest.raises(ValueError, match="layout"):
        parse_torvik_csv(torvik_line(1, 2019), 2025)                        # wrong season


def test_download_rejects_web_pages_and_refreshes_current_season(tmp_path):
    assert not looks_like_csv("<html>Verifying your browser</html>")
    calls = []

    def fetch(url):
        calls.append(url)
        return "<html>check</html>" if "2026" in url else torvik_line(1, 2025)

    res = download_live([2025, 2026], raw_dir=tmp_path, fetch=fetch, sleep=lambda s: None,
                        max_attempts=2)
    assert res[2025].startswith("downloaded") and res[2026].startswith("FAILED")
    assert not (tmp_path / "torvik_2026.csv").exists()
    n = len(calls)
    download_live([2025], raw_dir=tmp_path, fetch=fetch, sleep=lambda s: None)
    assert len(calls) == n                                   # saved: not fetched again
    download_live([2025], raw_dir=tmp_path, fetch=fetch, sleep=lambda s: None, refresh_from=2025)
    assert len(calls) == n + 1                               # current season: fetched again


def test_live_seasons_never_replace_the_github_copy():
    old = pd.DataFrame({c: [np.nan] for c in TABLE_COLUMNS}).assign(torvik_id=1, season=2023, bpm=5.0)
    live = parse_torvik_csv("\n".join([torvik_line(1, 2023, bpm="9")]), 2023)
    new = parse_torvik_csv(torvik_line(1, 2024), 2024)
    both = add_live_seasons(old, pd.concat([live, new]))
    assert sorted(both["season"]) == [2023, 2024]
    assert both.loc[both["season"] == 2023, "bpm"].item() == 5.0


def history(n=120, seed=0):
    """Fake 2010-2020 picks where bpm drives the outcome and pick follows it."""
    rng = np.random.default_rng(seed)
    bpm = rng.normal(5, 3, n)
    outcome = bpm + rng.normal(0, 2, n)
    df = pd.DataFrame({"player_id": range(n), "player_name": [f"P{i}" for i in range(n)],
                       "draft_year": np.resize(np.arange(2010, 2021), n),
                       "bpm": bpm, "class_year": rng.integers(1, 5, n).astype(float),
                       "later_impact": outcome})
    df["later_impact_pctile"] = df["later_impact"].rank(pct=True)
    df["overall_pick"] = (-bpm + rng.normal(0, 1, n)).argsort().argsort() % 60 + 1
    return df


def test_ridge_finds_the_number_that_matters_and_penalty_shrinks_it():
    h = history()
    m = fit_ridge(h, ["bpm", "class_year"], penalty=1.0)
    w = weights_table(m).set_index("feature")["weight"]
    assert w["bpm"] > 0.15 and abs(w["class_year"]) < 0.05
    heavy = fit_ridge(h, ["bpm", "class_year"], penalty=1e6)
    assert abs(heavy["weights"]["bpm"]) < 0.01
    assert predict(m, h).corr(h["later_impact"]) > 0.6


def test_blank_numbers_get_the_training_median():
    h = history()
    m = fit_ridge(h, ["bpm"])
    one = pd.DataFrame({"bpm": [np.nan]})
    assert predict(m, one).iloc[0] == pytest.approx(predict(m, pd.DataFrame({"bpm": [h["bpm"].median()]})).iloc[0])


def test_out_of_sample_reports_both_directions():
    oos = out_of_sample(history(), ["bpm", "class_year"])
    assert list(oos["tested_on"]) == ["2016-2020", "2010-2015"]
    assert (oos["model_corr"] > 0.3).all()
    assert {"pick_order_corr", "blend_corr", "model_top5", "model_beyond_pick"} <= set(oos.columns)


def test_board_keeps_regulars_only_and_scores_0_to_100(monkeypatch):
    import nba_draft.prospects as pr
    monkeypatch.setattr(pr, "add_college_features", lambda df: df)   # fake rows have class_year already
    h = history()
    m = fit_ridge(h, ["bpm", "class_year"])
    college = pd.DataFrame({"season": 2027, "player": ["Star", "Bench", "Ok"], "team": "X",
                            "exp": "Fr", "bpm": [15.0, 20.0, 5.0], "class_year": 1.0,
                            "min_pct": [80.0, 10.0, 60.0], "g": [10, 10, 10], "rec": 90.0})
    b = build_board(m, h, college, 2027)
    assert list(b["player"]) == ["Star", "Ok"]               # Bench played 10% of minutes
    assert b["prospect_score"].between(0, 100).all() and b.loc[0, "prospect_score"] > 90
    assert b.loc[0, "comps"].count("#") == 3


def test_nba_so_far_counts_minutes_per_season_since_the_draft():
    recent = pd.DataFrame({"player_id": range(12), "draft_year": 2024,
                           "overall_pick": range(1, 13), "prospect_score": range(100, 88, -1)})
    seasons = pd.DataFrame({"player_id": list(range(12)) * 2,
                            "season": ["2024-25"] * 12 + ["2025-26"] * 12,
                            "min": [2000 - 100 * i for i in range(12)] * 2})
    r, s = nba_so_far(recent, seasons, 2025)
    assert r.loc[0, "nba_min_per_season"] == 2000 and s["n"] == 12
    assert s["score_corr"] == pytest.approx(1.0) and s["pick_corr"] == pytest.approx(1.0)


def test_recent_draftees_need_their_final_season_loaded():
    from nba_draft.prospects import score_recent_draftees
    h = history()
    m = fit_ridge(h, ["bpm", "class_year"])
    college = pd.DataFrame({"torvik_id": [1, 2], "season": [2023, 2023], "player": ["A Guy", "B Guy"],
                            "min_pct": 70.0, "torvik_pick": np.nan, "exp": "Fr", "conf": "ACC",
                            "ast": 10.0, "tov": 10.0, "three_a": 50.0, "two_a": 100.0,
                            "rim_a": 40.0, "bpm": [8.0, 6.0]})
    drafts = pd.DataFrame({"player_id": [10, 20], "player_name": ["A Guy", "B Guy"],
                           "draft_year": [2023, 2025], "overall_pick": [5, 30],
                           "organization_type": "College/University"})
    import nba_draft.prospects as pr
    r = score_recent_draftees(m, h, college.assign(class_year=1.0), drafts)
    assert list(r["player_name"]) == ["A Guy"]      # 2025 season isn't loaded: not scored
