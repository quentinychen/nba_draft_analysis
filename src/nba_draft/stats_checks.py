"""Data checks and a first-look summary for the step 4 production tables.

Same idea as steps 2 and 3: each check prints PASS or LOOK. LOOK means "go
and look", not necessarily "broken".
"""

import sqlite3

import pandas as pd

from nba_draft.checks import CheckResult
from nba_draft.salary_checks import PICK_RANGES, pick_range
from nba_draft.stats import all_seasons, season_start

# Most a player can play in one regular season. 82 games per team, but a
# player traded mid-season can play a few more (the teams' schedules differ).
MAX_GAMES_IN_A_SEASON = 86


def load_production(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every pick with his rookie-deal production and verdict, as one table."""
    return pd.read_sql_query(
        """
        SELECT d.draft_year, d.overall_pick, d.round_number, p.player_name,
               s.verdict, r.*
        FROM draft_picks d
        JOIN players p USING (player_id)
        LEFT JOIN rookie_production r USING (player_id)
        LEFT JOIN second_contracts s USING (player_id)
        ORDER BY d.draft_year, d.overall_pick
        """,
        conn,
    )


def check_all_seasons_loaded(conn: sqlite3.Connection, expected=None) -> CheckResult:
    """Every season from 2010-11 to the last finished season has stats.
    A missing one is almost always a download that failed: run the
    script again and it fetches only what's missing."""
    expected = expected or all_seasons()
    have = {r[0] for r in conn.execute("SELECT DISTINCT season FROM player_seasons")}
    missing = [s for s in expected if s not in have]
    return CheckResult(f"Every season {expected[0]} to {expected[-1]} has stats", not missing,
                       [f"missing: {s}" for s in missing])


def check_advanced_joined(conn: sqlite3.Connection) -> CheckResult:
    """Every player-season has its advanced numbers. A blank means the base
    and advanced downloads didn't line up for that player."""
    bad = pd.read_sql_query(
        """SELECT p.player_name, s.season FROM player_seasons s JOIN players p USING (player_id)
           WHERE s.pie IS NULL OR s.usg_pct IS NULL""", conn)
    return CheckResult("Every player-season has advanced stats (usage, PIE)", bad.empty,
                       [f"{r.player_name} {r.season}" for r in bad.itertuples()])


def check_ts_matches_nba(conn: sqlite3.Connection) -> CheckResult:
    """Our true shooting % (worked out from the totals) agrees with the NBA's
    own figure. Only for players with 50+ shots, since the NBA rounds to
    3 decimals and tiny samples swing. A disagreement means a column got
    mixed up somewhere."""
    s = pd.read_sql_query(
        """SELECT p.player_name, s.season, s.ts_pct, s.nba_ts_pct
           FROM player_seasons s JOIN players p USING (player_id)
           WHERE s.fga >= 50 AND s.nba_ts_pct IS NOT NULL""", conn)
    bad = s[(s["ts_pct"] - s["nba_ts_pct"]).abs() > 0.005]
    return CheckResult(f"Our TS% matches the NBA's ({len(s)} player-seasons compared)",
                       bad.empty and not s.empty,
                       [f"{r.player_name} {r.season}: ours {r.ts_pct:.3f}, NBA {r.nba_ts_pct:.3f}"
                        for r in bad.itertuples()] or ([] if not s.empty else ["nothing to compare"]))


def check_no_games_before_draft(conn: sqlite3.Connection) -> CheckResult:
    """Nobody plays an NBA season that started before his draft. If this
    fails, a player ID got mixed up."""
    s = pd.read_sql_query(
        """SELECT p.player_name, s.season, d.draft_year
           FROM player_seasons s JOIN draft_picks d USING (player_id) JOIN players p USING (player_id)""",
        conn)
    bad = s[s["season"].map(season_start) < s["draft_year"]]
    return CheckResult("No stats from before a player's draft", bad.empty,
                       [f"{r.player_name} (drafted {r.draft_year}) in {r.season}" for r in bad.itertuples()])


def check_sane_numbers(conn: sqlite3.Connection) -> CheckResult:
    """Games between 1 and 86, minutes not negative, made shots never more
    than attempts."""
    bad = pd.read_sql_query(
        f"""SELECT p.player_name, s.season, s.gp, s.min, s.fgm, s.fga, s.ftm, s.fta
            FROM player_seasons s JOIN players p USING (player_id)
            WHERE s.gp < 1 OR s.gp > {MAX_GAMES_IN_A_SEASON} OR s.min < 0
               OR s.fgm > s.fga OR s.ftm > s.fta""", conn)
    return CheckResult("Games, minutes and shots are in sensible ranges", bad.empty,
                       [f"{r.player_name} {r.season}: {r.gp} games, {r.min} min" for r in bad.itertuples()])


def check_first_rounders_played(prod: pd.DataFrame) -> CheckResult:
    """First-round picks nearly always play on their rookie deal. One who
    didn't is usually a "draft and stash" player who stayed in Europe (a
    real answer), but could be a mismatched ID."""
    none = prod[(prod["round_number"] == 1) & (prod["gp"].fillna(0) == 0)]
    return CheckResult("Every first-round pick played on his rookie deal", none.empty,
                       [f"{r.draft_year} #{r.overall_pick} {r.player_name}" for r in none.itertuples()])


def summarize_production(conn: sqlite3.Connection, prod: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    prod = prod.assign(pick_range=prod["overall_pick"].map(pick_range))
    order = [r[2] for r in PICK_RANGES]

    # Players who barely played would drag the rates around, so the rate
    # columns only count players with 500+ minutes on the rookie deal.
    played = prod[prod["min"] >= 500]
    by_range = prod.groupby("pick_range").agg(
        picks=("player_id", "count"),
        pct_played=("gp", lambda s: round(100 * (s > 0).mean())),
        avg_games=("gp", "mean"),
        avg_minutes=("min", "mean"),
    )
    rates = played.groupby("pick_range").agg(
        players_500_min=("player_id", "count"),
        mpg=("mpg", "median"), pts_per36=("pts_per36", "median"),
        ts_pct=("ts_pct", "median"), pie=("pie", "median"),
    )
    out["by_pick_range"] = by_range.join(rates).reindex(order).dropna(how="all").round(
        {"avg_games": 0, "avg_minutes": 0, "mpg": 1, "pts_per36": 1, "ts_pct": 3, "pie": 3})

    cols = ["player_name", "seasons_played", "gp", "mpg", "pts_per36", "ts_pct", "pie", "verdict"]
    big = prod[prod["min"] >= 3000]
    out["top_pie"] = big.nlargest(15, "pie").set_index(["draft_year", "overall_pick"])[cols]
    late = big[big["overall_pick"] > 30]
    out["top_second_rounders"] = late.nlargest(10, "pie").set_index(["draft_year", "overall_pick"])[cols]

    fixes = pd.read_sql_query(
        """SELECT d.draft_year, d.overall_pick, p.player_name, f.verdict_after, f.evidence
           FROM verdict_fixes f JOIN draft_picks d USING (player_id) JOIN players p USING (player_id)
           ORDER BY f.verdict_after, d.draft_year, d.overall_pick""", conn)
    out["verdict_fixes_count"] = (
        fixes.groupby("verdict_after").size().rename("players").to_frame()
        if not fixes.empty else pd.DataFrame({"players": []}))
    left = pd.read_sql_query("SELECT COUNT(*) AS n FROM second_contracts WHERE verdict = 'data_gap'",
                             conn)["n"].iloc[0]
    out["verdict_fixes_count"].loc["still data_gap"] = left
    out["verdict_fixes"] = fixes.set_index(["draft_year", "overall_pick"])
    return out


def build_stats_report(conn: sqlite3.Connection) -> tuple[str, bool]:
    """Run every check and the summary. Returns (report text, all_passed)."""
    prod = load_production(conn)
    n_rows = conn.execute("SELECT COUNT(*) FROM player_seasons").fetchone()[0]
    results = [
        check_all_seasons_loaded(conn),
        check_advanced_joined(conn),
        check_ts_matches_nba(conn),
        check_no_games_before_draft(conn),
        check_sane_numbers(conn),
        check_first_rounders_played(prod),
    ]
    lines = [f"Stats report: {n_rows} player-seasons for {prod['player_id'].nunique()} picks; "
             f"{int((prod['gp'] > 0).sum())} picks played on their rookie deal", "",
             "DATA-QUALITY CHECKS"]
    for r in results:
        lines.append(f"  [{'PASS' if r.passed else 'LOOK'}] {r.name}")
        for d in r.details[:40]:
            lines.append(f"         - {d}")
        if len(r.details) > 40:
            lines.append(f"         ... and {len(r.details) - 40} more")
    titles = {
        "by_pick_range": "Rookie-deal production by pick range (rates: median of players with 500+ minutes)",
        "top_pie": "Highest PIE on the rookie deal (3,000+ minutes)",
        "top_second_rounders": "Best second-rounders by PIE (3,000+ minutes)",
        "verdict_fixes_count": "Step 3 'data_gap' verdicts settled with games played",
        "verdict_fixes": "Each settled verdict",
    }
    lines += ["", "FIRST LOOK"]
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        for key, table in summarize_production(conn, prod).items():
            lines += ["", f"-- {titles[key]} --", table.to_string()]
    return "\n".join(lines), all(r.passed for r in results)
