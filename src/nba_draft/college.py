"""Step 8: college stats from BartTorvik, and which ones go with a better NBA career.

The big picture:

  1. DOWNLOAD Torvik's player-season files for 2008-2023 (three per season:
     advanced, box, shooting) from the toRvik-data copy on GitHub (D49).
     Saved in data/raw/college/; a file already saved is never downloaded again.
  2. BUILD college_player_seasons: the three files joined on Torvik's
     player ID, every Division I player.
  3. MATCH each of our college picks to his Torvik player by name (with
     accents, punctuation and Jr./II/III removed), looking at the 5 seasons
     before his draft, plus the hand-made aliases in reference/ (D50).
  4. ANALYSE his final college season the same way as analysis 1 and step
     7: Spearman correlation with seasons 3-6 of his NBA career, raw and
     pick-adjusted, split-half consistency, and by part of the draft.
"""

from __future__ import annotations

import re
import sqlite3
import time
import unicodedata
import urllib.request
from io import BytesIO
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from nba_draft.config import (
    COLLEGE_ALIASES_PATH, COLLEGE_FILES, COLLEGE_RAW_DIR, COLLEGE_SOURCE_BASE, MAJOR_CONFERENCES,
    MAX_ATTEMPTS,
)
from nba_draft.signals import (
    OUTCOMES, build_signal_table, load_signal_inputs, pick_adjusted_correlation,
)

# Torvik's column -> ours, for each of the three files. Columns not listed
# are dropped. Torvik calls turnover rate 'to'; we say 'tov' (TO is an SQL word).
ADVANCED_COLUMNS = {
    "id": "torvik_id", "year": "season", "player": "player", "team": "team", "conf": "conf",
    "pos": "pos", "exp": "exp", "g": "g", "min": "min_pct", "porpag": "porpag",
    "dporpag": "dporpag", "ortg": "ortg", "drtg": "drtg", "adj_oe": "adj_oe", "adj_de": "adj_de",
    "obpm": "obpm", "dbpm": "dbpm", "bpm": "bpm", "oreb": "oreb", "dreb": "dreb", "ast": "ast",
    "to": "tov", "blk": "blk", "stl": "stl", "ftr": "ftr", "pfr": "pfr", "rec": "rec",
    "pick": "torvik_pick",
}
BOX_COLUMNS = {"id": "torvik_id", "year": "season", "inches": "inches", "mpg": "mpg"}
SHOOTING_COLUMNS = {
    "id": "torvik_id", "year": "season", "usg": "usg", "ts": "ts", "efg": "efg",
    "ft_pct": "ft_pct", "ftm": "ftm", "fta": "fta", "three_m": "three_m", "three_a": "three_a",
    "three_pct": "three_pct", "two_a": "two_a", "rim_a": "rim_a", "rim_pct": "rim_pct",
}
TABLE_COLUMNS = list(dict.fromkeys([*ADVANCED_COLUMNS.values(), *BOX_COLUMNS.values(),
                                    *SHOOTING_COLUMNS.values()]))

# What we test, with plain-English labels.
COLLEGE_FEATURES = {
    "class_year": "class (1 = freshman ... 4 = senior)",
    "rec": "recruiting score",
    "major_conf": "major conference (1/0)",
    "inches": "listed height",
    "min_pct": "% of team minutes",
    "usg": "usage %",
    "bpm": "box plus-minus",
    "obpm": "offensive BPM",
    "dbpm": "defensive BPM",
    "porpag": "points over replacement / game",
    "dporpag": "defensive points over replacement",
    "ortg": "offensive rating",
    "drtg": "defensive rating (lower = better)",
    "ts": "true shooting %",
    "ft_pct": "free-throw %",
    "three_rate": "share of shots that are 3s",
    "three_pct": "3-point %",
    "rim_pct": "FG % at the rim",
    "ftr": "free throws per shot",
    "ast": "assist rate",
    "tov": "turnover rate",
    "ast_tov": "assist rate / turnover rate",
    "stl": "steal %",
    "blk": "block %",
    "oreb": "offensive rebound %",
    "dreb": "defensive rebound %",
}


# ---------------------------------------------------------------------------
# 1. Download
# ---------------------------------------------------------------------------

def college_url(kind: str, season: int) -> str:
    return f"{COLLEGE_SOURCE_BASE}/{season}/{kind}_{season}.parquet"


