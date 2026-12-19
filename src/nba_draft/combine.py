"""Step 7: draft combine measurements, and which ones go with a better career.

The big picture:

  1. DOWNLOAD each year's combine results from stats.nba.com
     (DraftCombineStats: measurements + athletic drills in one table), one
     call per combine, saved as data/raw/combine/<year>.csv. A year already
     saved is never downloaded again.
  2. BUILD combine_measurements: every attendee, every year, tidied into
     plain numbers (inches, pounds, seconds).
  3. MATCH each of our 660 picks to his combine row (by NBA player ID) and
     add a few combined numbers: wingspan minus height ("ape index") and
     standing reach + max vertical ("max touch": how high he gets).
  4. ANALYSE the same way as analysis 1: Spearman correlation of each
     measurement with the later outcome (seasons 3-6 after the draft),
     raw and pick-adjusted, and the same split-half check for which ones
     are consistent.

Unlike analysis 1, every pick with a combine row counts here, including
players who never played. A measurement is known before the draft, so a
bust who never played is exactly what it should help predict.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from nba_draft.config import (
    COMBINE_FIRST_YEAR, COMBINE_LAST_YEAR, COMBINE_RAW_DIR, COMBINE_SANE_RANGES, MAX_ATTEMPTS,
    PAUSE_SECONDS,
)
from nba_draft.signals import (
    OUTCOMES, build_signal_table, load_signal_inputs, pick_adjusted_correlation,
)

# The source's column -> our column. Everything else (the shooting drill
# spots) is left in the raw CSV for now.
COMBINE_COLUMNS = {
    "PLAYER_ID": "player_id",
    "PLAYER_NAME": "player_name",
    "POSITION": "position",
    "HEIGHT_WO_SHOES": "height_wo_shoes",
    "HEIGHT_W_SHOES": "height_w_shoes",
    "WEIGHT": "weight",
    "WINGSPAN": "wingspan",
    "STANDING_REACH": "standing_reach",
    "BODY_FAT_PCT": "body_fat_pct",
    "HAND_LENGTH": "hand_length",
    "HAND_WIDTH": "hand_width",
    "STANDING_VERTICAL_LEAP": "standing_vertical",
    "MAX_VERTICAL_LEAP": "max_vertical",
    "LANE_AGILITY_TIME": "lane_agility_time",
    "THREE_QUARTER_SPRINT": "three_quarter_sprint",
    "BENCH_PRESS": "bench_press",
}
NUMBER_COLUMNS = [c for c in COMBINE_COLUMNS.values()
                  if c not in ("player_id", "player_name", "position")]
TABLE_COLUMNS = ["player_id", "combine_year", "player_name", "position", *NUMBER_COLUMNS]

# What we test in the analysis, with plain-English labels. Times are
# flipped in the text (lower is better), not in the numbers.
COMBINE_FEATURES = {
    "height_wo_shoes": "height (no shoes)",
    "wingspan": "wingspan",
    "ape_index": "wingspan minus height",
    "standing_reach": "standing reach",
    "weight": "weight",
    "max_vertical": "max vertical",
    "standing_vertical": "standing vertical",
    "max_touch": "standing reach + max vertical",
    "lane_agility_time": "lane agility time (lower = quicker)",
    "three_quarter_sprint": "3/4-court sprint (lower = faster)",
    "hand_length": "hand length",
    "hand_width": "hand width",
    "body_fat_pct": "body fat %",
}


# ---------------------------------------------------------------------------
# 1. Download
# ---------------------------------------------------------------------------

def combine_season_label(year: int) -> str:
    """The SeasonYear stats.nba.com files a combine under: 2014 -> '2014-15'."""
    return f"{year}-{str(year + 1)[-2:]}"


def fetch_combine(year: int) -> pd.DataFrame:
    """Download one combine (import inside so tests never need nba_api)."""
    from nba_api.stats.endpoints import draftcombinestats

    response = draftcombinestats.DraftCombineStats(
        season_all_time=combine_season_label(year), timeout=60)
    return response.get_data_frames()[0]


def download_combines(years: list[int], raw_dir: Path = COMBINE_RAW_DIR, refresh: bool = False,
                      fetch: Callable[[int], pd.DataFrame] = fetch_combine,
                      pause_seconds: float = PAUSE_SECONDS, max_attempts: int = MAX_ATTEMPTS,
                      first_wait: float = 5.0, sleep=time.sleep) -> dict[int, str]:
    """Download every combine year not saved yet. Same manners as step 4:
    a pause between calls, retries with a doubling wait, one failure doesn't
    stop the rest. Returns {year: outcome}."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    results: dict[int, str] = {}
    need_pause = False
    for year in years:
        dest = raw_dir / f"{year}.csv"
        if dest.exists() and not refresh:
            results[year] = "saved earlier"
            continue
        if need_pause:
            sleep(pause_seconds)
        need_pause = True
        wait, df = first_wait, None
        for attempt in range(1, max_attempts + 1):
            try:
                df = fetch(year)
                break
            except Exception as err:   # timeouts, resets, bad JSON
                if attempt == max_attempts:
                    results[year] = f"FAILED: {type(err).__name__}: {err}"
                    print(f"{year}: FAILED after {max_attempts} tries ({err})")
                else:
                    print(f"  {year}: attempt {attempt} failed ({type(err).__name__}). "
                          f"Waiting {wait:.0f}s and retrying...")
                    sleep(wait)
                    wait *= 2
        if df is None:
            continue
        tmp = dest.with_suffix(".part")
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        tmp.replace(dest)
        results[year] = f"downloaded {len(df)} players"
        print(f"{year} combine: {len(df)} players")
    return results


