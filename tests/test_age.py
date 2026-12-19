"""Offline tests for step 12 (age at the draft). Fake downloader, made-up players."""

import pandas as pd
import pytest

from nba_draft.age import add_ages, age_at_draft, download_birthdates, read_birthdates


def test_age_is_measured_to_june_25_of_the_draft_year():
    age = age_at_draft(pd.Series(["2000-06-25", "2001-01-01", ""]), pd.Series([2019, 2020, 2020]))
    assert age.iloc[0] == pytest.approx(19.0, abs=0.01)
    assert age.iloc[1] == pytest.approx(19.48, abs=0.01)
    assert pd.isna(age.iloc[2])


def test_download_saves_each_player_and_skips_saved_ones(tmp_path):
    path = tmp_path / "birthdates.csv"
    calls = []

    def fetch(pid):
        calls.append(pid)
        if pid == 3:
            raise TimeoutError("slow")
        return {1: "1999-01-01", 2: ""}[pid]

    c = download_birthdates([1, 2, 3], path, fetch=fetch, sleep=lambda s: None, max_attempts=2)
    assert c == {"saved earlier": 0, "downloaded": 2, "failed": 1}
    saved = read_birthdates(path)
    assert dict(zip(saved["player_id"], saved["birthdate"])) == {1: "1999-01-01", 2: ""}
    calls.clear()
    download_birthdates([1, 2, 3], path, fetch=lambda pid: "2000-02-02", sleep=lambda s: None)
    assert read_birthdates(path).set_index("player_id").loc[3, "birthdate"] == "2000-02-02"


def test_young_for_class_compares_with_his_own_class():
    h = pd.DataFrame({"player_id": [1, 2, 3, 4], "draft_year": 2015, "class_year": [1, 1, 4, 4]})
    b = pd.DataFrame({"player_id": [1, 2, 3, 4],
                      "birthdate": ["1996-06-25", "1995-06-25", "1992-06-25", "1991-06-25"]})
    d = add_ages(h, b).set_index("player_id")
    assert d.loc[1, "young_for_class"] == pytest.approx(-0.5, abs=0.01)
    assert d.loc[4, "young_for_class"] == pytest.approx(0.5, abs=0.01)
