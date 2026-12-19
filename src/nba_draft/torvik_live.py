"""Step 10, part 1: recent college seasons (2024 onward) straight from barttorvik.com.

Why a second source? The toRvik-data copy we used in step 8 stops at the
2022-23 season (D49). Players drafted in 2024-2026, and this year's
prospects, need newer seasons, so we read Torvik's own CSV export (D56).

The export has no header row: every column is in a fixed position. The
names below are Torvik's, in his order. We keep the ones our
college_player_seasons table already has, in the same units, so old and
new seasons can be used side by side.

If Torvik ever reorders the columns, `parse_torvik_csv` notices (the season
column stops matching, or free-throw % stops looking like a percentage)
and stops with a message instead of loading nonsense.
"""

from __future__ import annotations

import io
import time
import urllib.request
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from nba_draft.config import (
    MAX_ATTEMPTS, TORVIK_LIVE_FIRST_SEASON, TORVIK_LIVE_LAST_SEASON, TORVIK_LIVE_RAW_DIR,
    TORVIK_LIVE_URL,
)

# Torvik's CSV columns, in order (the file itself has no header).
TORVIK_CSV_COLUMNS = [
    "player", "team", "conf", "gp", "min_per", "ortg", "usg", "efg", "ts_per", "orb_per",
    "drb_per", "ast_per", "to_per", "ftm", "fta", "ft_per", "two_m", "two_a", "two_per",
    "tpm", "tpa", "tp_per", "blk_per", "stl_per", "ftr", "yr", "ht", "num", "porpag", "adjoe",
    "pfr", "year", "pid", "type", "rec_rank", "ast_tov_torvik", "rim_made", "rim_att",
    "mid_made", "mid_att", "rim_pct", "mid_pct", "dunk_made", "dunk_att", "dunk_pct", "pick",
    "drtg", "adrtg", "dporpag", "stops", "bpm", "obpm", "dbpm", "gbpm", "mp", "ogbpm", "dgbpm",
    "oreb_pg", "dreb_pg", "treb_pg", "ast_pg", "stl_pg", "blk_pg", "pts_pg", "role",
]

# Torvik's name -> our college_player_seasons name. Same units as step 8
# (checked against Brandon Miller's 2023 row, which both sources have).
TO_OURS = {
    "pid": "torvik_id", "year": "season", "player": "player", "team": "team", "conf": "conf",
    "role": "pos", "yr": "exp", "gp": "g", "min_per": "min_pct", "mp": "mpg", "usg": "usg",
    "ortg": "ortg", "drtg": "drtg", "adjoe": "adj_oe", "adrtg": "adj_de", "bpm": "bpm",
    "obpm": "obpm", "dbpm": "dbpm", "porpag": "porpag", "dporpag": "dporpag", "ts_per": "ts",
    "efg": "efg", "ft_per": "ft_pct", "ftm": "ftm", "fta": "fta", "tpm": "three_m",
    "tpa": "three_a", "tp_per": "three_pct", "two_a": "two_a", "rim_att": "rim_a",
    "rim_pct": "rim_pct", "orb_per": "oreb", "drb_per": "dreb", "ast_per": "ast",
    "to_per": "tov", "stl_per": "stl", "blk_per": "blk", "ftr": "ftr", "pfr": "pfr",
    "rec_rank": "rec", "pick": "torvik_pick",
}

NUMERIC = [v for k, v in TO_OURS.items()
           if v not in ("player", "team", "conf", "pos", "exp")]


def live_url(season: int) -> str:
    return TORVIK_LIVE_URL.format(season=season)


def fetch_text(url: str) -> str:
    # A plain browser-style name; some sites turn away Python's default one.
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (draft-analysis script)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def looks_like_csv(text: str) -> bool:
    """Torvik answers with a web page (not data) when it wants a browser check."""
    head = text.lstrip()[:200].lower()
    return bool(head) and not head.startswith("<") and "," in head


