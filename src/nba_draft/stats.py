"""Step 4: production stats for every drafted player, and what they did on
their rookie deal.

The big picture, in four stages:

  1. DOWNLOAD each season's stats for every NBA player from stats.nba.com:
     one "base" table (box-score totals) and one "advanced" table (usage %,
     net rating, PIE ...) per season. Each download is saved as a CSV in
     data/raw/stats/, and a season already saved is never downloaded again,
     so a run that stops halfway just carries on next time.
  2. BUILD player_seasons: join base + advanced, keep only our drafted
     players, and work out true shooting % ourselves from the totals.
  3. SUM UP each pick's rookie deal into rookie_production: the seasons from
     step 3's rookie deal (or the 4 seasons after the draft if he never had
     an NBA salary), with totals, per-36 numbers and minute-weighted averages.
  4. SETTLE step 3's 'data_gap' verdicts: the salary source has no 2024-25
     season, but games played tell us whether a player was still in the NBA.

Like salaries.py, everything after the download is a plain function that
takes tables in and gives tables out, so the tests run on made-up data.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Callable

import pandas as pd

from nba_draft.config import (
    MAX_ATTEMPTS, PAUSE_SECONDS, ROOKIE_DEAL_SEASONS, STATS_FIRST_SEASON_START,
    STATS_LAST_SEASON_START, STATS_MEASURES, STATS_RAW_DIR,
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def season_from_start(start_year: int) -> str:
    """2015 -> '2015-16'. The NBA names a season by the year it starts in."""
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def season_start(label: str) -> int:
    """'2015-16' -> 2015."""
    return int(label[:4])


def seasons_between(first: str, last: str) -> list[str]:
    """('2015-16', '2017-18') -> ['2015-16', '2016-17', '2017-18']."""
    return [season_from_start(y) for y in range(season_start(first), season_start(last) + 1)]


def all_seasons(first: int = STATS_FIRST_SEASON_START, last: int = STATS_LAST_SEASON_START) -> list[str]:
    return [season_from_start(y) for y in range(first, last + 1)]


def true_shooting(pts, fga, fta):
    """True shooting %: points per shooting attempt, scaled so it reads like a FG%.

    TS% = PTS / (2 x (FGA + 0.44 x FTA)). The 0.44 turns free throws into
    "shooting possessions" (two free throws ~ one shot; and-ones and
    technicals make it a bit less than 0.5). Unlike FG%, it rewards 3s and
    free throws. League average is around 0.56-0.58 in recent seasons.
    Works on single numbers or whole pandas columns; blank when no shots.
    """
    attempts = 2 * (fga + 0.44 * fta)
    if isinstance(attempts, pd.Series):
        return (pts / attempts).where(attempts > 0)
    return pts / attempts if attempts > 0 else None


# ---------------------------------------------------------------------------
# Stage 1: download (polite, cached, restartable)
# ---------------------------------------------------------------------------

def fetch_season_measure(season: str, measure: str) -> pd.DataFrame:
    """Download one season of one measure ('base' or 'advanced') for every player.

    The import is inside the function so the tests (and any machine that
    can't reach stats.nba.com) never need it.
    """
    from nba_api.stats.endpoints import leaguedashplayerstats

    response = leaguedashplayerstats.LeagueDashPlayerStats(
        season=season,
        season_type_all_star="Regular Season",   # regular season only (D27)
        timeout=60,
        **STATS_MEASURES[measure],
    )
    return response.get_data_frames()[0]


def raw_path(season: str, measure: str, raw_dir: Path = STATS_RAW_DIR) -> Path:
    return Path(raw_dir) / f"{season}_{measure}.csv"


def download_stats(seasons: list[str], raw_dir: Path = STATS_RAW_DIR, refresh: bool = False,
                   fetch: Callable[[str, str], pd.DataFrame] = fetch_season_measure,
                   pause_seconds: float = PAUSE_SECONDS, max_attempts: int = MAX_ATTEMPTS,
                   first_wait: float = 5.0, sleep=time.sleep) -> dict[str, str]:
    """Download every (season, measure) CSV that isn't saved yet.

    Same manners as step 2: a pause between downloads, retries with a
    doubling wait (5s, 10s, 20s) when the site hiccups, and one failure
    doesn't stop the rest. Returns {'2015-16 base': outcome}.
    """
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, str] = {}
    need_pause = False
    for season in seasons:
        for measure in STATS_MEASURES:
            key, dest = f"{season} {measure}", raw_path(season, measure, raw_dir)
            if dest.exists() and not refresh:
                results[key] = "saved earlier"
                continue
            if need_pause:
                sleep(pause_seconds)
            need_pause = True

            wait = first_wait
            for attempt in range(1, max_attempts + 1):
                try:
                    df = fetch(season, measure)
                    break
                except Exception as err:   # timeouts, connection resets, bad JSON ...
                    if attempt == max_attempts:
                        df = None
                        results[key] = f"FAILED: {type(err).__name__}: {err}"
                        print(f"{key}: FAILED after {max_attempts} tries ({err})")
                    else:
                        print(f"  {key}: attempt {attempt} failed ({type(err).__name__}). "
                              f"Waiting {wait:.0f}s and retrying...")
                        sleep(wait)
                        wait *= 2
            if df is None:
                continue
            # Write to a temporary name first, then rename: a run killed
            # mid-write never leaves a half-written file that looks finished.
            tmp = dest.with_suffix(".part")
            df.to_csv(tmp, index=False, encoding="utf-8-sig")
            tmp.replace(dest)
            results[key] = f"downloaded {len(df)} players"
            print(f"{key}: downloaded {len(df)} players")
    return results


def read_raw_stats(raw_dir: Path = STATS_RAW_DIR, seasons: list[str] | None = None
                   ) -> dict[str, dict[str, pd.DataFrame]]:
    """Read the saved CSVs: {'2015-16': {'base': df, 'advanced': df}}.

    A season is only returned if BOTH of its files are there.
    """
    seasons = seasons or all_seasons()
    out = {}
    for season in seasons:
        paths = {m: raw_path(season, m, raw_dir) for m in STATS_MEASURES}
        if all(p.exists() for p in paths.values()):
            out[season] = {m: pd.read_csv(p, encoding="utf-8-sig") for m, p in paths.items()}
    return out


# ---------------------------------------------------------------------------
# Stage 2: player_seasons
# ---------------------------------------------------------------------------

# nba_api's column names -> ours.
BASE_COLUMNS = {
    "PLAYER_ID": "player_id", "TEAM_ID": "team_id", "TEAM_ABBREVIATION": "team_abbreviation",
    "AGE": "age", "GP": "gp", "MIN": "min", "FGM": "fgm", "FGA": "fga", "FG3M": "fg3m",
    "FG3A": "fg3a", "FTM": "ftm", "FTA": "fta", "OREB": "oreb", "DREB": "dreb", "REB": "reb",
    "AST": "ast", "STL": "stl", "BLK": "blk", "TOV": "tov", "PF": "pf", "PTS": "pts",
    "PLUS_MINUS": "plus_minus",
}
ADVANCED_COLUMNS = {
    "PLAYER_ID": "player_id", "USG_PCT": "usg_pct", "AST_PCT": "ast_pct", "REB_PCT": "reb_pct",
    "OREB_PCT": "oreb_pct", "DREB_PCT": "dreb_pct", "TM_TOV_PCT": "tov_pct",
    "OFF_RATING": "off_rating", "DEF_RATING": "def_rating", "NET_RATING": "net_rating",
    "PACE": "pace", "POSS": "poss", "PIE": "pie", "TS_PCT": "nba_ts_pct",
}
PLAYER_SEASON_COLUMNS = (
    ["player_id", "season", "team_id", "team_abbreviation", "age"]
    + [c for c in BASE_COLUMNS.values() if c not in ("player_id", "team_id", "team_abbreviation", "age")]
    + ["ts_pct", "efg_pct"]
    + [c for c in ADVANCED_COLUMNS.values() if c not in ("player_id", "nba_ts_pct")]
    + ["nba_ts_pct"]
)


def _pick(raw: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Keep and rename the columns we use. A column the NBA didn't send comes
    back blank instead of crashing, and the data checks will point it out."""
    out = pd.DataFrame({ours: raw[theirs] if theirs in raw.columns else pd.NA
                        for theirs, ours in mapping.items()})
    return out


def tidy_season(season: str, base: pd.DataFrame, advanced: pd.DataFrame) -> pd.DataFrame:
    """One season's base + advanced tables -> one row per player, our columns."""
    b = _pick(base, BASE_COLUMNS)
    a = _pick(advanced, ADVANCED_COLUMNS)
    df = b.merge(a, on="player_id", how="left")   # every base row kept, even with no advanced row
    df.insert(1, "season", season)
    df["ts_pct"] = true_shooting(df["pts"], df["fga"], df["fta"]).round(4)
    df["efg_pct"] = ((df["fgm"] + 0.5 * df["fg3m"]) / df["fga"]).where(df["fga"] > 0).round(4)
    return df[PLAYER_SEASON_COLUMNS]


def build_player_seasons(raw: dict[str, dict[str, pd.DataFrame]], player_ids: set[int]) -> pd.DataFrame:
    """Every season stacked into one table, our drafted players only."""
    parts = [tidy_season(s, t["base"], t["advanced"]) for s, t in sorted(raw.items())]
    if not parts:
        return pd.DataFrame(columns=PLAYER_SEASON_COLUMNS)
    df = pd.concat(parts, ignore_index=True)
    return df[df["player_id"].isin(player_ids)].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Stage 3: rookie_production
# ---------------------------------------------------------------------------

SUM_COLS = ["gp", "min", "pts", "reb", "ast", "stl", "blk", "tov", "fga", "fta", "fg3m", "plus_minus"]
WEIGHTED_COLS = ["usg_pct", "pie", "net_rating"]   # averaged, weighted by minutes


def rookie_windows(picks: pd.DataFrame, verdicts: pd.DataFrame) -> pd.DataFrame:
    """Which seasons count as each pick's rookie deal (D28).

    picks: player_id, draft_year. verdicts: step 3's second_contracts
    (player_id, rookie_first_season, rookie_last_season).

    Use step 3's rookie deal when there is one, so salary and production
    cover the SAME seasons. A player with no NBA salary at all gets the
    4 seasons after his draft (2015 pick -> 2015-16 to 2018-19), so he still
    has a row: his zeros are part of what that pick slot produces.
    """
    v = verdicts.set_index("player_id") if not verdicts.empty else pd.DataFrame()
    rows = []
    for pick in picks.itertuples():
        first = last = None
        if pick.player_id in v.index:
            first = v.at[pick.player_id, "rookie_first_season"]
            last = v.at[pick.player_id, "rookie_last_season"]
        if isinstance(first, str) and isinstance(last, str):
            rows.append((pick.player_id, first, last, "salary"))
        else:
            rows.append((pick.player_id, season_from_start(pick.draft_year),
                         season_from_start(pick.draft_year + ROOKIE_DEAL_SEASONS - 1), "draft"))
    return pd.DataFrame(rows, columns=["player_id", "window_first", "window_last", "window_source"])


def build_rookie_production(windows: pd.DataFrame, seasons: pd.DataFrame) -> pd.DataFrame:
    """Sum each player's seasons inside his rookie window into one row."""
    rows = []
    by_player = {pid: g for pid, g in seasons.groupby("player_id")} if not seasons.empty else {}
    for w in windows.itertuples():
        g = by_player.get(w.player_id)
        if g is not None:
            g = g[g["season"].isin(seasons_between(w.window_first, w.window_last))]
        row = {"player_id": w.player_id, "window_first": w.window_first,
               "window_last": w.window_last, "window_source": w.window_source}
        if g is None or g.empty or g["gp"].sum() == 0:
            row.update({"seasons_played": 0, **{c: 0 for c in SUM_COLS}})
            rows.append(row)
            continue
        totals = {c: g[c].sum() for c in SUM_COLS}
        minutes = totals["min"]
        per36 = (lambda x: round(36 * x / minutes, 2)) if minutes > 0 else (lambda x: None)
        row.update(totals)
        row.update({
            "seasons_played": int((g["gp"] > 0).sum()),
            "mpg": round(minutes / totals["gp"], 1),
            "pts_per36": per36(totals["pts"]), "reb_per36": per36(totals["reb"]),
            "ast_per36": per36(totals["ast"]),
            "ts_pct": (None if (ts := true_shooting(totals["pts"], totals["fga"], totals["fta"])) is None
                       else round(ts, 4)),
        })
        # Minute-weighted average: a 2,000-minute season counts 20 times more
        # than a 100-minute one, so a hot two-week cameo can't dominate.
        for c in WEIGHTED_COLS:
            ok = g[c].notna() & (g["min"] > 0)
            row[c] = (round(float((g.loc[ok, c] * g.loc[ok, "min"]).sum() / g.loc[ok, "min"].sum()), 4)
                      if ok.any() else None)
        rows.append(row)
    cols = (["player_id", "window_first", "window_last", "window_source", "seasons_played"] + SUM_COLS
            + ["mpg", "pts_per36", "reb_per36", "ast_per36", "ts_pct"] + WEIGHTED_COLS)
    return pd.DataFrame(rows).reindex(columns=cols)


# ---------------------------------------------------------------------------
# Stage 4: settle step 3's 'data_gap' verdicts
# ---------------------------------------------------------------------------

FIX_COLUMNS = ["player_id", "verdict_before", "verdict_after", "evidence"]


def settle_data_gaps(gaps: pd.DataFrame, seasons: pd.DataFrame, loaded: set[str]) -> pd.DataFrame:
    """Use games played to settle verdicts the salary data couldn't (D29).

    gaps: second_contracts rows whose verdict is 'data_gap'
          (player_id, rookie_last_season).
    seasons: player_seasons. loaded: seasons whose stats we have.

    Step 3 looked for pay in the 2 seasons after the rookie deal and found
    none, but one of those seasons (2024-25) is missing from the salary
    source. Games settle it:
      * played in either season -> 'played_pay_unknown': he was in the NBA
        (and so was paid), but we don't know how much, so no tier. Adding
        his pay to reference/salary_additions.csv gives him a real tier.
      * no games in either, and we have stats for both -> 'out_of_league'.
      * otherwise left as 'data_gap'.
    """
    rows = []
    for g in gaps.itertuples():
        after = season_start(g.rookie_last_season)
        look = [season_from_start(after + 1), season_from_start(after + 2)]
        mine = seasons[(seasons["player_id"] == g.player_id) & seasons["season"].isin(look)
                       & (seasons["gp"] > 0)].sort_values("season")
        if not mine.empty:
            first = mine.iloc[0]
            rows.append((g.player_id, "data_gap", "played_pay_unknown",
                         f"{int(first.gp)} games in {first.season} ({first.team_abbreviation})",
                         first.season))
        elif all(s in loaded for s in look):
            rows.append((g.player_id, "data_gap", "out_of_league",
                         f"0 games in {look[0]} and {look[1]}", None))
    # next_season isn't saved in verdict_fixes; it's copied into second_contracts.
    return pd.DataFrame(rows, columns=FIX_COLUMNS + ["next_season"])


def apply_verdict_fixes(conn: sqlite3.Connection, undo_previous: bool = True) -> pd.DataFrame:
    """Settle 'data_gap' verdicts in second_contracts using player_seasons.

    Safe to run again and again, and after step 3 rebuilds its tables:
      1. undo the fixes from last time (only where the verdict is still what
         we set it to; a real salary added since then wins). Step 3 passes
         undo_previous=False: it has just rebuilt second_contracts from
         scratch, so there is nothing to undo,
      2. work the fixes out again from the current data,
      3. save them to verdict_fixes and apply them.
    Returns the fixes. Does nothing if there are no stats yet.
    """
    loaded = {r[0] for r in conn.execute("SELECT DISTINCT season FROM player_seasons")}
    if not loaded:
        return pd.DataFrame(columns=FIX_COLUMNS + ["next_season"])
    with conn:   # one transaction
        if undo_previous:
            conn.execute("""
                UPDATE second_contracts SET verdict = 'data_gap', next_season = NULL
                WHERE player_id IN (SELECT player_id FROM verdict_fixes f
                                    WHERE f.verdict_after = second_contracts.verdict)""")
        conn.execute("DELETE FROM verdict_fixes")
        gaps = pd.read_sql_query(
            "SELECT player_id, rookie_last_season FROM second_contracts "
            "WHERE verdict = 'data_gap' AND rookie_last_season IS NOT NULL", conn)
        seasons = pd.read_sql_query(
            "SELECT player_id, season, gp, team_abbreviation FROM player_seasons", conn)
        fixes = settle_data_gaps(gaps, seasons, loaded)
        for f in fixes.itertuples():
            conn.execute("INSERT INTO verdict_fixes VALUES (?, ?, ?, ?)",
                         (int(f.player_id), f.verdict_before, f.verdict_after, f.evidence))
            # For a player who played, record WHICH season (his pay and team stay blank).
            conn.execute("UPDATE second_contracts SET verdict = ?, next_season = ? WHERE player_id = ?",
                         (f.verdict_after, f.next_season, int(f.player_id)))
    return fixes


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------

def _as_rows(df: pd.DataFrame) -> list[tuple]:
    """Plain Python values for SQLite: None for blanks, int/float not numpy types."""
    return [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row)
            for row in df.itertuples(index=False)]


