"""New-data plan, step 0: where did the picks who skipped college come from?

Before collecting international, G League or Australian stats (plan 6,
docs/analysis/06-new-data-plan.md), count how many 2010-2020 picks each
source could cover. With about 60 players per half, a source covering fewer
than ~100 picks can't pass our test (D69), so this count decides what is
worth building.

Everything comes from our own draft_picks table: its `organization` column
names the club, usually with the country in brackets, e.g.
"KK Mega Leks (Serbia)". A few clubs have no country; reference/
club_countries.csv fills those in by hand.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

from nba_draft.config import REFERENCE_DIR

CLUB_COUNTRIES_PATH = REFERENCE_DIR / "club_countries.csv"

# Which league a country's clubs mostly play in. Clubs from the former
# Yugoslavia share one league, the ABA (Adriatic) League, where Jokić played.
LEAGUE_BY_COUNTRY = {
    "Serbia": "ABA League (Adriatic)", "Croatia": "ABA League (Adriatic)",
    "Slovenia": "ABA League (Adriatic)",
    "Spain": "Spain (ACB)", "France": "France (LNB)", "Germany": "Germany (BBL)",
    "Lithuania": "Lithuania (LKL)", "Greece": "Greece", "Turkey": "Turkey",
    "Israel": "Israel", "Italy": "Italy", "Russia": "Russia (VTB)",
    "Latvia": "other Europe", "Hungary": "other Europe",
    "Australia": "Australia / NZ (NBL)", "New Zealand": "Australia / NZ (NBL)",
    "China": "China (CBA)", "Japan": "other Asia", "Qatar": "other Asia",
    "Brazil": "South America", "Argentina": "South America",
}
EUROPE_LEAGUES = {"ABA League (Adriatic)", "Spain (ACB)", "France (LNB)", "Germany (BBL)",
                  "Lithuania (LKL)", "Greece", "Turkey", "Israel", "Italy", "Russia (VTB)",
                  "other Europe"}
G_LEAGUE_WORDS = ("D-League", "G League")


def load_club_countries(path: Path = CLUB_COUNTRIES_PATH) -> dict[str, str]:
    if not Path(path).exists():
        return {}
    t = pd.read_csv(path)
    return dict(zip(t["organization"], t["country"]))


def country_of(organization: str, fixes: dict[str, str]) -> str | None:
    """'KK Mega Leks (Serbia)' -> 'Serbia'; hand fixes for clubs without one."""
    if organization in fixes:
        return fixes[organization]
    m = re.search(r"\(([^)]+)\)\s*$", organization or "")
    return m.group(1).strip() if m else None


def route_of(organization: str, organization_type: str, fixes: dict[str, str]) -> tuple[str, str]:
    """(route, league) for one pick.

    route is one of: college, G League, international, prep / no team.
    """
    org = (organization or "").strip()
    if organization_type == "College/University":
        return "college", "NCAA"
    if any(w in org for w in G_LEAGUE_WORDS):
        return "G League", "G League"
    country = country_of(org, fixes)
    if organization_type == "Other Team/Club" and country:
        return "international", LEAGUE_BY_COUNTRY.get(country, f"other ({country})")
    if organization_type == "Other Team/Club" and org:
        # A US college the NBA's data files as a club (e.g. Kay Felder, Oakland).
        return "college", "NCAA"
    return "prep / no team", "high school, prep or none"


def add_routes(picks: pd.DataFrame, fixes: dict[str, str] | None = None) -> pd.DataFrame:
    """Add `route` and `league` columns to a draft_picks-shaped table."""
    fixes = load_club_countries() if fixes is None else fixes
    out = picks.copy()
    pairs = [route_of(o, t, fixes) for o, t in zip(out["organization"].fillna(""),
                                                    out["organization_type"].fillna(""))]
    out["route"] = [p[0] for p in pairs]
    out["league"] = [p[1] for p in pairs]
    return out


def route_summary(df: pd.DataFrame, by: str) -> pd.DataFrame:
    """Per group: picks, how many played 500+ early minutes, average pick,
    and how they did against their slot (beat_slot, D64)."""
    g = df.groupby(by)
    t = pd.DataFrame({
        "picks": g.size(),
        "first_round": g["overall_pick"].apply(lambda s: int((s <= 30).sum())),
        "median_pick": g["overall_pick"].median(),
        "played_2_seasons": g["early_score"].apply(lambda s: int(s.notna().sum())),
        "avg_beat_slot": g["beat_slot"].mean().round(3),
        "beat_slot_by_10plus": g["beat_slot"].apply(lambda s: int((s >= 0.10).sum())),
    })
    return t.sort_values("picks", ascending=False)


def build_route_table(conn: sqlite3.Connection) -> pd.DataFrame:
    """All 660 picks with route, league, early score and beat_slot."""
    from nba_draft.mispricing import slot_expectation
    from nba_draft.signals import add_early_score, build_signal_table, load_signal_inputs

    picks, seasons = load_signal_inputs(conn)
    allp = add_early_score(build_signal_table(picks, seasons))
    orgs = pd.read_sql("SELECT player_id, organization, organization_type FROM draft_picks", conn)
    allp = allp.merge(orgs, on="player_id", how="left")
    allp["beat_slot"] = allp["later_impact_pctile"] - slot_expectation(allp, allp, "later_impact_pctile")
    return add_routes(allp)


def coverage_estimates(df: pd.DataFrame) -> pd.DataFrame:
    """Upper bounds on how many 2010-2020 picks each plan-6 source could cover."""
    intl = df[df["route"] == "international"]
    europe = intl[intl["league"].isin(EUROPE_LEAGUES)]
    nbl = intl[(intl["league"] == "Australia / NZ (NBL)") & (intl["draft_year"] >= 2016)]
    rows = [
        ("NBA defense tracking / on-off", int(df["early_score"].notna().sum()),
         "everyone with 500+ minutes in his first 2 seasons; tracking from the 2013 drafts"),
        ("Consensus big boards", len(df),
         "in principle every pick; boards rank 60-100 players a year"),
        ("EuroLeague / EuroCup API", len(europe),
         "upper bound: every pick from a European club; only those whose club played "
         "EuroLeague or EuroCup that season are really covered (count with the API)"),
        ("NBL Australia (box scores from 2015-16)", len(nbl),
         "Australian or NZ club picks drafted 2016 or later"),
        ("G League before the draft", int((df["route"] == "G League").sum()),
         "picks who played in the G League (D-League) before being drafted"),
    ]
    t = pd.DataFrame(rows, columns=["source", "picks_covered", "what_counts"])
    t["passes_gate"] = t["picks_covered"].map(lambda n: "yes" if n >= 100 else "exploratory only")
    return t


def build_route_report(df: pd.DataFrame) -> str:
    """Step 0 report text."""
    pd.set_option("display.width", 200)
    lines = ["New-data plan, step 0: where picks came from (2010-2020, 660 picks)", ""]
    lines += ["BY ROUTE", route_summary(df, "route").to_string(), ""]
    intl = df[df["route"] == "international"]
    lines += [f"INTERNATIONAL PICKS BY LEAGUE ({len(intl)})",
              route_summary(intl, "league").to_string(), ""]
    lines += ["BEST 12 NON-COLLEGE PICKS VS THEIR SLOT (beat_slot = outcome pctile minus slot average)"]
    top = df[df["route"] != "college"].nlargest(12, "beat_slot")
    lines += [top[["draft_year", "overall_pick", "player_name", "route", "league",
                   "beat_slot"]].round(2).to_string(index=False), ""]
    lines += ["COVERAGE GATE (D69: under ~100 picks = exploratory only)",
              coverage_estimates(df).to_string(index=False), ""]
    return "\n".join(lines)