def fetch_url(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def download_college(seasons: list[int], raw_dir: Path = COLLEGE_RAW_DIR, refresh: bool = False,
                     fetch: Callable[[str], bytes] = fetch_url, pause_seconds: float = 1.0,
                     max_attempts: int = MAX_ATTEMPTS, first_wait: float = 5.0,
                     sleep=time.sleep) -> dict[str, str]:
    """Download every (file, season) not saved yet: a short pause between
    files, retries with a doubling wait. Returns {'advanced 2015': outcome}."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, str] = {}
    need_pause = False
    for season in seasons:
        for kind in COLLEGE_FILES:
            key, dest = f"{kind} {season}", raw_dir / f"{kind}_{season}.parquet"
            if dest.exists() and not refresh:
                results[key] = "saved earlier"
                continue
            if need_pause:
                sleep(pause_seconds)
            need_pause = True
            wait, data = first_wait, None
            for attempt in range(1, max_attempts + 1):
                try:
                    data = fetch(college_url(kind, season))
                    break
                except Exception as err:   # timeouts, 404s, resets
                    if attempt == max_attempts:
                        results[key] = f"FAILED: {type(err).__name__}: {err}"
                        print(f"{key}: FAILED after {max_attempts} tries ({err})")
                    else:
                        sleep(wait)
                        wait *= 2
            if data is None:
                continue
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            results[key] = f"downloaded {len(data) // 1024} KB"
            print(f"{key}: downloaded")
    return results


def read_raw_college(raw_dir: Path = COLLEGE_RAW_DIR) -> dict[str, dict[int, pd.DataFrame]]:
    """{'advanced': {2015: table, ...}, 'box': {...}, 'shooting': {...}} from saved files."""
    out: dict[str, dict[int, pd.DataFrame]] = {k: {} for k in COLLEGE_FILES}
    for p in sorted(Path(raw_dir).glob("*.parquet")):
        kind, season = p.stem.rsplit("_", 1)
        if kind in out:
            out[kind][int(season)] = pd.read_parquet(p)
    return out


# ---------------------------------------------------------------------------
# 2. Tidy
# ---------------------------------------------------------------------------

def _select(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    out = df[[c for c in mapping if c in df.columns]].rename(columns=mapping)
    for c in mapping.values():
        if c not in out:
            out[c] = np.nan
    return out.dropna(subset=["torvik_id"]).astype({"torvik_id": int, "season": int})


def build_college_table(raw: dict[str, dict[int, pd.DataFrame]]) -> pd.DataFrame:
    """Join the three files per season into one row per player-season."""
    parts = []
    for season, adv in sorted(raw["advanced"].items()):
        t = _select(adv, ADVANCED_COLUMNS)
        for kind, mapping in [("box", BOX_COLUMNS), ("shooting", SHOOTING_COLUMNS)]:
            if season in raw[kind]:
                extra = _select(raw[kind][season], mapping).drop_duplicates(["torvik_id", "season"])
                t = t.merge(extra, on=["torvik_id", "season"], how="left")
        parts.append(t)
    if not parts:
        return pd.DataFrame(columns=TABLE_COLUMNS)
    table = pd.concat(parts, ignore_index=True).drop_duplicates(["torvik_id", "season"])
    for c in TABLE_COLUMNS:
        if c not in table:
            table[c] = np.nan
    return table[TABLE_COLUMNS]


# ---------------------------------------------------------------------------
# 3. Match picks to Torvik players
# ---------------------------------------------------------------------------

def name_key(name) -> str:
    """'Kelly Oubre Jr.' -> 'kelly oubre'; 'Nikola Jokić' -> 'nikola jokic'."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'\-,]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def load_aliases(path: Path = COLLEGE_ALIASES_PATH) -> pd.DataFrame:
    if not Path(path).exists():
        return pd.DataFrame(columns=["torvik_id", "player_id"])
    return pd.read_csv(path, comment="#")[["torvik_id", "player_id"]]


def match_college_picks(picks: pd.DataFrame, college: pd.DataFrame,
                        aliases: pd.DataFrame | None = None, lookback: int = 5) -> pd.DataFrame:
    """One row per matched pick: player_id, torvik_id, final_season, college_seasons, matched_by.

    `picks` needs player_id, player_name, draft_year, overall_pick. A Torvik
    player counts if his name matches and he played in one of the `lookback`
    seasons up to his draft year. When two Torvik players share a name
    (two Chris Johnsons), we prefer the one Torvik lists with the same draft
    pick, then the one who played more (D50).
    """
    c = college[["torvik_id", "season", "player", "min_pct", "torvik_pick"]].copy()
    c["key"] = c["player"].map(name_key)
    p = picks[["player_id", "player_name", "draft_year", "overall_pick"]].copy()
    p["key"] = p["player_name"].map(name_key)

    by_name = p.merge(c, on="key")
    by_name["matched_by"] = "name"
    parts = [by_name]
    if aliases is not None and len(aliases):
        by_alias = p.merge(aliases, on="player_id").merge(c.drop(columns=["key"]), on="torvik_id")
        by_alias["matched_by"] = "alias"
        parts.append(by_alias)
    cand = pd.concat(parts, ignore_index=True)
    cand = cand[(cand["season"] <= cand["draft_year"]) & (cand["season"] > cand["draft_year"] - lookback)]
    if cand.empty:
        return pd.DataFrame(columns=["player_id", "torvik_id", "final_season", "college_seasons",
                                     "matched_by"])

    # Pick one Torvik player per NBA player: alias first, then same draft pick, then minutes.
    per_player = cand.groupby(["player_id", "torvik_id"]).agg(
        alias=("matched_by", lambda s: (s == "alias").any()),
        minutes=("min_pct", "sum"), final_season=("season", "max"),
        college_seasons=("season", "nunique")).reset_index()
    pick_ok = cand.assign(ok=cand["torvik_pick"] == cand["overall_pick"]).groupby(
        ["player_id", "torvik_id"])["ok"].any()
    per_player["pick_ok"] = per_player.set_index(["player_id", "torvik_id"]).index.map(pick_ok)
    per_player = per_player.sort_values(["alias", "pick_ok", "minutes"], ascending=False)
    best = per_player.groupby("player_id").head(1)
    best["matched_by"] = np.where(best["alias"], "alias", "name")
    return best[["player_id", "torvik_id", "final_season", "college_seasons", "matched_by"]
                ].reset_index(drop=True)


# ---------------------------------------------------------------------------
# 4. Save
# ---------------------------------------------------------------------------

def _rows(df: pd.DataFrame, cols: list[str]) -> list[tuple]:
    return [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in r)
            for r in df[cols].itertuples(index=False)]


