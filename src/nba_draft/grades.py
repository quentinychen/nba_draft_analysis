"""Step 5: what each pick slot usually produces, and a grade for every pick.

The big picture:

  1. GATHER one row per pick: where he was taken, what he did on his rookie
     deal (step 4), what he was paid on it and what the market paid him
     next (step 3).
  2. SCORE production on an absolute 0-100 scale that means the same thing
     for pick 1 and pick 60, from three parts (D33):
        minutes per season (40%), PIE (40%), true shooting % (20%).
  3. COMPARE every player with the players drafted around him: everyone in
     a band of 5 pick slots centred on his own, across all 11 drafts (D32).
     A grade is "the share of that group he did better than". This is done
     three times:
        production  - did he produce more than picks like him usually do?
        market      - did the league pay him more than picks like him? (D35)
        value       - production per 1% of the salary cap he cost (D36)
  4. BASELINES: the same bands summed up per pick slot (what a #12 pick
     usually gives you), saved as pick_baselines for the app and the docs.

Every function after the database read takes a table and gives a table, so
the tests in tests/test_grades.py run on made-up players.
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from nba_draft.config import (
    AVERAGE_PIE, COMPARISON_SLOTS, FLAG_MIN_MARKET_RUNG, FLAG_MIN_PRODUCTION_SCORE, GRADE_CUTOFFS,
    MARKET_GAP_FLAG, MARKET_LADDER,
    MIN_COST_CAP_PCT_PER_SEASON, MIN_MINUTES_FOR_RATES, PRODUCTION_WEIGHTS,
)
from nba_draft.stats import season_start

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def comparison_band(pick: int, last_pick: int = 60, width: int = COMPARISON_SLOTS) -> tuple[int, int]:
    """The pick slots a player is compared with (D32).

    Centred on his own pick: #12 -> (10, 14). At the edges the band slides
    inward so it keeps its width: #1 -> (1, 5), #60 -> (56, 60).
    """
    half = width // 2
    first = min(max(pick - half, 1), max(last_pick - width + 1, 1))
    return first, min(first + width - 1, last_pick)


def share_beaten(value, others: pd.Series) -> float | None:
    """The % of `others` that `value` is better than; ties count half.

    This is a percentile: 80 means "better than 80% of the group". Ties
    count half so that, say, two players who both never played aren't
    graded as beating each other. Blank (None) when there's nothing to
    compare: no value, or an empty group.
    """
    others = others.dropna()
    if value is None or pd.isna(value) or others.empty:
        return None
    below = (others < value).sum()
    equal = (others == value).sum()
    return round(100 * (below + 0.5 * equal) / len(others), 1)


def letter(pct) -> str | None:
    """80+ -> A, 60+ -> B, 40+ -> C, 20+ -> D, below 20 -> F."""
    if pct is None or pd.isna(pct):
        return None
    for cutoff, grade in GRADE_CUTOFFS:
        if pct >= cutoff:
            return grade
    return "F"


def share_below(series: pd.Series) -> pd.Series:
    """Each value's share (0-1) of the OTHER values that are strictly lower.

    Used to put the three production parts on the same 0-1 scale. Blanks get
    0: a player with no PIE (under 500 minutes) gets nothing for PIE.
    "Strictly lower" means the many players with 0 minutes all get 0.
    """
    valid = series.dropna()
    n = len(valid)
    if n <= 1:
        return pd.Series(0.0, index=series.index)
    ranks = valid.rank(method="min") - 1          # how many are strictly lower
    return (ranks / (n - 1)).reindex(series.index).fillna(0.0)


# ---------------------------------------------------------------------------
# Stage 1: gather one row per pick
# ---------------------------------------------------------------------------

def load_grade_inputs(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every pick with what steps 3 and 4 worked out about him."""
    df = pd.read_sql_query(
        """
        SELECT d.player_id, d.draft_year, d.overall_pick, p.player_name,
               r.window_first, r.window_last, r.min, r.pie, r.ts_pct,
               s.verdict,
               (SELECT SUM(c.cap_share) FROM rookie_contracts c
                 WHERE c.player_id = d.player_id) AS rookie_cap_share
        FROM draft_picks d
        JOIN players p USING (player_id)
        LEFT JOIN rookie_production r USING (player_id)
        LEFT JOIN second_contracts s USING (player_id)
        ORDER BY d.draft_year, d.overall_pick
        """,
        conn,
    )
    if df.empty:
        raise RuntimeError("No draft picks in the database. Run steps 2-4 first.")
    if df["window_first"].isna().all():
        raise RuntimeError("rookie_production is empty. Run scripts/load_stats.py (step 4) first.")
    return df