def download_live(seasons: list[int] | None = None, raw_dir: Path = TORVIK_LIVE_RAW_DIR,
                  refresh_from: int | None = None, fetch: Callable[[str], str] = fetch_text,
                  pause_seconds: float = 2.0, max_attempts: int = MAX_ATTEMPTS,
                  first_wait: float = 5.0, sleep=time.sleep) -> dict[int, str]:
    """Save torvik_<season>.csv for each season not saved yet.

    Seasons from `refresh_from` on are downloaded again even if saved, because
    a season still being played changes every night. Returns {season: outcome}.
    """
    seasons = seasons or list(range(TORVIK_LIVE_FIRST_SEASON, TORVIK_LIVE_LAST_SEASON + 1))
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    results: dict[int, str] = {}
    need_pause = False
    for season in seasons:
        dest = raw_dir / f"torvik_{season}.csv"
        if dest.exists() and (refresh_from is None or season < refresh_from):
            results[season] = "saved earlier"
            continue
        if need_pause:
            sleep(pause_seconds)
        need_pause = True
        wait, text, error = first_wait, None, ""
        for attempt in range(1, max_attempts + 1):
            try:
                text = fetch(live_url(season))
                if not looks_like_csv(text):
                    raise ValueError("got a web page instead of CSV data (browser check?)")
                break
            except Exception as err:   # timeouts, blocks, browser checks
                text, error = None, f"{type(err).__name__}: {err}"
                if attempt < max_attempts:
                    sleep(wait)
                    wait *= 2
        if text is None:
            results[season] = f"FAILED: {error}"
            print(f"{season}: FAILED after {max_attempts} tries ({error}).\n"
                  f"   barttorvik.com sometimes asks for a human check. Open {live_url(season)}\n"
                  f"   in your browser, save the page as {dest}, then run with --offline.")
            continue
        tmp = dest.with_suffix(".part")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(dest)
        results[season] = f"downloaded {len(text.splitlines())} rows"
        print(f"{season}: downloaded {len(text.splitlines())} rows")
    return results


def _height_inches(ht) -> float:
    """'6-9' -> 81. Anything else (blank, odd text) -> missing."""
    try:
        feet, inches = str(ht).strip().replace("'", "-").split("-")[:2]
        return float(int(feet) * 12 + int(inches))
    except (ValueError, TypeError):
        return np.nan


def parse_torvik_csv(text: str, season: int) -> pd.DataFrame:
    """One season's CSV -> rows in our college_player_seasons layout."""
    raw = pd.read_csv(io.StringIO(text), header=None, dtype=str, keep_default_na=False)
    if str(raw.iloc[0, 0]).strip().lower() in ("player", "player_name"):   # in case a header appears
        raw = raw.iloc[1:]
    if raw.shape[1] < len(TORVIK_CSV_COLUMNS):
        raise ValueError(f"{season}: expected {len(TORVIK_CSV_COLUMNS)}+ columns, got {raw.shape[1]}")
    raw = raw.iloc[:, :len(TORVIK_CSV_COLUMNS)]
    raw.columns = TORVIK_CSV_COLUMNS

    out = raw[list(TO_OURS)].rename(columns=TO_OURS)
    for c in NUMERIC:
        out[c] = pd.to_numeric(out[c].str.strip(), errors="coerce")
    out["inches"] = raw["ht"].map(_height_inches).to_numpy()
    for c in ["player", "team", "conf", "pos", "exp"]:
        out[c] = out[c].str.strip().replace("", np.nan)
    out = out.dropna(subset=["torvik_id"]).astype({"torvik_id": int})

    # Has Torvik moved his columns? Then these simple facts stop being true.
    problems = []
    if (out["season"] == season).mean() < 0.95:
        problems.append("the season column doesn't hold the season asked for")
    ft = out["ft_pct"].dropna()
    if len(ft) and not ft.between(0, 1).mean() > 0.95:
        problems.append("free-throw % isn't between 0 and 1")
    ts = out.loc[out["min_pct"] >= 40, "ts"].dropna()
    if len(ts) and not ts.between(25, 85).mean() > 0.95:
        problems.append("true shooting % doesn't look like a percentage")
    if problems:
        raise ValueError(f"{season}: Torvik's CSV layout seems to have changed ("
                         + "; ".join(problems) + "). Check TORVIK_CSV_COLUMNS in torvik_live.py.")
    out["season"] = season
    return out.drop_duplicates(["torvik_id", "season"]).reset_index(drop=True)


def read_live(raw_dir: Path = TORVIK_LIVE_RAW_DIR) -> pd.DataFrame:
    """Every saved live season, parsed and stacked (empty if none saved)."""
    parts = [parse_torvik_csv(p.read_text(encoding="utf-8"), int(p.stem.split("_")[1]))
             for p in sorted(Path(raw_dir).glob("torvik_*.csv"))]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