def read_raw_combines(raw_dir: Path = COMBINE_RAW_DIR) -> dict[int, pd.DataFrame]:
    """Every saved combine CSV, keyed by the year in its file name."""
    return {int(p.stem): pd.read_csv(p, encoding="utf-8-sig")
            for p in sorted(Path(raw_dir).glob("*.csv"))}


# ---------------------------------------------------------------------------
# 2. Tidy and save
# ---------------------------------------------------------------------------

def tidy_combine(year: int, raw: pd.DataFrame) -> pd.DataFrame:
    """One raw combine download -> rows for combine_measurements.

    The year comes from the file we asked for, not the SEASON column, so
    the meaning is always "the combine held in this year". Blank or
    non-numeric cells (e.g. '-') become blank.
    """
    if raw.empty:
        return pd.DataFrame(columns=TABLE_COLUMNS)
    df = raw[[c for c in COMBINE_COLUMNS if c in raw.columns]].rename(columns=COMBINE_COLUMNS)
    for c in NUMBER_COLUMNS:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    df["combine_year"] = year
    df = df.dropna(subset=["player_id"])
    df["player_id"] = df["player_id"].astype(int)
    return df.drop_duplicates("player_id")[TABLE_COLUMNS]


def build_combine_table(raw: dict[int, pd.DataFrame]) -> pd.DataFrame:
    parts = [tidy_combine(y, df) for y, df in sorted(raw.items())]
    parts = [p for p in parts if not p.empty]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=TABLE_COLUMNS)


def save_combine_table(conn: sqlite3.Connection, table: pd.DataFrame) -> None:
    rows = [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in r)
            for r in table[TABLE_COLUMNS].itertuples(index=False)]
    with conn:
        conn.execute("DELETE FROM combine_measurements")
        conn.executemany(f"INSERT INTO combine_measurements ({', '.join(TABLE_COLUMNS)}) "
                         f"VALUES ({', '.join('?' for _ in TABLE_COLUMNS)})", rows)


# ---------------------------------------------------------------------------
# 3. One combine row per pick
# ---------------------------------------------------------------------------

