"""Step 13: team context. Does where a player lands change how his career goes?

Questions, in plain words:
  - Pre-draft: does the drafting team's record (a bad team, likely
    rebuilding) predict how the pick turns out, beyond the pick itself?
  - Development: do players whose team changed head coach in their first
    two seasons, or who were traded early, do worse than their slot?
  - For the steal watch (step 9): do bad teams hand rookies extra minutes,
    which would make their early numbers look better than they are?

Data (laptop only, stats.nba.com; D61):
  - Standings for every season 2009-10 to 2025-26 (LeagueStandingsV3, 17 calls):
    each team's win %.
  - Head coach of every team in every season (CommonTeamRoster's coach
    table, 30 teams x 17 seasons = 510 calls, ~15 minutes). Each answer is
    saved as its own small file, so a stopped run picks up where it left off.
A coaching change = a different head coach from the season before. The
roster endpoint lists the coach at season's end, so a mid-season firing
counts as a change that season (D61).
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from nba_draft.config import MAX_ATTEMPTS, RAW_DIR
from nba_draft.signals import load_signal_inputs, build_signal_table, pick_adjusted_correlation
from nba_draft.stats import season_from_start

TEAM_RAW_DIR = RAW_DIR / "team_context"
FIRST_SEASON_START = 2009      # 2009-10: the season before the 2010 draft
HALVES = [(2010, 2015), (2016, 2020)]

TEAM_FEATURES = {
    "draft_team_prev_win": "drafting team's win % the season before the draft",
    "rookie_team_win": "his team's win % in his first NBA season",
    "coach_changes": "head-coach changes on his team in his first 2 seasons (0-2)",
    "traded_early": "on a different team in season 2 than season 1 (1/0)",
}


# ---------------------------------------------------------------------------
# 1. Download (laptop)
# ---------------------------------------------------------------------------

def fetch_standings(season: str) -> pd.DataFrame:
    from nba_api.stats.endpoints import leaguestandingsv3

    df = leaguestandingsv3.LeagueStandingsV3(season=season, timeout=60).get_data_frames()[0]
    return pd.DataFrame({"season": season, "team_id": df["TeamID"].astype(int),
                         "wins": df["WINS"], "losses": df["LOSSES"],
                         "win_pct": df["WinPCT"].astype(float)})


def fetch_head_coach(team_id: int, season: str) -> pd.DataFrame:
    from nba_api.stats.endpoints import commonteamroster

    frames = commonteamroster.CommonTeamRoster(team_id=team_id, season=season,
                                               timeout=60).get_data_frames()
    coaches = frames[1] if len(frames) > 1 else pd.DataFrame()
    head = coaches[coaches.get("COACH_TYPE", pd.Series(dtype=str)).astype(str).str.lower()
                   == "head coach"] if not coaches.empty else coaches
    name = head["COACH_NAME"].iloc[0] if len(head) else ""
    return pd.DataFrame({"season": [season], "team_id": [team_id], "head_coach": [name]})


def _with_retries(fn, *args, max_attempts=MAX_ATTEMPTS, first_wait=5.0, sleep=time.sleep):
    wait = first_wait
    for attempt in range(1, max_attempts + 1):
        try:
            return fn(*args)
        except Exception as err:   # timeouts, resets
            if attempt == max_attempts:
                print(f"  {args}: failed ({type(err).__name__}: {err}); will retry next run")
                return None
            sleep(wait)
            wait *= 2


def download_team_context(last_season_start: int, team_ids: list[int], raw_dir: Path = TEAM_RAW_DIR,
                          fetch_standings=fetch_standings, fetch_coach=fetch_head_coach,
                          pause_seconds: float = 1.5, sleep=time.sleep,
                          max_attempts: int = MAX_ATTEMPTS) -> dict[str, int]:
    """Save every standings and coach file not saved yet. Returns counts."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    counts = {"saved earlier": 0, "downloaded": 0, "failed": 0}
    jobs = []
    for y in range(FIRST_SEASON_START, last_season_start + 1):
        s = season_from_start(y)
        jobs.append((raw_dir / f"standings_{s}.csv", fetch_standings, (s,)))
        jobs += [(raw_dir / f"coach_{s}_{t}.csv", fetch_coach, (t, s)) for t in team_ids]
    first = True
    for i, (path, fn, args) in enumerate(jobs, 1):
        if path.exists():
            counts["saved earlier"] += 1
            continue
        if not first:
            sleep(pause_seconds)
        first = False
        df = _with_retries(fn, *args, max_attempts=max_attempts, sleep=sleep)
        if df is None:
            counts["failed"] += 1
            continue
        df.to_csv(path, index=False)
        counts["downloaded"] += 1
        if counts["downloaded"] % 50 == 0:
            print(f"  {counts['downloaded']} files downloaded ({i} of {len(jobs)} checked)")
    return counts