def build_stats_tables(conn: sqlite3.Connection, raw: dict[str, dict[str, pd.DataFrame]]
                       ) -> dict[str, pd.DataFrame]:
    """Stages 2-4 plus saving. player_seasons and rookie_production are
    emptied and refilled in one transaction, like the step 3 tables (D24)."""
    picks = pd.read_sql_query("SELECT player_id, draft_year FROM draft_picks", conn)
    if picks.empty:
        raise RuntimeError("No draft picks in the database. Run scripts/load_draft_classes.py first.")
    verdicts = pd.read_sql_query(
        "SELECT player_id, rookie_first_season, rookie_last_season FROM second_contracts", conn)

    seasons = build_player_seasons(raw, set(picks["player_id"]))
    production = build_rookie_production(rookie_windows(picks, verdicts), seasons)

    with conn:
        conn.execute("DELETE FROM rookie_production")
        conn.execute("DELETE FROM player_seasons")
        placeholders = ", ".join("?" for _ in PLAYER_SEASON_COLUMNS)
        conn.executemany(f"INSERT INTO player_seasons ({', '.join(PLAYER_SEASON_COLUMNS)}) "
                         f"VALUES ({placeholders})", _as_rows(seasons))
        cols = list(production.columns)
        conn.executemany(f"INSERT INTO rookie_production ({', '.join(cols)}) "
                         f"VALUES ({', '.join('?' for _ in cols)})", _as_rows(production))

    fixes = apply_verdict_fixes(conn)
    return {"player_seasons": seasons, "rookie_production": production, "verdict_fixes": fixes}
