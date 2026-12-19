"""Data checks and a first-look summary for the step 5 grades.

Same idea as steps 2-4: each check prints PASS or LOOK. LOOK means "go and
look", not necessarily "broken".
"""

import sqlite3

import pandas as pd

from nba_draft.checks import CheckResult
from nba_draft.config import COMPARISON_SLOTS, MARKET_LADDER


def load_grades(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every pick's grades with his name, as one table."""
    return pd.read_sql_query(
        "SELECT g.*, p.player_name FROM rookie_grades g JOIN players p USING (player_id) "
        "ORDER BY g.draft_year, g.overall_pick", conn)


def check_every_pick_graded(conn: sqlite3.Connection, grades: pd.DataFrame) -> CheckResult:
    picks = conn.execute("SELECT COUNT(*) FROM draft_picks").fetchone()[0]
    missing = grades["production_grade"].isna().sum()
    return CheckResult("Every pick has a production grade", len(grades) == picks and missing == 0,
                       [f"{picks} picks, {len(grades)} graded, {missing} without a grade"]
                       if len(grades) != picks or missing else [])


def check_market_grades(grades: pd.DataFrame) -> CheckResult:
    """A pick has a market grade exactly when his verdict is on the ladder."""
    on_ladder = grades["market_verdict"].isin(MARKET_LADDER)
    wrong = grades[on_ladder != grades["market_grade"].notna()]
    unknown = grades[~on_ladder]
    details = [f"{len(unknown)} picks have no market grade: "
               + ", ".join(f"{v} {n}" for v, n in unknown["market_verdict"].value_counts().items())]
    details += [f"{r.player_name}: verdict {r.market_verdict} but grade {r.market_grade}"
                for r in wrong.itertuples()]
    return CheckResult("Market grade for every pick with a known next deal", wrong.empty, details)


def check_percentiles_in_range(grades: pd.DataFrame) -> CheckResult:
    bad = []
    for col in ["production_score", "production_pct", "market_pct", "value_pct"]:
        s = grades[col].dropna()
        if ((s < 0) | (s > 100)).any():
            bad.append(f"{col} outside 0-100")
    return CheckResult("Scores and percentiles are between 0 and 100", not bad, bad)


def check_grade_spread(grades: pd.DataFrame) -> CheckResult:
    """Percentile grades should give each letter roughly a fifth of players.

    Ties (lots of players who never played) can push a letter off 20%, so
    anything from 10% to 30% passes.
    """
    shares = grades["production_grade"].value_counts(normalize=True).reindex(list("ABCDF"), fill_value=0)
    ok = shares.between(0.10, 0.30).all()
    return CheckResult("Production grades spread across A-F (each 10-30%)", ok,
                       ["  ".join(f"{g} {100 * s:.0f}%" for g, s in shares.items())])


def check_baselines(conn: sqlite3.Connection) -> CheckResult:
    """One baseline per pick slot, each covering COMPARISON_SLOTS slots, and
    the usual production falling from the top of the draft to the bottom."""
    b = pd.read_sql_query("SELECT * FROM pick_baselines ORDER BY overall_pick", conn)
    details = []
    if (b["band_last"] - b["band_first"] + 1 != COMPARISON_SLOTS).any():
        details.append("some bands are the wrong width")
    first, middle, last = (b["median_production"].iloc[i] for i in (0, len(b) // 2, -1))
    if not first > middle > last:
        details.append(f"median production not falling: #1 {first}, middle {middle}, last {last}")
    return CheckResult(f"{len(b)} pick baselines; usual production falls with the pick", not details,
                       details)


def summarize_grades(conn: sqlite3.Connection, grades: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Tables for the first look in the report."""
    b = pd.read_sql_query("SELECT * FROM pick_baselines ORDER BY overall_pick", conn)
    show = ["draft_year", "overall_pick", "player_name", "min_per_season", "pie_used",
            "production_grade", "market_verdict", "market_grade", "cost_cap_pct",
            "value_per_cap", "value_grade"]
    out = {
        "baselines": b[b["overall_pick"].isin([1, 3, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60])]
        .drop(columns=["band_first", "band_last"]).set_index("overall_pick"),
        "best_value": grades.sort_values("value_per_cap", ascending=False)[show].head(15),
        "worst_top10": grades[grades["overall_pick"] <= 10]
        .sort_values(["production_pct", "production_score"])[show].head(10),
        "paid_less": grades[grades["market_vs_production"] == "paid_less_than_produced"]
        .sort_values("production_pct", ascending=False)[show].head(15),
        "paid_more": grades[grades["market_vs_production"] == "paid_more_than_produced"]
        .sort_values("market_pct", ascending=False)[show].head(15),
        "counts": grades["market_vs_production"].value_counts(dropna=False).rename("players").to_frame(),
    }
    return {k: v.reset_index(drop=True) if k not in ("baselines", "counts") else v
            for k, v in out.items()}


def build_grades_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    """Run every check and the summary. Returns (report text, all_passed)."""
    grades = load_grades(conn)
    results = [
        check_every_pick_graded(conn, grades),
        check_market_grades(grades),
        check_percentiles_in_range(grades),
        check_grade_spread(grades),
        check_baselines(conn),
    ]
    lines = [f"Grades report: {len(grades)} picks graded", "", "DATA-QUALITY CHECKS"]
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        lines += [f"         - {d}" for d in r.details[:40]]
    titles = {
        "baselines": "What a pick slot usually produces (every 5th slot)",
        "best_value": "Most production per 1% of cap on the rookie deal",
        "worst_top10": "Top-10 picks who produced least against their slot",
        "paid_less": "Market paid less than he produced (production grade 40+ points above market)",
        "paid_more": "Market paid more than he produced (market grade 40+ points above production)",
        "counts": "Market vs production",
    }
    lines += ["", "FIRST LOOK"]
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        for key, table in summarize_grades(conn, grades).items():
            lines += ["", f"-- {titles[key]} --", table.to_string()]
    return "\n".join(lines), all(r.passed for r in results)