def read_team_context(raw_dir: Path = TEAM_RAW_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(standings, coaches) from the saved files."""
    raw_dir = Path(raw_dir)
    st = [pd.read_csv(p) for p in sorted(raw_dir.glob("standings_*.csv"))]
    co = [pd.read_csv(p, keep_default_na=False) for p in sorted(raw_dir.glob("coach_*.csv"))]
    standings = pd.concat(st, ignore_index=True) if st else pd.DataFrame(
        columns=["season", "team_id", "wins", "losses", "win_pct"])
    coaches = pd.concat(co, ignore_index=True) if co else pd.DataFrame(
        columns=["season", "team_id", "head_coach"])
    return standings, coaches


# ---------------------------------------------------------------------------
# 2. Features per pick
# ---------------------------------------------------------------------------

def coach_change_table(coaches: pd.DataFrame) -> pd.DataFrame:
    """season, team_id, changed (1 if the head coach differs from last season's)."""
    c = coaches[coaches["head_coach"].astype(str).str.strip() != ""].copy()
    c["start"] = c["season"].str[:4].astype(int)
    c = c.sort_values(["team_id", "start"])
    prev = c.groupby("team_id")["head_coach"].shift()
    prev_start = c.groupby("team_id")["start"].shift()
    c["changed"] = np.where(prev.isna() | (prev_start != c["start"] - 1), np.nan,
                            (prev != c["head_coach"]).astype(float))
    return c[["season", "team_id", "changed"]]


def team_features(picks: pd.DataFrame, seasons: pd.DataFrame, standings: pd.DataFrame,
                  coaches: pd.DataFrame) -> pd.DataFrame:
    """One row per pick with the TEAM_FEATURES columns.

    `picks` needs player_id, draft_year, team_id (drafting team).
    `seasons` is player_seasons-shaped (player_id, season, team_id).
    """
    win = standings.set_index(["season", "team_id"])["win_pct"]
    out = picks[["player_id", "draft_year", "team_id"]].copy()
    prev = [(season_from_start(y - 1), t) for y, t in zip(out["draft_year"], out["team_id"])]
    out["draft_team_prev_win"] = [win.get(k, np.nan) for k in prev]

    s = seasons[seasons["player_id"].isin(out["player_id"])].copy()
    s["start"] = s["season"].str[:4].astype(int)
    s = s.sort_values(["player_id", "start"])
    s["n"] = s.groupby("player_id").cumcount() + 1
    first2 = s[s["n"] <= 2]
    one = first2[first2["n"] == 1].set_index("player_id")
    two = first2[first2["n"] == 2].set_index("player_id")
    out["rookie_team_win"] = [win.get((one.at[p, "season"], one.at[p, "team_id"]), np.nan)
                              if p in one.index else np.nan for p in out["player_id"]]
    out["traded_early"] = [float(two.at[p, "team_id"] != one.at[p, "team_id"])
                           if p in two.index and p in one.index else np.nan for p in out["player_id"]]
    # Coach changes on his ROOKIE team in his rookie season and the next one,
    # whether or not he was still there: counting only seasons he played would
    # give players who washed out fewer chances to "see" a change.
    changes = coach_change_table(coaches).set_index(["season", "team_id"])["changed"]

    def two_season_changes(p):
        if p not in one.index:
            return np.nan
        start, team = int(one.at[p, "season"][:4]), one.at[p, "team_id"]
        vals = [changes.get((season_from_start(y), team), np.nan) for y in (start, start + 1)]
        return np.nan if any(pd.isna(v) for v in vals) else float(sum(vals))

    out["coach_changes"] = [two_season_changes(p) for p in out["player_id"]]
    return out.drop(columns=["team_id"])


# ---------------------------------------------------------------------------
# 3. Tests
# ---------------------------------------------------------------------------

def team_consistency(df: pd.DataFrame, features=None, outcome: str = "later_impact") -> pd.DataFrame:
    rows = []
    for f in list(features or TEAM_FEATURES):
        row = {"feature": f}
        for lo, hi in HALVES:
            half = df[df["draft_year"].between(lo, hi)].dropna(subset=[f])
            raw, adj, n = pick_adjusted_correlation(half, f, outcome)
            row[f"{lo} raw"], row[f"{lo} adj"], row[f"{lo} n"] = raw, adj, n
        a, b = row["2010 adj"], row["2016 adj"]
        row["consistent"] = bool(a * b > 0 and abs(a) >= 0.10 and abs(b) >= 0.10)
        rows.append(row)
    return pd.DataFrame(rows).set_index("feature")


def build_team_table(conn: sqlite3.Connection, standings: pd.DataFrame,
                     coaches: pd.DataFrame) -> pd.DataFrame:
    """Every 2010-2020 pick: team context, early minutes per game, NBA outcome."""
    picks, seasons = load_signal_inputs(conn)
    draft_team = pd.read_sql("SELECT player_id, team_id FROM draft_picks", conn)
    signals = build_signal_table(picks, seasons)
    feats = team_features(picks.merge(draft_team, on="player_id"), seasons, standings, coaches)
    return signals.merge(feats.drop(columns=["draft_year"]), on="player_id")


def build_team_report(df: pd.DataFrame) -> str:
    lines: list[str] = []
    add = lines.append
    add("STEP 13: TEAM CONTEXT")
    add("=" * 60)
    add("Spearman with NBA impact in years 3-6, raw and after removing the pick's effect")
    add("(adj); 'consistent' = same sign and 0.10+ in both halves (D46).\n")
    for f, r in team_consistency(df).iterrows():
        add(f"   {f:<20} 2010-15 raw {r['2010 raw']:+.2f} adj {r['2010 adj']:+.2f} (n={r['2010 n']})   "
            f"2016-20 raw {r['2016 raw']:+.2f} adj {r['2016 adj']:+.2f} (n={r['2016 n']})"
            f"{'   CONSISTENT' if r['consistent'] else ''}")
        add(f"      {TEAM_FEATURES[f]}")

    add("\nDo bad teams hand rookies extra minutes? (early minutes per game vs rookie team win %)")
    t = team_consistency(df, ["rookie_team_win"], outcome="mpg")
    r = t.iloc[0]
    add(f"   after removing the pick: 2010-15 {r['2010 adj']:+.2f}, 2016-20 {r['2016 adj']:+.2f}"
        "  (negative = worse teams give more minutes)")

    if df["coach_changes"].notna().any():
        add("\nOutcome percentile by head-coach changes in his first 2 seasons (picks 1-30):")
        q = df[df["overall_pick"] <= 30].dropna(subset=["coach_changes"])
        for k, g in q.groupby("coach_changes"):
            add(f"   {int(k)} change(s): {len(g):>3} players, average pick {g['overall_pick'].mean():4.1f}, "
                f"outcome percentile {g['later_impact_pctile'].mean() * 100:4.0f}")
    return "\n".join(lines) + "\n"