def match_combine_to_picks(picks: pd.DataFrame, combine: pd.DataFrame) -> pd.DataFrame:
    """Each pick with his combine numbers (blank if he didn't attend).

    Some players go to a combine, return to school and go again. We take
    the latest combine held no later than his draft year (D45), because
    that's what teams saw when they picked him. combine_offset = draft year
    minus combine year (0 = measured the same spring).
    """
    m = picks[["player_id", "draft_year"]].merge(combine, on="player_id", how="inner")
    m = m[m["combine_year"] <= m["draft_year"]]
    m = m.sort_values("combine_year").groupby("player_id").tail(1)
    m["combine_offset"] = m["draft_year"] - m["combine_year"]
    m["ape_index"] = m["wingspan"] - m["height_wo_shoes"]
    m["max_touch"] = m["standing_reach"] + m["max_vertical"]
    return picks.merge(m.drop(columns=["draft_year"]), on="player_id", how="left")


# ---------------------------------------------------------------------------
# 4. Analysis
# ---------------------------------------------------------------------------

def combine_correlations(df: pd.DataFrame, features=None, outcomes=None) -> pd.DataFrame:
    """Raw and pick-adjusted correlation of each measurement with each outcome.

    Every pick who attended counts, including players who never played
    (their outcome is 0).
    """
    features = features or list(COMBINE_FEATURES)
    outcomes = outcomes or list(OUTCOMES)
    rows = []
    for f in features:
        row = {"feature": f}
        for o in outcomes:
            raw, adj, n = pick_adjusted_correlation(df, f, o)
            row[f"{o}_raw"], row[f"{o}_adj"] = raw, adj
        row["n"] = n
        rows.append(row)
    # Strongest first (either direction), by the first outcome asked for.
    return pd.DataFrame(rows).sort_values(f"{outcomes[0]}_adj", ascending=False, key=abs
                                          ).reset_index(drop=True)


def combine_split_half(df: pd.DataFrame, outcome: str = "later_impact") -> pd.DataFrame:
    """Pick-adjusted correlation for the 2010-15 and 2016-20 drafts separately.

    "Consistent" = the same sign and at least 0.10 in both halves (D46).
    """
    halves = {}
    for lo, hi in [(2010, 2015), (2016, 2020)]:
        part = df[df["draft_year"].between(lo, hi)]
        t = combine_correlations(part, outcomes=[outcome]).set_index("feature")
        halves[f"{lo}-{hi}"] = t[f"{outcome}_adj"]
        halves[f"n {lo}-{hi}"] = t["n"]
    out = pd.DataFrame(halves)
    a, b = out["2010-2015"], out["2016-2020"]
    out["consistent"] = (np.sign(a) == np.sign(b)) & (a.abs() >= 0.10) & (b.abs() >= 0.10)
    return out


def size_group(height: float) -> str | None:
    """Rough position from barefoot height (D47): guards, wings, bigs."""
    if pd.isna(height):
        return None
    if height < 76:
        return "guard (under 6'4\")"
    if height < 80:
        return "wing (6'4\" to 6'8\")"
    return "big (6'8\" and up)"


def correlations_by_size(df: pd.DataFrame, outcome: str = "later_impact") -> pd.DataFrame:
    """Pick-adjusted correlations within each size group.

    Height obviously means something different for a guard and a centre,
    and the defensive-wing question is about wings specifically.
    """
    df = df.assign(size=df["height_wo_shoes"].map(size_group))
    cols = {}
    for g, part in df.dropna(subset=["size"]).groupby("size"):
        t = combine_correlations(part, outcomes=[outcome]).set_index("feature")
        cols[f"{g} (n={len(part)})"] = t[f"{outcome}_adj"]
    return pd.DataFrame(cols)


def build_combine_analysis(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every pick with combine numbers and his later outcome."""
    picks, seasons = load_signal_inputs(conn)
    signals = build_signal_table(picks, seasons)
    combine = pd.read_sql("SELECT * FROM combine_measurements", conn)
    return match_combine_to_picks(signals, combine.drop(columns=["player_name"]))
