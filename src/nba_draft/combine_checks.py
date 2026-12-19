"""Data checks and first results for step 7 (draft combine).

Same idea as steps 2-5: each check prints PASS or LOOK. LOOK means "go and
look", not necessarily "broken".
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from nba_draft.checks import CheckResult
from nba_draft.combine import (
    COMBINE_FEATURES, build_combine_analysis, combine_correlations, combine_split_half,
    correlations_by_size,
)
from nba_draft.config import COMBINE_SANE_RANGES, FIRST_DRAFT_YEAR, LAST_DRAFT_YEAR

# Players named in the report so the numbers have faces. Not every one
# attended (Jokić and Giannis didn't), which is itself worth seeing.
SPOT_CHECK = ["Rudy Gobert", "Draymond Green", "Kawhi Leonard", "Mikal Bridges", "Harrison Barnes",
              "Jalen Brunson", "Anthony Bennett", "Nikola Jokić", "Giannis Antetokounmpo"]


def check_years_downloaded(combine: pd.DataFrame) -> CheckResult:
    """Every combine for our drafts has a reasonable number of players (40+)."""
    counts = combine.groupby("combine_year").size()
    years = range(FIRST_DRAFT_YEAR, LAST_DRAFT_YEAR + 1)
    thin = [f"{y}: {counts.get(y, 0)} players" for y in years if counts.get(y, 0) < 40]
    return CheckResult("Every combine 2010-2020 has 40+ players", not thin,
                       thin or ["  ".join(f"{y}: {n}" for y, n in counts.items())])


def check_same_year_match(conn: sqlite3.Connection, combine: pd.DataFrame) -> CheckResult:
    """Most drafted attendees should have measured in the spring of their draft.

    This also checks our reading of stats.nba.com's season labels: if the
    combine years were off by one, most offsets would be -1 or +1, not 0.
    """
    picks = pd.read_sql("SELECT player_id, draft_year FROM draft_picks", conn)
    m = picks.merge(combine, on="player_id")
    offset = (m["draft_year"] - m["combine_year"]).value_counts().sort_index()
    same = offset.get(0, 0) / max(len(m), 1)
    detail = [f"draft year minus combine year: " + ", ".join(f"{k}: {v}" for k, v in offset.items())]
    return CheckResult("80%+ of matched picks measured in their draft year", same >= 0.80, detail)


def check_coverage(df: pd.DataFrame) -> CheckResult:
    """How many of our picks have combine numbers, by round. Always informative,
    LOOK only if under half the first round attended (would suggest a matching bug)."""
    attended = df["combine_year"].notna()
    first = df["overall_pick"] <= 30
    lines = [f"all picks: {attended.sum()} of {len(df)} ({100 * attended.mean():.0f}%)",
             f"first round: {100 * attended[first].mean():.0f}%, "
             f"second round: {100 * attended[~first].mean():.0f}%",
             f"with a max vertical (did the drills): {df['max_vertical'].notna().sum()}"]
    return CheckResult("Over half of first-round picks have combine numbers",
                       attended[first].mean() >= 0.5, lines)


def check_sane_ranges(combine: pd.DataFrame) -> CheckResult:
    bad = []
    for col, (lo, hi) in COMBINE_SANE_RANGES.items():
        s = combine[col]
        out = combine[(s < lo) | (s > hi)]
        bad += [f"{r.player_name} ({r.combine_year}): {col} = {getattr(r, col)}"
                for r in out.itertuples()]
    return CheckResult("Measurements in believable ranges", not bad, bad)


def build_combine_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    """Checks, then the analysis. Returns (report text, all_passed)."""
    combine = pd.read_sql("SELECT * FROM combine_measurements", conn)
    df = build_combine_analysis(conn)
    results = [check_years_downloaded(combine), check_same_year_match(conn, combine),
               check_coverage(df), check_sane_ranges(combine)]

    lines = [f"Combine report: {len(combine)} combine rows "
             f"({combine['combine_year'].min()}-{combine['combine_year'].max()})", "",
             "DATA-QUALITY CHECKS"]
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        lines += [f"         - {d}" for d in r.details[:40]]

    show = ["player_name", "draft_year", "overall_pick", "height_wo_shoes", "wingspan",
            "ape_index", "standing_reach", "weight", "max_vertical", "lane_agility_time"]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        lines += ["", "SPOT CHECK (blank = didn't attend or skipped that part)",
                  df[df["player_name"].isin(SPOT_CHECK)][show].round(2).to_string(index=False)]
        attended = df[df["combine_year"].notna()]
        lines += ["", "FIRST LOOK: measurements vs later outcome (seasons 3-6 after the draft)",
                  "raw = straight Spearman correlation; adj = among players taken at the same pick",
                  ""]
        t = combine_correlations(attended)
        t.insert(1, "what it is", t["feature"].map(COMBINE_FEATURES))
        lines.append(t.round(2).to_string(index=False))
        lines += ["", "-- Which are consistent? Pick-adjusted correlation with later impact, "
                      "each half of the drafts (consistent = same sign, 0.10+ in both) --",
                  combine_split_half(attended).round(2).to_string()]
        for outcome, label in [("later_impact", "later impact"), ("later_min", "later minutes")]:
            lines += ["", f"-- By size group: pick-adjusted correlation with {label} --",
                      correlations_by_size(attended, outcome).round(2).to_string()]
    return "\n".join(lines), all(r.passed for r in results)
