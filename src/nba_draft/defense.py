"""Step 16 (new-data plan, source 1): NBA defensive tracking and on/off.

Why: our outcome score leans on PIE, a box-score number that rewards
rebounding bigs and misses perimeter defense (step 5). A Draymond Green or a
Mikal Bridges is under-rated by the very number we grade on. This step adds
three kinds of NBA data that see defense, and asks two questions:

  Q1. A better outcome: does an outcome that adds on/off (how the team does
      with him on the floor vs off) agree with what the league PAID players
      (their second contract) better than the PIE-based one does?
  Q2. A better early score: does a defense number from the first two
      seasons, added to the early score (steps 9 and 15), predict seasons
      3-6 better, after removing the pick, in both halves of the drafts?

The three downloads (all stats.nba.com, so laptop only; D70):
  on/off   TeamPlayerOnOffSummary, one call per team per season (~480).
           Every season. Team defensive and net rating with him on and off.
  defend   LeagueDashPtDefend: opponents' FG% when he's the closest
           defender vs their usual FG% ("Overall" and "Less Than 6Ft" =
           rim protection). From 2013-14, when tracking cameras arrived.
  hustle   LeagueHustleStatsPlayer: deflections, contested shots, charges,
           loose balls, box-outs. From 2016-17.

Every download is saved as a CSV in data/raw/defense/ and never downloaded
again, so a run that stops just carries on next time (like step 13).

Signs: every number here is turned so that BIGGER = BETTER DEFENSE.
  def_onoff  = team defensive rating with him OFF minus ON (points allowed
               per 100; positive = the team allows fewer with him on).
  net_onoff  = team net rating ON minus OFF.
  dfg_diff   = opponents' usual FG% minus their FG% when he defends them.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from nba_draft.config import (
    EARLY_MIN_MINUTES, EARLY_SCORE_PARTS, EARLY_SEASONS, LATER_FIRST_YEAR, LATER_LAST_YEAR,
    MAX_ATTEMPTS, RAW_DIR,
)
from nba_draft.signals import add_early_score, pick_adjusted_correlation, spearman
from nba_draft.stats import season_from_start

DEFENSE_RAW_DIR = RAW_DIR / "defense"
ONOFF_FIRST_START = 2010      # 2010-11: a 2010 pick's rookie season
DEFEND_FIRST_START = 2013     # 2013-14: first season of tracking cameras
HUSTLE_FIRST_START = 2016     # 2016-17: first regular season of hustle stats
DEFEND_CATEGORIES = {"overall": "Overall", "rim": "Less Than 6Ft"}
HALVES = [(2010, 2015), (2016, 2020)]
# Tracking pieces only exist for later drafts, so the 2010-15 half is mostly
# empty. For them, the halves are odd vs even draft years instead (D72).
ODD_EVEN = [("odd years", 1), ("even years", 0)]

# A defense piece joins the early score only if it raises the score's
# beyond-the-pick correlation by at least this much in BOTH halves (D73).
# Smaller gains are within the noise of re-ranking a few hundred players.
MIN_SCORE_GAIN = 0.03

# On/off with tiny minutes either way is noise: a player needs this many
# minutes ON and the team this many OFF, in a season, for it to count.
MIN_ONOFF_MINUTES = 250

# The defense pieces tested for the early score (Q2), with labels.
EARLY_DEFENSE_PIECES = {
    "def_onoff": "team defense, on minus off (per 100)",
    "net_onoff": "team net rating, on minus off (per 100)",
    "dfg_diff": "opponents' FG% drop when he defends",
    "rim_dfg_diff": "opponents' FG% drop at the rim (within 6 ft)",
    "deflections_36": "deflections per 36 minutes",
    "contests_36": "contested shots per 36 minutes",
}


# ---------------------------------------------------------------------------
# 1. Download (laptop only; polite, cached, restartable)
# ---------------------------------------------------------------------------

def fetch_onoff(season: str, team_id: int) -> pd.DataFrame:
    """One team-season: every player's on-court and off-court team ratings."""
    from nba_api.stats.endpoints import teamplayeronoffsummary

    frames = teamplayeronoffsummary.TeamPlayerOnOffSummary(
        team_id=team_id, season=season, season_type_all_star="Regular Season",
        measure_type_detailed_defense="Base", per_mode_detailed="Totals", timeout=60,
    ).get_data_frames()
    # frames: [overall team, players OFF court, players ON court]
    parts = [f for f in frames[1:] if not f.empty]
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    out["SEASON"] = season
    return out


