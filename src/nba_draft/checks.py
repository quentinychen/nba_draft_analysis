"""Data-quality checks and a first-look summary of the draft data.

Why bother? Every later step (salaries, stats, grades) JOINs onto these
draft picks. If a year is missing, a pick is doubled, or a player has no ID,
the mistake quietly spreads into every number after it. Checking now, while
the data is small and simple, is the cheapest place to catch it.

Each check returns a CheckResult: a name, whether it passed, and details.
"Passed" means "nothing surprising", not "the data is perfect": a failed
check is a prompt to go and look, and some (like a forfeited pick) turn out
to be real-world facts rather than errors.
"""

import sqlite3
from dataclasses import dataclass, field

import pandas as pd

from nba_draft.config import EXPECTED_PICKS_PER_DRAFT, FIRST_DRAFT_YEAR, LAST_DRAFT_YEAR


@dataclass
class CheckResult:
    name: str
    passed: bool
    details: list[str] = field(default_factory=list)


def load_picks(conn: sqlite3.Connection) -> pd.DataFrame:
    """All draft picks joined to player names, as one table."""
    return pd.read_sql_query(
        """
        SELECT d.*, p.player_name
        FROM draft_picks d
        LEFT JOIN players p USING (player_id)   -- LEFT JOIN keeps picks with no player row
        ORDER BY d.draft_year, d.overall_pick
        """,
        conn,
    )


# ---------------------------------------------------------------------------
# The checks. Each takes the picks table and returns one CheckResult.
# ---------------------------------------------------------------------------

def check_all_years_present(picks: pd.DataFrame, first=FIRST_DRAFT_YEAR, last=LAST_DRAFT_YEAR) -> CheckResult:
    """Every draft year in our window has at least one pick."""
    missing = sorted(set(range(first, last + 1)) - set(picks["draft_year"]))
    return CheckResult(
        f"Every year {first}-{last} is loaded",
        not missing,
        [f"missing year: {y}" for y in missing],
    )


def check_picks_per_year(picks: pd.DataFrame, expected=EXPECTED_PICKS_PER_DRAFT) -> CheckResult:
    """Each draft has 60 picks. Fewer usually means a forfeited pick: look it up."""
    counts = picks.groupby("draft_year").size()
    odd = counts[counts != expected]
    return CheckResult(
        f"Each draft has {expected} picks",
        odd.empty,
        [f"{year}: {n} picks" for year, n in odd.items()],
    )


def check_pick_numbers(picks: pd.DataFrame) -> CheckResult:
    """Overall picks run 1, 2, 3 ... with no gaps, and rounds are 1 or 2.

    A gap (e.g. no pick 47) is normal for a forfeited pick, so it's reported
    with the year so it can be cross-checked against the picks-per-year check.
    """
    details = []
    for year, grp in picks.groupby("draft_year"):
        nums = set(grp["overall_pick"])
        gaps = sorted(set(range(1, max(nums) + 1)) - nums)
        if gaps:
            details.append(f"{year}: no pick number {gaps}")
    bad_round = picks[~picks["round_number"].isin([1, 2])]
    for _, r in bad_round.iterrows():
        details.append(f"{r.draft_year} pick {r.overall_pick}: round {r.round_number}")
    return CheckResult("Pick numbers have no gaps; rounds are 1 or 2", not details, details)


def check_player_ids(picks: pd.DataFrame) -> CheckResult:
    """Every pick has a real NBA player ID (not blank or 0) and a name.

    The player ID is how we'll join salaries and stats later, so a pick
    without one would silently drop out of every later step.
    """
    details = []
    bad_id = picks[picks["player_id"].isna() | (picks["player_id"] <= 0)]
    for _, r in bad_id.iterrows():
        details.append(f"{r.draft_year} pick {r.overall_pick}: player_id = {r.player_id}")
    no_name = picks[picks["player_name"].isna() | (picks["player_name"].str.strip() == "")]
    for _, r in no_name.iterrows():
        details.append(f"{r.draft_year} pick {r.overall_pick}: no player name")
    return CheckResult("Every pick has a player ID and a name", not details, details)