def save_college_tables(conn: sqlite3.Connection, college: pd.DataFrame, matches: pd.DataFrame) -> None:
    mcols = ["player_id", "torvik_id", "final_season", "college_seasons", "matched_by"]
    with conn:
        conn.execute("DELETE FROM college_matches")
        conn.execute("DELETE FROM college_player_seasons")
        conn.executemany(f"INSERT INTO college_player_seasons ({', '.join(TABLE_COLUMNS)}) "
                         f"VALUES ({', '.join('?' for _ in TABLE_COLUMNS)})", _rows(college, TABLE_COLUMNS))
        conn.executemany(f"INSERT INTO college_matches ({', '.join(mcols)}) "
                         f"VALUES ({', '.join('?' for _ in mcols)})", _rows(matches, mcols))


def add_live_seasons(college: pd.DataFrame, live: pd.DataFrame) -> pd.DataFrame:
    """Add the 2024+ seasons from barttorvik.com (step 10, D56) after the GitHub copy's.

    Where both sources have a season, the GitHub copy wins, so step 8's
    results never change because of step 10.
    """
    if live is None or live.empty:
        return college
    live = live[~live["season"].isin(college["season"].unique())]
    for c in TABLE_COLUMNS:
        if c not in live:
            live[c] = np.nan
    return pd.concat([college, live[TABLE_COLUMNS]], ignore_index=True)


