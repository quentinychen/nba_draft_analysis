"""Step 9: a steal-and-bust watch for players drafted 2021-2025.

The question: analysis 1 found that a player's first two NBA seasons tell
you more about his career than his draft slot does. So for players drafted
since our study ended, who already looks like a steal, and who looks like
Anthony Bennett?

The big picture:

  1. DRAFTS 2021-2025: downloaded from stats.nba.com like step 2 and kept
     as CSVs in data/raw/, but NOT added to draft_picks, so steps 2-8 keep
     studying 2010-2020 only (D52).
  2. EARLY NUMBERS for those players from the stats files step 4 already
     saved (every NBA player, every season), using the same rules as
     analysis 1: first two NBA seasons, 500+ minutes.
  3. SCORE each one against HISTORY: his early score is the average of
     where his five numbers would rank among the 438 qualified 2010-2020
     picks (D53). A 2024 rookie isn't graded on a curve against his own
     class.
  4. COMPARE: the 3 historical players whose early numbers were most like
     his (his "comps"), how close he is to the three bust benchmarks
     (Bennett #1, Wiseman #2, Okafor #3, D54), and what happened to
     players with his score from his part of the draft.
  5. CHECK: the 2021-2023 classes have already played seasons 3+, so we
     can see whether their early scores were right: a test on players the
     method never saw.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from nba_draft.config import (
    EARLY_MIN_MINUTES, EARLY_SCORE_PARTS, PAUSE_SECONDS, RAW_DIR,
)
from nba_draft.signals import (
    PICK_RANGES, add_early_score, add_outcome_labels, build_signal_table, early_profile,
    load_signal_inputs, spearman,
)

# The three top-3 picks of 2010-2020 with the weakest seasons 3-6 (D54).
BUST_BENCHMARKS = ["Anthony Bennett", "James Wiseman", "Jahlil Okafor"]

# Zones for the watch list, by early score (0-100) (D55). From analysis 1:
# nobody in the bottom fifth (about 25 and under) became a star, and the
# top fifth (about 70 and up) became starters 60-88% of the time.
BUST_ZONE_MAX = 25
STEAL_ZONE_MIN = 70


# ---------------------------------------------------------------------------
# 1. Draft classes 2021-2025 (raw CSVs only)
# ---------------------------------------------------------------------------

def load_watch_drafts(years: list[int], raw_dir: Path = RAW_DIR, fetch=None,
                      pause_seconds: float = PAUSE_SECONDS, sleep=time.sleep) -> pd.DataFrame:
    """Each draft class from data/raw/draft_<year>.csv, downloading any that are missing."""
    from nba_draft.fetch_draft import fetch_draft_class, fetch_with_retries, save_raw_csv

    fetch = fetch or fetch_draft_class
    parts, downloaded = [], False
    for year in years:
        path = Path(raw_dir) / f"draft_{year}.csv"
        if path.exists():
            parts.append(pd.read_csv(path, encoding="utf-8-sig"))
            continue
        if downloaded:
            sleep(pause_seconds)
        df = fetch_with_retries(year, fetch=fetch, sleep=sleep)
        save_raw_csv(df, year, raw_dir)
        downloaded = True
        print(f"{year} draft: downloaded {len(df)} picks")
        parts.append(df)
    out = pd.concat(parts, ignore_index=True)
    return out


# ---------------------------------------------------------------------------
# 2-3. Early numbers, scored against history
# ---------------------------------------------------------------------------

def percentile_against(history: pd.Series, values: pd.Series) -> pd.Series:
    """Where each value would rank among `history`, 0-1 (ties count half).

    Example: if a rookie's PIE is higher than 70% of the 2010-2020 players'
    and equal to 2%, he gets 0.71.
    """
    h = np.sort(history.dropna().to_numpy())
    if len(h) == 0:
        return pd.Series(np.nan, index=values.index)
    below = np.searchsorted(h, values.to_numpy(), side="left")
    upto = np.searchsorted(h, values.to_numpy(), side="right")
    pct = (below + upto) / 2 / len(h)
    return pd.Series(np.where(values.isna(), np.nan, pct), index=values.index)


def score_against_history(history: pd.DataFrame, current: pd.DataFrame,
                          parts=EARLY_SCORE_PARTS) -> pd.DataFrame:
    """Add early_score (0-100) to `current`, ranked against qualified historical players."""
    hist = history[history["early_min"] >= EARLY_MIN_MINUTES]
    cur = current.copy()
    for p in parts:
        cur[f"{p}_pctile"] = percentile_against(hist[p], cur[p])
    qualified = cur["early_min"] >= EARLY_MIN_MINUTES
    cur["early_score"] = np.where(qualified, cur[[f"{p}_pctile" for p in parts]].mean(axis=1) * 100,
                                  np.nan)
    return cur


def closest_comps(history: pd.DataFrame, player: pd.Series, parts=EARLY_SCORE_PARTS,
                  n: int = 3, among: pd.Series | None = None) -> pd.DataFrame:
    """The `n` historical players whose early numbers were most like `player`'s.

    "Like" = closest in percentile terms across the five parts (straight-line
    distance), so a 0.10 gap in PIE counts the same as a 0.10 gap in FT%.
    Percentiles are always taken among all qualified 2010-2020 players;
    `among` (True/False per history row) limits who can be returned, e.g.
    to the bust benchmarks only.
    """
    hist = history[history["early_min"] >= EARLY_MIN_MINUTES].copy()
    hp = pd.DataFrame({p: percentile_against(hist[p], hist[p]) for p in parts})   # same scale as `me`
    me = np.array([percentile_against(hist[p], pd.Series([player[p]])).iloc[0] for p in parts])
    hist["distance"] = np.sqrt(((hp.to_numpy() - me) ** 2).sum(axis=1))
    if among is not None:
        hist = hist[among.reindex(hist.index, fill_value=False)]
    return hist.nsmallest(n, "distance")


def zone(score: float, pick: int) -> str:
    """A plain label for the watch list (D55)."""
    if pd.isna(score):
        return "not enough minutes yet"
    if score <= BUST_ZONE_MAX:
        return "bust warning" if pick <= 14 else "struggling"
    if score >= STEAL_ZONE_MIN:
        return "steal watch" if pick >= 15 else "living up to it"
    return "in between"


def history_rates(history: pd.DataFrame) -> pd.DataFrame:
    """% star / starter / washed out by pick range and score band, from 2010-2020."""
    h = history[history["early_score"].notna()].copy()
    h["band"] = pd.cut(h["early_score"], [0, 25, 45, 55, 70, 101], right=False,
                       labels=["0-25", "25-45", "45-55", "55-70", "70+"])
    rows = []
    for lo, hi, label in PICK_RANGES:
        part = h[h["overall_pick"].between(lo, hi)]
        g = part.groupby("band", observed=True)
        t = pd.DataFrame({"players": g.size(), "star": g["star"].mean() * 100,
                          "starter": g["starter"].mean() * 100,
                          "washed_out": g["washed_out"].mean() * 100}).round(0)
        t.insert(0, "picks", label)
        rows.append(t.reset_index())
    return pd.concat(rows, ignore_index=True)


def pick_range_label(pick: int) -> str:
    for lo, hi, label in PICK_RANGES:
        if lo <= pick <= hi:
            return label
    return PICK_RANGES[-1][2]


def score_band(score: float) -> str | None:
    if pd.isna(score):
        return None
    for lo, hi, label in [(0, 25, "0-25"), (25, 45, "25-45"), (45, 55, "45-55"),
                          (55, 70, "55-70"), (70, 101, "70+")]:
        if lo <= score < hi:
            return label
    return None


def build_watch_list(history: pd.DataFrame, picks: pd.DataFrame, seasons: pd.DataFrame,
                     last_season_start: int, parts=EARLY_SCORE_PARTS,
                     standings: pd.DataFrame | None = None, team_adj: dict | None = None
                     ) -> pd.DataFrame:
    """Every 2021-2025 pick with his early numbers, score, zone, comps and history's odds.

    `seasons` is player_seasons-shaped (every NBA player). Only completed
    seasons (starting no later than `last_season_start`) are used.
    """
    seasons = seasons[seasons["season"].str[:4].astype(int) <= last_season_start]
    prof = early_profile(seasons[seasons["player_id"].isin(picks["player_id"])], picks)
    cur = picks[["player_id", "player_name", "draft_year", "overall_pick"]].merge(
        prof, on="player_id", how="left")
    cur["seasons_counted"] = cur["player_id"].map(
        seasons[seasons["player_id"].isin(picks["player_id"])].groupby("player_id").size()
        .clip(upper=2)).fillna(0).astype(int)
    if team_adj is not None:   # step 15: minutes adjusted for team quality (D63)
        from nba_draft.team_adjust import add_adjusted_minutes, early_team_win
        cur = cur.merge(early_team_win(seasons, standings), on="player_id", how="left")
        cur = add_adjusted_minutes(cur, team_adj)
    cur = score_against_history(history, cur, parts)
    cur["zone"] = [zone(s, p) for s, p in zip(cur["early_score"], cur["overall_pick"])]

    rates = history_rates(history).set_index(["picks", "band"])
    comps, bust_like, star, starter = [], [], [], []
    is_bench = history["player_name"].isin(BUST_BENCHMARKS)
    for _, row in cur.iterrows():
        if pd.isna(row["early_score"]):
            comps.append(""); bust_like.append(""); star.append(np.nan); starter.append(np.nan)
            continue
        c = closest_comps(history, row, parts)
        comps.append(", ".join(f"{r.player_name} (#{r.overall_pick} {r.draft_year})"
                               for r in c.itertuples()))
        # The nearest bust benchmark, by the same distance as the comps.
        near = closest_comps(history, row, parts, n=1, among=is_bench)
        bust_like.append(f"{near.iloc[0]['player_name']} ({near.iloc[0]['distance']:.2f})"
                         if len(near) else "")
        key = (pick_range_label(row["overall_pick"]), score_band(row["early_score"]))
        star.append(rates["star"].get(key, np.nan))
        starter.append(rates["starter"].get(key, np.nan))
    cur["closest_comps"] = comps
    cur["nearest_bust_benchmark"] = bust_like
    cur["history_star_pct"] = star
    cur["history_starter_pct"] = starter
    return cur


# ---------------------------------------------------------------------------
# 4. Bust benchmarks: what the busts looked like at every stage
# ---------------------------------------------------------------------------

def top_pick_profiles(conn: sqlite3.Connection, history: pd.DataFrame, top: int = 3) -> pd.DataFrame:
    """Every top-`top` pick 2010-2020: college, combine and early NBA numbers, then outcome.

    College and combine come from steps 7-8 if those tables are filled;
    otherwise those columns are blank.
    """
    h = history[history["overall_pick"] <= top][
        ["player_id", "player_name", "draft_year", "overall_pick", "early_score", "pie", "ts_pct",
         "ft_pct", "plus_minus_100", "later_min", "later_impact_pctile", "verdict"]]
    extra = []
    for sql in [
        "SELECT m.player_id, c.bpm AS col_bpm, c.ft_pct AS col_ft, "
        "c.ast / NULLIF(c.tov, 0) AS col_ast_tov FROM college_matches m "
        "JOIN college_player_seasons c ON c.torvik_id = m.torvik_id AND c.season = m.final_season",
        "SELECT player_id, wingspan - height_wo_shoes AS ape_index, lane_agility_time "
        "FROM combine_measurements",
    ]:
        try:
            extra.append(pd.read_sql(sql, conn).drop_duplicates("player_id"))
        except Exception:   # the step 7/8 table isn't there yet
            pass
    for e in extra:
        h = h.merge(e, on="player_id", how="left")
    h["benchmark"] = np.where(h["player_name"].isin(BUST_BENCHMARKS), "BUST", "")
    return h.drop(columns=["player_id"]).sort_values("later_impact_pctile")


# ---------------------------------------------------------------------------
# 5. Check on players the method never saw
# ---------------------------------------------------------------------------

def out_of_sample_check(watch: pd.DataFrame, seasons: pd.DataFrame, last_season_start: int
                        ) -> tuple[pd.DataFrame, float, int]:
    """For classes that have played seasons 3+: minutes per season since, vs early score.

    Returns (table, Spearman correlation, players). A positive correlation
    means the early score also worked on players drafted after 2020.
    """
    s = seasons.merge(watch[["player_id", "draft_year"]], on="player_id")
    s["year"] = s["season"].str[:4].astype(int) - s["draft_year"] + 1
    s = s[(s["year"] >= 3) & (s["season"].str[:4].astype(int) <= last_season_start)]
    later = s.groupby("player_id")["min"].sum()
    w = watch[watch["early_score"].notna()].copy()
    w["seasons_since"] = (last_season_start - (w["draft_year"] + 2) + 1).clip(lower=0)
    w = w[w["seasons_since"] > 0]
    w["later_min_per_season"] = w["player_id"].map(later).fillna(0) / w["seasons_since"]
    if len(w) < 10:
        return w, float("nan"), len(w)
    return w, spearman(w["early_score"], w["later_min_per_season"]), len(w)


def build_history(conn: sqlite3.Connection) -> pd.DataFrame:
    """The 2010-2020 picks with early numbers, score and outcome (analysis 1)."""
    picks, seasons = load_signal_inputs(conn)
    return add_outcome_labels(add_early_score(build_signal_table(picks, seasons)))