def check_duplicate_players(picks: pd.DataFrame) -> CheckResult:
    """No player appears at two different picks.

    The database's primary key already stops two rows for the same
    (year, pick). This catches the other kind of duplicate: the same person
    listed twice, which would double-count them in every average.
    """
    dupes = picks[picks.duplicated("player_id", keep=False)]
    details = [
        f"{name} (id {pid}): picks {', '.join(f'{y} #{p}' for y, p in zip(g.draft_year, g.overall_pick))}"
        for (pid, name), g in dupes.groupby(["player_id", "player_name"])
    ]
    return CheckResult("No player is listed at two picks", not details, details)


def check_teams(picks: pd.DataFrame) -> CheckResult:
    """Every pick names the team that made it."""
    missing = picks[picks["team_abbreviation"].isna() | (picks["team_abbreviation"] == "")]
    details = [f"{r.draft_year} pick {r.overall_pick}: no team" for _, r in missing.iterrows()]
    return CheckResult("Every pick has a team", not details, details)


ALL_CHECKS = [
    check_all_years_present,
    check_picks_per_year,
    check_pick_numbers,
    check_player_ids,
    check_duplicate_players,
    check_teams,
]


def run_checks(picks: pd.DataFrame) -> list[CheckResult]:
    return [check(picks) for check in ALL_CHECKS]


# ---------------------------------------------------------------------------
# First-look summary: a few simple tables to get a feel for the data.
# ---------------------------------------------------------------------------

def summarize(picks: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """A handful of small tables that describe the draft classes."""
    out = {}

    # Some sources are an empty string rather than missing (found in the real
    # 2016 and 2018 data). Label both the same way so they show up readably.
    picks = picks.copy()
    for col in ["organization", "organization_type"]:
        blank = picks[col].isna() | (picks[col].astype(str).str.strip() == "")
        picks.loc[blank, col] = "(blank)"

    # How many picks per year, split by round.
    out["picks_per_year"] = (
        picks.pivot_table(index="draft_year", columns="round_number",
                          values="overall_pick", aggfunc="count", fill_value=0)
        .rename(columns={1: "round_1", 2: "round_2"})
        .assign(total=lambda t: t.sum(axis=1))
    )

    # Where players came from: college, international club, etc.
    out["where_from"] = (
        picks["organization_type"].value_counts().rename("picks").to_frame()
    )

    # Same, as a share of each year's draft (shows trends like more international picks).
    share = pd.crosstab(picks["draft_year"], picks["organization_type"],
                        normalize="index")
    out["where_from_by_year_pct"] = (share * 100).round(0).astype(int)

    # Schools / clubs that produced the most picks.
    out["top_organizations"] = (
        picks["organization"].value_counts().head(10).rename("picks").to_frame()
    )

    # Teams that made the most picks (trades move picks around a lot).
    out["most_picks_by_team"] = (
        picks["team_abbreviation"].value_counts().head(10).rename("picks").to_frame()
    )

    # The No. 1 pick each year, just to eyeball that names look right.
    out["number_one_picks"] = (
        picks[picks["overall_pick"] == 1]
        .set_index("draft_year")[["player_name", "team_abbreviation", "organization"]]
    )
    return out


def format_report(results: list[CheckResult], summary: dict[str, pd.DataFrame], n_picks: int) -> str:
    """Turn the check results and summary into plain text for the terminal."""
    lines = [f"Draft data report: {n_picks} picks in the database", ""]
    lines.append("DATA-QUALITY CHECKS")
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        for d in r.details[:15]:  # cap the list so one problem can't flood the screen
            lines.append(f"         - {d}")
        if len(r.details) > 15:
            lines.append(f"         ... and {len(r.details) - 15} more")
    lines.append("")
    lines.append("FIRST LOOK")
    titles = {
        "picks_per_year": "Picks per year",
        "where_from": "Where picks came from (all years)",
        "where_from_by_year_pct": "Where picks came from, % of each draft",
        "top_organizations": "Schools/clubs with the most picks",
        "most_picks_by_team": "Teams that made the most picks",
        "number_one_picks": "No. 1 picks",
    }
    for key, table in summary.items():
        lines.append("")
        lines.append(f"-- {titles.get(key, key)} --")
        lines.append(table.to_string())
    return "\n".join(lines)


def build_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    """Run every check and the summary. Returns (report text, all_passed)."""
    picks = load_picks(conn)
    if picks.empty:
        return "The database has no draft picks yet. Run scripts/load_draft_classes.py first.", False
    results = run_checks(picks)
    report = format_report(results, summarize(picks), len(picks))
    return report, all(r.passed for r in results)
