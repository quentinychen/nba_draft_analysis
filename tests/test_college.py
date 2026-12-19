"""Offline tests for step 8 (college stats). Made-up players, one test per rule."""

import pandas as pd

from nba_draft.college import (
    add_college_features, build_college_table, download_college, match_college_picks, name_key,
)


def adv(tid, season, player, pick=None, minutes=60.0, **extra):
    row = {"id": float(tid), "year": float(season), "player": player, "team": "State", "conf": "ACC",
           "pos": "Wing F", "exp": "So", "g": 30.0, "min": minutes, "bpm": 5.0, "dbpm": 2.0,
           "ast": 15.0, "to": 10.0, "pick": pick}
    row.update(extra)
    return row


def college(rows):
    return build_college_table({"advanced": {2015: pd.DataFrame(rows)}, "box": {}, "shooting": {}})


PICKS = pd.DataFrame([
    {"player_id": 1, "player_name": "Kelly Oubre Jr.", "draft_year": 2015, "overall_pick": 15},
    {"player_id": 2, "player_name": "Chris Johnson", "draft_year": 2015, "overall_pick": 40},
    {"player_id": 3, "player_name": "Bam Adebayo", "draft_year": 2015, "overall_pick": 14},
    {"player_id": 4, "player_name": "Nobody Here", "draft_year": 2015, "overall_pick": 50},
])


def test_name_key_drops_accents_punctuation_and_suffixes():
    assert name_key("Kelly Oubre Jr.") == name_key("Kelly Oubre") == "kelly oubre"
    assert name_key("Nikola Jokić") == "nikola jokic"
    assert name_key("Devonte' Graham") == "devonte graham"
    assert name_key("Wade Baldwin IV") == "wade baldwin"


def test_three_files_are_joined_on_player_and_season():
    raw = {"advanced": {2015: pd.DataFrame([adv(10, 2015, "A")])},
           "box": {2015: pd.DataFrame([{"id": 10.0, "year": 2015.0, "inches": 79.0, "mpg": 30.0}])},
           "shooting": {2015: pd.DataFrame([{"id": 10.0, "year": 2015.0, "ts": 58.0, "ft_pct": 0.8}])}}
    t = build_college_table(raw)
    assert len(t) == 1 and t.loc[0, "inches"] == 79.0 and t.loc[0, "ts"] == 58.0
    assert t.loc[0, "tov"] == 10.0          # Torvik's 'to' is renamed


def test_match_by_name_prefers_same_pick_then_minutes_and_uses_aliases():
    c = college([
        adv(10, 2015, "Kelly Oubre", pick=15),
        adv(20, 2015, "Chris Johnson", minutes=20.0),          # two Chris Johnsons:
        adv(21, 2015, "Chris Johnson", minutes=80.0, pick=40),  # this one has our pick
        adv(30, 2015, "Edrice Adebayo", pick=14),
    ])
    m = match_college_picks(PICKS, c, aliases=pd.DataFrame({"torvik_id": [30], "player_id": [3]}))
    got = m.set_index("player_id")
    assert got.loc[1, "torvik_id"] == 10 and got.loc[1, "matched_by"] == "name"
    assert got.loc[2, "torvik_id"] == 21
    assert got.loc[3, "torvik_id"] == 30 and got.loc[3, "matched_by"] == "alias"
    assert 4 not in got.index


def test_only_seasons_up_to_the_draft_and_within_five_years_count():
    c = build_college_table({"advanced": {
        2009: pd.DataFrame([adv(10, 2009, "Kelly Oubre")]),     # 6 years before: too old
        2014: pd.DataFrame([adv(10, 2014, "Kelly Oubre")]),
        2016: pd.DataFrame([adv(10, 2016, "Kelly Oubre")]),     # after the draft: ignored
    }, "box": {}, "shooting": {}})
    m = match_college_picks(PICKS, c).set_index("player_id")
    assert m.loc[1, "final_season"] == 2014 and m.loc[1, "college_seasons"] == 1


def test_features_class_year_conference_and_ratios():
    df = add_college_features(pd.DataFrame({
        "exp": ["Fr", "Sr"], "conf": ["SEC", "WCC"], "three_a": [50, 0], "two_a": [150, 0],
        "ast": [20.0, 10.0], "tov": [10.0, 0.0]}))
    assert list(df["class_year"]) == [1, 4]
    assert list(df["major_conf"]) == [1, 0]
    assert df.loc[0, "three_rate"] == 0.25 and pd.isna(df.loc[1, "three_rate"])
    assert df.loc[0, "ast_tov"] == 2.0 and pd.isna(df.loc[1, "ast_tov"])


def test_download_skips_saved_files_and_reports_failures(tmp_path):
    (tmp_path / "advanced_2015.parquet").write_bytes(b"x")

    def fetch(url):
        if "shooting" in url:
            raise TimeoutError("down")
        return b"data"

    out = download_college([2015], raw_dir=tmp_path, fetch=fetch, max_attempts=2, sleep=lambda s: None)
    assert out["advanced 2015"] == "saved earlier"
    assert out["box 2015"].startswith("downloaded") and (tmp_path / "box_2015.parquet").exists()
    assert out["shooting 2015"].startswith("FAILED")