def fetch_defend(season: str, category: str) -> pd.DataFrame:
    from nba_api.stats.endpoints import leaguedashptdefend

    df = leaguedashptdefend.LeagueDashPtDefend(
        season=season, season_type_all_star="Regular Season",
        defense_category=DEFEND_CATEGORIES[category], per_mode_simple="Totals", timeout=60,
    ).get_data_frames()[0]
    df["SEASON"] = season
    return df


def fetch_hustle(season: str) -> pd.DataFrame:
    from nba_api.stats.endpoints import leaguehustlestatsplayer

    df = leaguehustlestatsplayer.LeagueHustleStatsPlayer(
        season=season, season_type_all_star="Regular Season", per_mode_time="Totals", timeout=60,
    ).get_data_frames()[0]
    df["SEASON"] = season
    return df


def defense_jobs(last_season_start: int, team_ids: list[int], raw_dir: Path = DEFENSE_RAW_DIR,
                 fetch_onoff=fetch_onoff, fetch_defend=fetch_defend, fetch_hustle=fetch_hustle):
    """Every (file, function, arguments) to download. Small league-wide files first,
    so a short run already gives the tracking pieces."""
    raw_dir = Path(raw_dir)
    jobs = []
    for y in range(HUSTLE_FIRST_START, last_season_start + 1):
        s = season_from_start(y)
        jobs.append((raw_dir / f"hustle_{s}.csv", fetch_hustle, (s,)))
    for y in range(DEFEND_FIRST_START, last_season_start + 1):
        s = season_from_start(y)
        jobs += [(raw_dir / f"defend_{c}_{s}.csv", fetch_defend, (s, c)) for c in DEFEND_CATEGORIES]
    for y in range(ONOFF_FIRST_START, last_season_start + 1):
        s = season_from_start(y)
        jobs += [(raw_dir / f"onoff_{s}_{t}.csv", fetch_onoff, (s, t)) for t in team_ids]
    return jobs


def download_defense(jobs, pause_seconds: float = 1.5, sleep=time.sleep,
                     max_attempts: int = MAX_ATTEMPTS, first_wait: float = 5.0) -> dict[str, int]:
    """Save every file not saved yet; retry with a doubling wait. Returns counts."""
    counts = {"saved earlier": 0, "downloaded": 0, "failed": 0}
    first = True
    for i, (path, fn, args) in enumerate(jobs, 1):
        path = Path(path)
        if path.exists():
            counts["saved earlier"] += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if not first:
            sleep(pause_seconds)
        first = False
        df, wait = None, first_wait
        for attempt in range(1, max_attempts + 1):
            try:
                df = fn(*args)
                break
            except Exception as err:   # timeouts, resets, bad JSON
                if attempt == max_attempts:
                    print(f"  {path.name}: failed ({type(err).__name__}: {err}); will retry next run")
                else:
                    sleep(wait)
                    wait *= 2
        if df is None:
            counts["failed"] += 1
            continue
        tmp = path.with_suffix(".part")      # never leave a half-written file
        df.to_csv(tmp, index=False, encoding="utf-8-sig")
        tmp.replace(path)
        counts["downloaded"] += 1
        if counts["downloaded"] % 50 == 0:
            print(f"  {counts['downloaded']} files downloaded ({i} of {len(jobs)} checked)")
    return counts


def _read_all(raw_dir: Path, pattern: str) -> pd.DataFrame:
    frames = [pd.read_csv(p, encoding="utf-8-sig") for p in sorted(Path(raw_dir).glob(pattern))]
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def read_defense(raw_dir: Path = DEFENSE_RAW_DIR) -> dict[str, pd.DataFrame]:
    """The saved files: {'onoff', 'defend_overall', 'defend_rim', 'hustle'}."""
    return {"onoff": _read_all(raw_dir, "onoff_*.csv"),
            "defend_overall": _read_all(raw_dir, "defend_overall_*.csv"),
            "defend_rim": _read_all(raw_dir, "defend_rim_*.csv"),
            "hustle": _read_all(raw_dir, "hustle_*.csv")}


