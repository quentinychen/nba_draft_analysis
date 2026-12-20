"""Offline tests for new-data step 0 (where picks came from)."""

import pandas as pd

from nba_draft.routes import add_routes, coverage_estimates, country_of, route_of

FIXES = {"KK Mega Vizura": "Serbia"}


def test_country_comes_from_brackets_or_hand_fixes():
    assert country_of("KK Mega Leks (Serbia)", FIXES) == "Serbia"
    assert country_of("KK Mega Vizura", FIXES) == "Serbia"
    assert country_of("Somewhere", FIXES) is None


def test_routes():
    assert route_of("Kentucky", "College/University", FIXES) == ("college", "NCAA")
    assert route_of("Tulsa 66ers (D-League)", "Other Team/Club", FIXES)[0] == "G League"
    assert route_of("KK Mega Leks (Serbia)", "Other Team/Club", FIXES) == (
        "international", "ABA League (Adriatic)")
    assert route_of("IMG Academy", "High School", FIXES)[0] == "prep / no team"
    assert route_of("", "", FIXES)[0] == "prep / no team"


def test_coverage_gate():
    picks = pd.DataFrame({
        "organization": ["Duke"] * 3 + ["Cholet Basket (France)", "Illawarra (Australia)"],
        "organization_type": ["College/University"] * 3 + ["Other Team/Club"] * 2,
        "draft_year": [2015, 2015, 2015, 2013, 2020], "overall_pick": [1, 2, 3, 27, 3],
        "early_score": [50.0, None, 60.0, 70.0, 40.0],
    })
    t = coverage_estimates(add_routes(picks, FIXES)).set_index("source")
    assert t.loc["EuroLeague / EuroCup API", "picks_covered"] == 1
    assert t.loc["NBL Australia (box scores from 2015-16)", "picks_covered"] == 1
    assert t.loc["NBA defense tracking / on-off", "picks_covered"] == 4
    assert (t["passes_gate"] == "exploratory only").all()