# ---------------------------------------------------------------------------
# Stage 2: an absolute production score (same scale for every pick)
# ---------------------------------------------------------------------------

def add_production_score(df: pd.DataFrame) -> pd.DataFrame:
    """Adds min_per_season, pie_used, ts_used and production_score (0-100).

    Minutes are PER SEASON of the rookie deal, not a total, because
    second-round deals are often 2-3 seasons and first-round deals 4. A total
    would mark a second-rounder down just for having a shorter contract (D33).
    """
    out = df.copy()
    seasons = (out["window_last"].map(season_start) - out["window_first"].map(season_start) + 1)
    out["seasons_in_deal"] = seasons.astype(int)
    out["min"] = out["min"].fillna(0.0)
    out["min_per_season"] = (out["min"] / out["seasons_in_deal"]).round(1)

    # PIE and TS% only count with enough minutes to mean something (D34).
    qualified = out["min"] >= MIN_MINUTES_FOR_RATES
    out["pie_used"] = out["pie"].where(qualified)
    out["ts_used"] = out["ts_pct"].where(qualified)

    parts = {
        "min_per_season": share_below(out["min_per_season"]),
        "pie": share_below(out["pie_used"]),
        "ts_pct": share_below(out["ts_used"]),
    }
    score = sum(PRODUCTION_WEIGHTS[name] * part for name, part in parts.items())
    out["production_score"] = (100 * score).round(1)

    # Impact minutes, for production per dollar (D36): minutes scaled by how
    # good he was. An average player (PIE .10) earns 1 per minute. Players
    # under 500 minutes get 0, the same rule as above; negative PIE counts as 0.
    pie_for_impact = out["pie_used"].clip(lower=0).fillna(0.0)
    out["impact_minutes"] = (out["min"] * pie_for_impact / AVERAGE_PIE).round(0)
    return out


# ---------------------------------------------------------------------------
# Stage 3: compare every player with the picks around him
# ---------------------------------------------------------------------------

def add_market_and_value(df: pd.DataFrame) -> pd.DataFrame:
    """Adds market_rung, rookie_cap_pct and value_per_cap."""
    out = df.copy()
    out["market_verdict"] = out["verdict"]
    out["market_rung"] = out["verdict"].map(MARKET_LADDER)   # blank if not on the ladder
    # Rookie pay as % of the cap, added up over the deal: 4 seasons at 2% = 8.
    # Blank for a player never paid: no cost, so no "per dollar".
    out["rookie_cap_pct"] = (100 * out["rookie_cap_share"]).round(2)
    out.loc[~(out["rookie_cap_pct"] > 0), "rookie_cap_pct"] = None
    # The cost used for "per dollar" never goes below about a minimum salary
    # per season (D36), so two-way contracts don't produce silly ratios.
    floor = MIN_COST_CAP_PCT_PER_SEASON * out["seasons_in_deal"]
    out["cost_cap_pct"] = out["rookie_cap_pct"].where(out["rookie_cap_pct"].isna(),
                                                      out["rookie_cap_pct"].clip(lower=floor))
    out["value_per_cap"] = (out["impact_minutes"] / out["cost_cap_pct"]).round(1)
    return out


def grade_against_band(df: pd.DataFrame) -> pd.DataFrame:
    """For each player: what share of the players drafted in his band did he beat?

    The player himself is left out of his own group. Done for production,
    market and value; each gets a 0-100 percentile and a letter.
    """
    out = df.copy()
    last_pick = int(out["overall_pick"].max())
    bands = out["overall_pick"].apply(lambda p: comparison_band(int(p), last_pick))
    out["band_first"] = bands.str[0]
    out["band_last"] = bands.str[1]

    for measure, prefix in [("production_score", "production"), ("market_rung", "market"),
                            ("value_per_cap", "value")]:
        pcts = []
        for row in out.itertuples():
            in_band = out["overall_pick"].between(row.band_first, row.band_last)
            group = out.loc[in_band & (out["player_id"] != row.player_id), measure]
            pcts.append(share_beaten(getattr(row, measure), group))
        out[f"{prefix}_pct"] = pcts
        out[f"{prefix}_grade"] = out[f"{prefix}_pct"].map(letter)

    out["market_vs_production"] = out.apply(_market_vs_production, axis=1)
    return out