# ---------------------------------------------------------------------------
# 2. One row per player-season
# ---------------------------------------------------------------------------

def onoff_seasons(onoff: pd.DataFrame, min_minutes: float = MIN_ONOFF_MINUTES) -> pd.DataFrame:
    """player_id, season, on_min, def_onoff, net_onoff (bigger = better).

    A player traded mid-season has one row per team; they're combined,
    weighted by his minutes on each team.
    """
    cols = ["player_id", "season", "on_min", "off_min", "def_onoff", "net_onoff"]
    if onoff.empty:
        return pd.DataFrame(columns=cols)
    o = onoff.rename(columns={"VS_PLAYER_ID": "player_id", "SEASON": "season", "TEAM_ID": "team_id"})
    o["on"] = o["COURT_STATUS"].astype(str).str.lower().str.startswith("on")
    keep = ["player_id", "season", "team_id", "MIN", "DEF_RATING", "NET_RATING"]
    on = o[o["on"]][keep].rename(columns={"MIN": "on_min", "DEF_RATING": "on_def", "NET_RATING": "on_net"})
    off = o[~o["on"]][keep].rename(columns={"MIN": "off_min", "DEF_RATING": "off_def", "NET_RATING": "off_net"})
    t = on.merge(off, on=["player_id", "season", "team_id"], how="inner")
    t = t[(t["on_min"] >= min_minutes) & (t["off_min"] >= min_minutes)]
    t["def_onoff"] = t["off_def"] - t["on_def"]
    t["net_onoff"] = t["on_net"] - t["off_net"]
    t = t.assign(dw=t["def_onoff"] * t["on_min"], nw=t["net_onoff"] * t["on_min"])
    g = t.groupby(["player_id", "season"])
    out = g[["on_min", "off_min", "dw", "nw"]].sum().reset_index()
    out["def_onoff"] = out["dw"] / out["on_min"]
    out["net_onoff"] = out["nw"] / out["on_min"]
    return out[cols]


# LeagueDashPtDefend's rim file ("Less Than 6Ft") -> the overall file's names.
RIM_COLUMNS = {"FGM_LT_06": "D_FGM", "FGA_LT_06": "D_FGA", "LT_06_PCT": "D_FG_PCT",
               "NS_LT_06_PCT": "NORMAL_FG_PCT"}


