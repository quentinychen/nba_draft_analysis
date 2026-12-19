"""Data checks and first results for step 8 (college stats).

Same idea as steps 2-7: each check prints PASS or LOOK.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from nba_draft.checks import CheckResult
from nba_draft.college import (
    COLLEGE_FEATURES, build_college_analysis, college_correlations, college_split_half,
    correlations_by_draft_range,
)
from nba_draft.config import COLLEGE_FIRST_SEASON, COLLEGE_LAST_SEASON

SPOT_CHECK = ["Anthony Bennett", "Markelle Fultz", "Jahlil Okafor", "Josh Jackson", "Jarrett Culver",
              "Harrison Barnes", "Mikal Bridges", "Kawhi Leonard", "Jimmy Butler III",
              "Draymond Green", "Jalen Brunson", "Khris Middleton", "Desmond Bane"]


def check_seasons(college: pd.DataFrame) -> CheckResult:
    counts = college.groupby("season").size()
    thin = [f"{s}: {counts.get(s, 0)} players" for s in range(COLLEGE_FIRST_SEASON, COLLEGE_LAST_SEASON + 1)
            if counts.get(s, 0) < 3000]
    return CheckResult("Every season 2008-2023 has 3,000+ players", not thin,
                       thin or [f"{counts.min()}-{counts.max()} players a season"])


def check_match_rate(conn: sqlite3.Connection) -> CheckResult:
    """95%+ of college picks matched. The unmatched are listed so aliases can be added."""
    unmatched = pd.read_sql(
        "SELECT d.draft_year, d.overall_pick, p.player_name, d.organization FROM draft_picks d "
        "JOIN players p USING (player_id) LEFT JOIN college_matches m USING (player_id) "
        "WHERE d.organization_type LIKE 'College%' AND m.player_id IS NULL "
        "ORDER BY d.draft_year, d.overall_pick", conn)
    total = conn.execute("SELECT COUNT(*) FROM draft_picks WHERE organization_type LIKE 'College%'"
                         ).fetchone()[0]
    rate = 1 - len(unmatched) / max(total, 1)
    details = [f"{total - len(unmatched)} of {total} college picks matched ({100 * rate:.0f}%)"]
    details += [f"unmatched: {r.draft_year} #{r.overall_pick} {r.player_name} ({r.organization})"
                for r in unmatched.itertuples()]
    return CheckResult("95%+ of college picks matched to a Torvik player", rate >= 0.95, details)


def check_final_season(conn: sqlite3.Connection) -> CheckResult:
    """Almost every match should have played his last college season the spring of his draft."""
    m = pd.read_sql("SELECT m.final_season, d.draft_year FROM college_matches m "
                    "JOIN draft_picks d USING (player_id)", conn)
    gap = (m["draft_year"] - m["final_season"]).value_counts().sort_index()
    same = gap.get(0, 0) / max(len(m), 1)
    return CheckResult("95%+ of matches played college the season of their draft", same >= 0.95,
                       ["draft year minus last college season: "
                        + ", ".join(f"{k}: {v}" for k, v in gap.items())])


def check_same_pick(df: pd.DataFrame) -> CheckResult:
    """Torvik records the NBA pick too: it should agree with ours for almost every match."""
    known = df[df["torvik_pick"].notna()]
    wrong = known[known["torvik_pick"] != known["overall_pick"]]
    return CheckResult("Torvik's recorded draft pick agrees with ours (95%+)",
                       len(wrong) <= 0.05 * max(len(known), 1),
                       [f"{len(known) - len(wrong)} of {len(known)} agree"]
                       + [f"{r.player_name}: ours #{r.overall_pick}, Torvik #{r.torvik_pick:.0f}"
                          for r in wrong.itertuples()])


def build_college_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    college = pd.read_sql("SELECT season FROM college_player_seasons", conn)
    df = build_college_analysis(conn)
    results = [check_seasons(college), check_match_rate(conn), check_final_season(conn),
               check_same_pick(df)]
    lines = [f"College report: {len(college)} Torvik player-seasons, {len(df)} picks matched", "",
             "DATA-QUALITY CHECKS"]
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        lines += [f"         - {d}" for d in r.details[:40]]

    show = ["player_name", "draft_year", "overall_pick", "team", "exp", "bpm", "dbpm", "ts",
            "ft_pct", "ast_tov", "stl", "blk", "later_min", "later_impact_pctile"]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        lines += ["", "SPOT CHECK: final college season",
                  df[df["player_name"].isin(SPOT_CHECK)].sort_values("overall_pick")[show]
                  .round(2).to_string(index=False)]
        lines += ["", "FINAL COLLEGE SEASON vs NBA seasons 3-6 "
                      "(raw = Spearman; adj = among players taken at the same pick)", ""]
        t = college_correlations(df)
        t.insert(1, "what it is", t["feature"].map(COLLEGE_FEATURES))
        lines.append(t.round(2).to_string(index=False))
        lines += ["", "-- Which are consistent? Pick-adjusted correlation with later impact, each "
                      "half of the drafts (consistent = same sign, 0.10+ in both) --",
                  college_split_half(df).round(2).to_string()]
        lines += ["", "-- By part of the draft: pick-adjusted correlation with later impact --",
                  correlations_by_draft_range(df).round(2).to_string()]
    return "\n".join(lines), all(r.passed for r in results)
