"""Data checks and a first-look summary for the step 3 salary tables.

Same idea as checks.py in step 2: each check prints PASS or LOOK. LOOK means
"go and look", not "broken": a second-round pick with no salary rows is
usually a player who never signed with an NBA team, which is a real answer.
"""

import sqlite3

import pandas as pd

from nba_draft.checks import CheckResult

PICK_RANGES = [(1, 5, "1-5"), (6, 10, "6-10"), (11, 20, "11-20"), (21, 30, "21-30"),
               (31, 45, "31-45"), (46, 60, "46-60")]
VERDICT_ORDER = ["max", "starter", "rotation", "minimum", "out_of_league", "data_gap", "never_paid", "too_early"]


def load_verdicts(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every pick with its verdict, as one table."""
    return pd.read_sql_query(
        """
        SELECT d.draft_year, d.overall_pick, d.round_number, p.player_name,
               d.team_abbreviation AS draft_team, s.*
        FROM draft_picks d
        JOIN players p USING (player_id)
        LEFT JOIN second_contracts s USING (player_id)
        ORDER BY d.draft_year, d.overall_pick
        """,
        conn,
    )


def check_every_pick_has_verdict(v: pd.DataFrame) -> CheckResult:
    missing = v[v["verdict"].isna()]
    return CheckResult("Every pick has a verdict row", missing.empty,
                       [f"{r.draft_year} #{r.overall_pick} {r.player_name}" for r in missing.itertuples()])


def check_first_rounders_paid(v: pd.DataFrame) -> CheckResult:
    """First-round picks almost always sign. One with no salary rows is
    usually a name the source spells differently: add it to
    reference/name_aliases.csv. (A few are real "draft and stash" players
    who stayed in Europe.)"""
    bad = v[(v["round_number"] == 1) & (v["verdict"] == "never_paid")]
    return CheckResult("Every first-round pick has salary data", bad.empty,
                       [f"{r.draft_year} #{r.overall_pick} {r.player_name}" for r in bad.itertuples()])


def check_rookie_gaps(conn: sqlite3.Connection, v: pd.DataFrame) -> CheckResult:
    """Look for HOLES inside first-rounders' rookie deals: a season with no
    pay between two paid seasons. That's almost always missing data (first-
    rounders are paid every season of the deal unless they're waived, and a
    waived player is still paid). A player who simply stops being paid
    early (waived and out of the league) is a real outcome, not listed here."""
    spans = pd.read_sql_query(
        "SELECT player_id, COUNT(*) AS found, MAX(season_number) AS last_number "
        "FROM rookie_contracts GROUP BY player_id", conn)
    first = v[v["round_number"] == 1].merge(spans, on="player_id")
    holes = first[first["found"] < first["last_number"]]
    return CheckResult(
        "No missing seasons inside first-round rookie deals",
        holes.empty,
        [f"{r.draft_year} #{r.overall_pick} {r.player_name}: paid in {int(r.found)} of the first "
         f"{int(r.last_number)} seasons from {r.rookie_first_season}" for r in holes.itertuples()],
    )


def check_rookie_pay_is_rookie_sized(conn: sqlite3.Connection) -> CheckResult:
    """No rookie-deal season should be above 15% of the cap. The No. 1 pick's
    rookie salary is about 8% of the cap, so anything far above that means a
    salary was linked to the wrong player."""
    big = pd.read_sql_query(
        """SELECT p.player_name, r.season, r.salary_usd, r.cap_share
           FROM rookie_contracts r JOIN players p USING (player_id)
           WHERE r.cap_share > 0.15""", conn)
    return CheckResult("Rookie-deal pay is never above 15% of the cap", big.empty,
                       [f"{r.player_name} {r.season}: ${r.salary_usd:,} ({r.cap_share:.0%})"
                        for r in big.itertuples()])


def pick_range(pick: int) -> str:
    for lo, hi, label in PICK_RANGES:
        if lo <= pick <= hi:
            return label
    return "?"


def summarize_salaries(conn: sqlite3.Connection, v: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    counts = pd.read_sql_query(
        "SELECT source, matched_by, COUNT(*) AS salary_rows FROM player_salaries GROUP BY 1, 2", conn)
    out["how_rows_were_matched"] = counts.set_index(["source", "matched_by"])

    cols = [c for c in VERDICT_ORDER if c in set(v["verdict"])]
    out["verdict_by_round"] = pd.crosstab(v["round_number"], v["verdict"])[cols]

    v = v.assign(pick_range=v["overall_pick"].map(pick_range))
    share = pd.crosstab(v["pick_range"], v["verdict"], normalize="index")[cols]
    out["verdict_by_pick_range_pct"] = (
        share.reindex([r[2] for r in PICK_RANGES]).dropna(how="all") * 100).round(0).astype(int)

    paid = v[v["stayed_with_team"].notna()]
    out["stayed_with_team"] = (
        paid.groupby("verdict")["stayed_with_team"].agg(["count", "mean"])
        .rename(columns={"count": "players", "mean": "share_stayed"})
        .reindex([c for c in cols if c in set(paid["verdict"])])
        .round(2)
    )

    out["number_one_picks"] = (
        v[v["overall_pick"] == 1]
        .set_index("draft_year")[["player_name", "rookie_total_usd", "verdict",
                                  "next_season", "next_team", "next_salary_usd"]]
    )

    seconds = v[(v["round_number"] == 2) & v["next_cap_share"].notna()]
    out["best_paid_second_rounders"] = (
        seconds.nlargest(10, "next_cap_share")
        .set_index(["draft_year", "overall_pick"])[["player_name", "next_season", "next_salary_usd",
                                                    "next_cap_share"]]
    )
    return out


def build_salary_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    """Run every check and the summary. Returns (report text, all_passed)."""
    v = load_verdicts(conn)
    results = [
        check_every_pick_has_verdict(v),
        check_first_rounders_paid(v),
        check_rookie_gaps(conn, v),
        check_rookie_pay_is_rookie_sized(conn),
    ]
    lines = [f"Salary report: {len(v)} picks, "
             f"{int((v['verdict'] != 'never_paid').sum())} with NBA salary data", "",
             "DATA-QUALITY CHECKS"]
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        for d in r.details[:40]:
            lines.append(f"         - {d}")
        if len(r.details) > 40:
            lines.append(f"         ... and {len(r.details) - 40} more")
    titles = {
        "how_rows_were_matched": "How salary rows were linked to our players",
        "verdict_by_round": "Verdict by round (number of players)",
        "verdict_by_pick_range_pct": "Verdict by pick range, % of picks",
        "stayed_with_team": "Did the next deal come from the same team?",
        "number_one_picks": "No. 1 picks: rookie pay and next deal",
        "best_paid_second_rounders": "Second-rounders with the biggest next deal (share of cap)",
    }
    lines += ["", "FIRST LOOK"]
    for key, table in summarize_salaries(conn, v).items():
        lines += ["", f"-- {titles[key]} --", table.to_string()]
    return "\n".join(lines), all(r.passed for r in results)