def defend_seasons(defend: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """player_id, season, <prefix>_dfga, <prefix>_dfg_diff (usual FG% minus FG% vs him)."""
    cols = ["player_id", "season", f"{prefix}_dfga", f"{prefix}_dfg_diff"]
    if defend.empty:
        return pd.DataFrame(columns=cols)
    # The "Overall" and "Less Than 6Ft" files name the same columns
    # differently (checked on the real downloads): make them match.
    d = defend.rename(columns={"CLOSE_DEF_PERSON_ID": "player_id", "SEASON": "season",
                               **RIM_COLUMNS})
    # Rebuild "usual FG%" as expected makes, so traded players combine cleanly.
    d["exp_fgm"] = d["NORMAL_FG_PCT"] * d["D_FGA"]
    g = d.groupby(["player_id", "season"])[["D_FGM", "D_FGA", "exp_fgm"]].sum().reset_index()
    fga = g["D_FGA"].where(g["D_FGA"] > 0)
    g[f"{prefix}_dfga"] = g["D_FGA"]
    g[f"{prefix}_dfg_diff"] = (g["exp_fgm"] - g["D_FGM"]) / fga
    return g[cols]


def hustle_seasons(hustle: pd.DataFrame) -> pd.DataFrame:
    """player_id, season, hustle_min, deflections, contests."""
    cols = ["player_id", "season", "hustle_min", "deflections", "contests"]
    if hustle.empty:
        return pd.DataFrame(columns=cols)
    h = hustle.rename(columns={"PLAYER_ID": "player_id", "SEASON": "season", "MIN": "hustle_min",
                               "DEFLECTIONS": "deflections", "CONTESTED_SHOTS": "contests"})
    return h.groupby(["player_id", "season"])[cols[2:]].sum().reset_index()


def build_defense_seasons(raw: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Every player-season with any defense number, one row each."""
    parts = [onoff_seasons(raw["onoff"]),
             defend_seasons(raw["defend_overall"], "all").rename(
                 columns={"all_dfga": "dfga", "all_dfg_diff": "dfg_diff"}),
             defend_seasons(raw["defend_rim"], "rim"),
             hustle_seasons(raw["hustle"])]
    out = parts[0]
    for p in parts[1:]:
        out = out.merge(p, on=["player_id", "season"], how="outer")
    return out


# ---------------------------------------------------------------------------
# 3. Early (first 2 seasons) and later (years 3-6) defense, per pick
# ---------------------------------------------------------------------------

def _weighted(df: pd.DataFrame, value: str, weight: str) -> pd.Series:
    m = df[[value, weight]].dropna()
    m = m[m[weight] > 0]
    g = m.assign(x=m[value] * m[weight]).groupby(level=0)
    return g["x"].sum() / g[weight].sum()


def early_defense(def_seasons: pd.DataFrame, seasons: pd.DataFrame,
                  n_seasons: int = EARLY_SEASONS) -> pd.DataFrame:
    """One row per player: defense numbers over the same first 2 seasons the
    early score uses (his first seasons with NBA minutes, D38)."""
    s = seasons[["player_id", "season"]].drop_duplicates().copy()
    s["start"] = s["season"].str[:4].astype(int)
    s = s.sort_values(["player_id", "start"])
    s = s[s.groupby("player_id").cumcount() < n_seasons]
    d = s.merge(def_seasons, on=["player_id", "season"], how="inner").set_index("player_id")
    out = pd.DataFrame({
        "def_onoff": _weighted(d, "def_onoff", "on_min"),
        "net_onoff": _weighted(d, "net_onoff", "on_min"),
        "dfg_diff": _weighted(d, "dfg_diff", "dfga"),
        "rim_dfg_diff": _weighted(d, "rim_dfg_diff", "rim_dfga"),
    })
    h = d.groupby(level=0)[["hustle_min", "deflections", "contests"]].sum(min_count=1)
    mins = h["hustle_min"].where(h["hustle_min"] >= EARLY_MIN_MINUTES)
    out["deflections_36"] = h["deflections"] / mins * 36
    out["contests_36"] = h["contests"] / mins * 36
    out.index.name = "player_id"
    return out.reset_index()


def later_onoff(def_seasons: pd.DataFrame, picks: pd.DataFrame,
                first_year: int = LATER_FIRST_YEAR, last_year: int = LATER_LAST_YEAR) -> pd.DataFrame:
    """Years 3-6 after the draft: on/off minutes and the on/off "impact"
    = sum of (minutes on x net on/off per 100) / 100. Like impact minutes,
    it rewards both playing a lot and helping when he plays; a player who
    didn't play (or whose on/off didn't qualify) gets 0."""
    d = def_seasons.merge(picks[["player_id", "draft_year"]], on="player_id")
    d["year"] = d["season"].str[:4].astype(int) - d["draft_year"] + 1
    d = d[(d["year"] >= first_year) & (d["year"] <= last_year)].dropna(subset=["net_onoff"])
    d = d.assign(net_x=d["net_onoff"] * d["on_min"] / 100, def_x=d["def_onoff"] * d["on_min"] / 100)
    g = d.groupby("player_id").agg(later_onoff_min=("on_min", "sum"),
                                   later_net_onoff=("net_x", "sum"),
                                   later_def_onoff=("def_x", "sum"))
    out = picks[["player_id"]].merge(g.reset_index(), on="player_id", how="left")
    return out.fillna({"later_onoff_min": 0.0, "later_net_onoff": 0.0, "later_def_onoff": 0.0})


def add_two_way_outcome(df: pd.DataFrame) -> pd.DataFrame:
    """later_two_way = the average of two percentiles: PIE impact minutes
    (the old outcome) and on/off impact (D72). 0-1, bigger = better."""
    df = df.copy()
    df["later_two_way"] = (df["later_impact"].rank(pct=True)
                           + df["later_net_onoff"].rank(pct=True)) / 2
    return df


# ---------------------------------------------------------------------------
# 4. The tests
# ---------------------------------------------------------------------------

def outcome_vs_market(df: pd.DataFrame) -> pd.DataFrame:
    """Q1. How well does each outcome agree with the second contract (share of
    the cap), raw and after removing the pick, in each half?"""
    rows = []
    for label, col in [("PIE impact minutes (old outcome)", "later_impact"),
                       ("on/off impact", "later_net_onoff"),
                       ("defense on/off impact", "later_def_onoff"),
                       ("two-way (PIE + on/off)", "later_two_way")]:
        row = {"outcome": label}
        for lo, hi in HALVES:
            half = df[df["draft_year"].between(lo, hi)]
            raw, adj, n = pick_adjusted_correlation(half, col, "next_cap_share")
            row[f"{lo}-{hi} raw"], row[f"{lo}-{hi} adj"], row[f"{lo}-{hi} n"] = raw, adj, n
        rows.append(row)
    return pd.DataFrame(rows)


def _split(df: pd.DataFrame, piece: str):
    """Halves for a piece: by draft era when both eras have it, else odd/even (D72)."""
    have = df[df[piece].notna()]
    early_era = have["draft_year"].between(*HALVES[0]).sum()
    if early_era >= 60:
        return [(f"{lo}-{hi}", df[df["draft_year"].between(lo, hi)]) for lo, hi in HALVES]
    return [(name, df[df["draft_year"] % 2 == r]) for name, r in ODD_EVEN]


def piece_table(df: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """Q2a. Each defense piece alone: beyond-the-pick correlation with the
    outcome, in each half, among players with 500+ early minutes."""
    q = df[df["early_min"] >= EARLY_MIN_MINUTES]
    rows = []
    for piece, label in EARLY_DEFENSE_PIECES.items():
        if piece not in q or q[piece].notna().sum() < 20:
            rows.append({"piece": piece, "what": label, "split": "-", "half 1": np.nan,
                         "half 2": np.nan, "n": int(q.get(piece, pd.Series(dtype=float)).notna().sum()),
                         "both +0.10": "no data"})
            continue
        halves = _split(q, piece)
        vals, ns = [], []
        for _, h in halves:
            _, adj, n = pick_adjusted_correlation(h, piece, outcome)
            vals.append(adj)
            ns.append(n)
        ok = all(v >= 0.10 for v in vals if not np.isnan(v)) and not any(np.isnan(vals))
        rows.append({"piece": piece, "what": label, "split": " / ".join(n for n, _ in halves),
                     "half 1": vals[0], "half 2": vals[1], "n": sum(ns),
                     "both +0.10": "yes" if ok else "no"})
    return pd.DataFrame(rows)


def score_with_piece(df: pd.DataFrame, piece: str, parts=EARLY_SCORE_PARTS) -> pd.DataFrame:
    """Early score with one defense piece added as a sixth part, scored only
    on players who have the piece, next to the usual score on the same players."""
    q = df[(df["early_min"] >= EARLY_MIN_MINUTES) & df[piece].notna()].copy()
    base = add_early_score(q, list(parts))[["player_id", "early_score"]]
    plus = add_early_score(q, list(parts) + [piece])[["player_id", "early_score"]]
    q = q.drop(columns=["early_score", "early_fifth"], errors="ignore")
    q = q.merge(base.rename(columns={"early_score": "score_base"}), on="player_id")
    return q.merge(plus.rename(columns={"early_score": "score_plus"}), on="player_id")


def score_test(df: pd.DataFrame, outcome: str, parts=EARLY_SCORE_PARTS) -> pd.DataFrame:
    """Q2b. Does adding each piece raise the early score's beyond-the-pick
    correlation with the outcome by MIN_SCORE_GAIN+ in BOTH halves? (D73)"""
    rows = []
    for piece in EARLY_DEFENSE_PIECES:
        if piece not in df or df[piece].notna().sum() < 40:
            continue
        t = score_with_piece(df, piece, parts)
        halves = _split(t, piece)
        row = {"piece": piece, "split": " / ".join(n for n, _ in halves)}
        gains = []
        for i, (_, h) in enumerate(halves, 1):
            _, base, n = pick_adjusted_correlation(h, "score_base", outcome)
            _, plus, _ = pick_adjusted_correlation(h, "score_plus", outcome)
            row[f"half {i} base"], row[f"half {i} +def"], row[f"half {i} n"] = base, plus, n
            gains.append(plus - base)
        row["raises both"] = "yes" if all(g >= MIN_SCORE_GAIN for g in gains) else "no"
        rows.append(row)
    return pd.DataFrame(rows)


def defense_checks(def_seasons: pd.DataFrame, picks: pd.DataFrame) -> list[tuple[str, str, str]]:
    """Data-quality checks: (status, name, detail)."""
    out = []
    by_season = def_seasons.groupby("season")
    onoff_n = by_season["def_onoff"].apply(lambda s: int(s.notna().sum()))
    thin = onoff_n[onoff_n < 250]
    out.append(("PASS" if len(onoff_n) and thin.empty else "LOOK",
                "Every season has 250+ players with qualifying on/off",
                "  ".join(f"{s}: {n}" for s, n in onoff_n.items())))
    ours = def_seasons[def_seasons["player_id"].isin(picks["player_id"])]
    share = ours["def_onoff"].notna().groupby(ours["player_id"]).any().sum()
    out.append(("PASS" if share >= 300 else "LOOK", "300+ of our picks have on/off in some season",
                f"{share} picks"))
    vals = def_seasons["dfg_diff"].dropna()
    odd = vals[(vals < -0.25) | (vals > 0.25)]
    out.append(("PASS" if odd.empty else "LOOK", "Defended FG% gaps within +/-25 points",
                f"{len(vals)} player-seasons, {len(odd)} outside"))
    return out


def spot_check(df: pd.DataFrame, names=("Draymond Green", "Rudy Gobert", "Mikal Bridges",
                                        "Marcus Smart", "Matisse Thybulle", "Anthony Bennett")) -> pd.DataFrame:
    cols = ["player_name", "draft_year", "overall_pick", *EARLY_DEFENSE_PIECES,
            "later_net_onoff", "later_two_way"]
    return df[df["player_name"].isin(names)][[c for c in cols if c in df]]


def build_defense_table(conn: sqlite3.Connection, def_seasons: pd.DataFrame,
                        standings: pd.DataFrame | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Every 2010-2020 pick with early score parts, early defense, later
    outcomes. Uses step 15's team-adjusted minutes when the standings are
    saved. Returns (table, score parts used)."""
    from nba_draft.signals import build_signal_table, load_signal_inputs

    picks, seasons = load_signal_inputs(conn)
    df = build_signal_table(picks, seasons)
    parts = list(EARLY_SCORE_PARTS)
    if standings is not None and not standings.empty:
        from nba_draft.team_adjust import ADJUSTED_PARTS, prepare_history
        df, _ = prepare_history(df, seasons, standings)
        parts = list(ADJUSTED_PARTS)
    df = (df.merge(early_defense(def_seasons, seasons), on="player_id", how="left")
            .merge(later_onoff(def_seasons, picks), on="player_id", how="left"))
    return add_two_way_outcome(df), parts


def build_defense_report(df: pd.DataFrame, def_seasons: pd.DataFrame, parts) -> str:
    pd.set_option("display.width", 220)
    fmt = lambda t: t.round(2).to_string(index=False)  # noqa: E731
    lines = ["STEP 16: NBA DEFENSE TRACKING AND ON/OFF", "=" * 60,
             f"{len(def_seasons)} player-seasons with a defense number; "
             f"early score parts: {', '.join(parts)}", "", "DATA-QUALITY CHECKS"]
    for status, name, detail in defense_checks(def_seasons, df):
        lines += [f"  [{status}] {name}", f"         - {detail}"]
    lines += ["", "SPOT CHECK (bigger = better defense)", fmt(spot_check(df)), ""]
    lines += ["Q1. WHICH OUTCOME AGREES WITH THE SECOND CONTRACT? (Spearman with share of cap;",
              "    adj = after removing the pick)", fmt(outcome_vs_market(df)), ""]
    for outcome, label in [("later_impact", "OLD OUTCOME (PIE impact minutes, years 3-6)"),
                           ("later_two_way", "NEW TWO-WAY OUTCOME (PIE + on/off, years 3-6)")]:
        lines += [f"Q2a. EACH DEFENSE PIECE ALONE vs {label}",
                  "     beyond-the-pick correlation in each half; pass = +0.10 in both",
                  fmt(piece_table(df, outcome)), ""]
        lines += [f"Q2b. EARLY SCORE WITH vs WITHOUT EACH PIECE vs {label}",
                  f"     same players; joins the score only if it adds +{MIN_SCORE_GAIN:.2f} in both halves (D73)",
                  fmt(score_test(df, outcome, parts)), ""]
    return "\n".join(lines)