def build_and_save(conn: sqlite3.Connection, raw: dict[str, dict[int, pd.DataFrame]],
                   live: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rebuild college_player_seasons (GitHub copy + any saved barttorvik.com seasons)."""
    if live is None:
        from nba_draft.torvik_live import read_live   # step 10's files, if downloaded
        live = read_live()
    college = add_live_seasons(build_college_table(raw), live)
    picks = pd.read_sql(
        "SELECT d.player_id, p.player_name, d.draft_year, d.overall_pick FROM draft_picks d "
        "JOIN players p USING (player_id) WHERE d.organization_type LIKE 'College%'", conn)
    matches = match_college_picks(picks, college, load_aliases())
    save_college_tables(conn, college, matches)
    return matches


# ---------------------------------------------------------------------------
# 5. Analysis
# ---------------------------------------------------------------------------

def add_college_features(df: pd.DataFrame) -> pd.DataFrame:
    """Numbers worked out from Torvik's columns."""
    df = df.copy()
    df["class_year"] = df["exp"].map({"Fr": 1, "So": 2, "Jr": 3, "Sr": 4})
    df["major_conf"] = df["conf"].isin(MAJOR_CONFERENCES).astype(int)
    df["three_rate"] = df["three_a"] / (df["three_a"] + df["two_a"]).where(lambda s: s > 0)
    df["ast_tov"] = df["ast"] / df["tov"].where(df["tov"] > 0)
    # Step 11 shot profile: where his shots came from (shares of all field-goal attempts).
    fga = (df["three_a"] + df["two_a"]).where(lambda s: s > 0)
    df["rim_rate"] = (df["rim_a"] if "rim_a" in df else np.nan) / fga
    df["mid_rate"] = 1 - df["rim_rate"] - df["three_rate"]
    return df


def build_college_analysis(conn: sqlite3.Connection) -> pd.DataFrame:
    """Every matched pick: his final college season next to his NBA outcome."""
    picks, seasons = load_signal_inputs(conn)
    signals = build_signal_table(picks, seasons)[
        ["player_id", "draft_year", "overall_pick", "player_name", "verdict",
         "later_min", "later_impact", "next_cap_share", "later_impact_pctile"]]
    final = pd.read_sql(
        "SELECT m.player_id, m.college_seasons, m.matched_by, c.* FROM college_matches m "
        "JOIN college_player_seasons c ON c.torvik_id = m.torvik_id AND c.season = m.final_season",
        conn)
    return add_college_features(signals.merge(final, on="player_id", how="inner"))


def college_correlations(df: pd.DataFrame, features=None, outcomes=None) -> pd.DataFrame:
    features = features or list(COLLEGE_FEATURES)
    outcomes = outcomes or list(OUTCOMES)
    rows = []
    for f in features:
        row = {"feature": f}
        for o in outcomes:
            raw, adj, n = pick_adjusted_correlation(df, f, o)
            row[f"{o}_raw"], row[f"{o}_adj"] = raw, adj
        row["n"] = n
        rows.append(row)
    return pd.DataFrame(rows).sort_values(f"{outcomes[0]}_adj", ascending=False, key=abs
                                          ).reset_index(drop=True)


def college_split_half(df: pd.DataFrame, outcome: str = "later_impact") -> pd.DataFrame:
    """Same rule as the combine (D46): consistent = same sign and 0.10+ in both halves."""
    halves = {}
    for lo, hi in [(2010, 2015), (2016, 2020)]:
        t = college_correlations(df[df["draft_year"].between(lo, hi)], outcomes=[outcome])
        halves[f"{lo}-{hi}"] = t.set_index("feature")[f"{outcome}_adj"]
    out = pd.DataFrame(halves)
    a, b = out["2010-2015"], out["2016-2020"]
    out["consistent"] = (np.sign(a) == np.sign(b)) & (a.abs() >= 0.10) & (b.abs() >= 0.10)
    # Most consistent first: sort by the weaker of the two halves.
    weaker = pd.concat([a.abs(), b.abs()], axis=1).min(axis=1) * np.where(np.sign(a) == np.sign(b), 1, -1)
    return out.loc[weaker.sort_values(ascending=False).index]


def correlations_by_draft_range(df: pd.DataFrame, outcome: str = "later_impact") -> pd.DataFrame:
    """Pick-adjusted correlations inside picks 1-14 (lottery), 15-30 and 31-60."""
    cols = {}
    for lo, hi, label in [(1, 14, "picks 1-14"), (15, 30, "picks 15-30"), (31, 60, "picks 31-60")]:
        part = df[df["overall_pick"].between(lo, hi)]
        t = college_correlations(part, outcomes=[outcome]).set_index("feature")
        cols[f"{label} (n={len(part)})"] = t[f"{outcome}_adj"]
    return pd.DataFrame(cols)