def _market_vs_production(row) -> str | None:
    """Did the market pay him about what his production said? (D37)"""
    if pd.isna(row["market_pct"]):
        return None
    # Both grades are "vs the picks around him", so they can be compared
    # directly: a gap of 40+ points is a real disagreement.
    gap = row["market_pct"] - row["production_pct"]
    if gap <= -MARKET_GAP_FLAG and row["production_score"] >= FLAG_MIN_PRODUCTION_SCORE:
        return "paid_less_than_produced"
    if gap >= MARKET_GAP_FLAG and row["market_rung"] >= FLAG_MIN_MARKET_RUNG:
        return "paid_more_than_produced"
    return "agrees"


# ---------------------------------------------------------------------------
# Stage 4: what each pick slot usually produces
# ---------------------------------------------------------------------------

def build_baselines(graded: pd.DataFrame) -> pd.DataFrame:
    """One row per pick slot, summing up everyone in its band (him included)."""
    rows = []
    for pick in sorted(graded["overall_pick"].unique()):
        first, last = comparison_band(int(pick), int(graded["overall_pick"].max()))
        g = graded[graded["overall_pick"].between(first, last)]
        rung = g["market_rung"].dropna()
        rows.append({
            "overall_pick": int(pick), "band_first": first, "band_last": last,
            "players": len(g),
            "pct_qualified": round(100 * (g["min"] >= MIN_MINUTES_FOR_RATES).mean(), 1),
            "median_min_per_season": round(g["min_per_season"].median(), 0),
            "median_pie": _median(g["pie_used"], 4),
            "median_ts_pct": _median(g["ts_used"], 3),
            "median_production": round(g["production_score"].median(), 1),
            "pct_second_deal": round(100 * (rung >= MARKET_LADDER["rotation"]).mean(), 1) if len(rung) else None,
            "pct_out": round(100 * (rung == 0).mean(), 1) if len(rung) else None,
            "median_rookie_cap_pct": _median(g["rookie_cap_pct"], 2),
            "median_value_per_cap": _median(g["value_per_cap"], 1),
        })
    return pd.DataFrame(rows)


def _median(series: pd.Series, digits: int):
    s = series.dropna()
    return round(float(s.median()), digits) if len(s) else None


# ---------------------------------------------------------------------------
# All together, and saving
# ---------------------------------------------------------------------------

GRADE_COLUMNS = [
    "player_id", "draft_year", "overall_pick", "band_first", "band_last", "seasons_in_deal",
    "min_per_season", "pie_used", "ts_used", "production_score", "production_pct",
    "production_grade", "market_verdict", "market_rung", "market_pct", "market_grade",
    "impact_minutes", "rookie_cap_pct", "cost_cap_pct", "value_per_cap", "value_pct", "value_grade",
    "market_vs_production",
]


def grade_picks(inputs: pd.DataFrame) -> pd.DataFrame:
    """Stages 2-3 on a table from load_grade_inputs (or a made-up one in tests)."""
    return grade_against_band(add_market_and_value(add_production_score(inputs)))


def _as_rows(df: pd.DataFrame) -> list[tuple]:
    """Plain Python values for SQLite: None for blanks, int/float not numpy types."""
    return [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row)
            for row in df.itertuples(index=False)]


def build_grade_tables(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    """Work out both tables and save them, replacing any earlier run."""
    graded = grade_picks(load_grade_inputs(conn))
    baselines = build_baselines(graded)
    grades = graded[GRADE_COLUMNS]
    with conn:   # one transaction: either both tables are refilled or neither is
        for name, table in [("rookie_grades", grades), ("pick_baselines", baselines)]:
            conn.execute(f"DELETE FROM {name}")
            cols = list(table.columns)
            conn.executemany(f"INSERT INTO {name} ({', '.join(cols)}) "
                             f"VALUES ({', '.join('?' for _ in cols)})", _as_rows(table))
    return {"graded": graded, "pick_baselines": baselines}
