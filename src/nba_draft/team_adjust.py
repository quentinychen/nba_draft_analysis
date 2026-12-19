"""Step 15: rookie minutes adjusted for team quality (the steal watch, fixed).

Step 13 found that, at the same draft slot, rookies on bad teams play
clearly more minutes (-0.33 and -0.34 after removing the pick). Minutes per
game is one of the five parts of the early score (analysis 1, step 9), so
part of a high score can just mean "his team had minutes to give."

The fix, in plain steps (D63):
  1. For every player, his team's win % in his first two NBA seasons,
     weighted by his minutes on each team (step 13's standings).
  2. Among the 2010-2020 picks, fit a straight line: early minutes per game
     against that win %. The slope says how many extra minutes a rookie
     gets per point of team losing.
  3. Adjusted minutes = his minutes minus what his team's record alone
     would explain: mpg - slope x (his team's win % - average win %).
     A rookie on a 20-win team loses a few minutes; one on a 55-win team
     gains a few.
  4. Use the adjusted minutes in place of raw minutes in the early score,
     and test whether the score predicts seasons 3-6 better.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from nba_draft.config import EARLY_MIN_MINUTES, EARLY_SCORE_PARTS, EARLY_SEASONS
from nba_draft.signals import add_early_score, pick_adjusted_correlation, spearman

ADJUSTED_PARTS = ["mpg_team_adj" if p == "mpg" else p for p in EARLY_SCORE_PARTS]
HALVES = [(2010, 2015), (2016, 2020)]


def early_team_win(seasons: pd.DataFrame, standings: pd.DataFrame,
                   n_seasons: int = EARLY_SEASONS) -> pd.Series:
    """player_id -> his teams' win % over his first `n_seasons` seasons, weighted by his minutes."""
    s = seasons[["player_id", "season", "team_id", "min"]].copy()
    s["start"] = s["season"].str[:4].astype(int)
    s = s.sort_values(["player_id", "start"])
    s = s[s.groupby("player_id").cumcount() < n_seasons]
    win = standings[["season", "team_id", "win_pct"]].drop_duplicates(["season", "team_id"])
    s = s.merge(win, on=["season", "team_id"], how="left").dropna(subset=["win_pct"])
    s["w"] = s["min"].clip(lower=1)                   # a 0-minute season still counts a little
    g = s.assign(x=s["win_pct"] * s["w"]).groupby("player_id")
    return (g["x"].sum() / g["w"].sum()).rename("early_team_win")


def fit_minutes_adjustment(history: pd.DataFrame) -> dict:
    """Straight-line fit of early mpg on team win % among qualified 2010-2020 picks."""
    q = history[(history["early_min"] >= EARLY_MIN_MINUTES)].dropna(subset=["mpg", "early_team_win"])
    slope, intercept = np.polyfit(q["early_team_win"], q["mpg"], 1)
    return {"slope": float(slope), "intercept": float(intercept),
            "mean_win": float(q["early_team_win"].mean()), "n": len(q)}


def add_adjusted_minutes(df: pd.DataFrame, adj: dict) -> pd.DataFrame:
    """mpg_team_adj = mpg - slope x (team win % - average). Players with no
    team record found keep their raw minutes."""
    df = df.copy()
    shift = adj["slope"] * (df["early_team_win"] - adj["mean_win"])
    df["mpg_team_adj"] = df["mpg"] - shift.fillna(0)
    return df


def prepare_history(history: pd.DataFrame, seasons: pd.DataFrame, standings: pd.DataFrame
                    ) -> tuple[pd.DataFrame, dict]:
    """History with early_team_win, mpg_team_adj and BOTH early scores
    (early_score_raw = analysis 1's; early_score = the adjusted one)."""
    h = history.drop(columns=["early_team_win"], errors="ignore").merge(
        early_team_win(seasons, standings), on="player_id", how="left")
    adj = fit_minutes_adjustment(h)
    h = add_adjusted_minutes(h, adj)
    raw = add_early_score(h)[["player_id", "early_score"]].rename(columns={"early_score": "early_score_raw"})
    h = add_early_score(h, ADJUSTED_PARTS).merge(raw, on="player_id", how="left")
    return h, adj


def compare_scores(h: pd.DataFrame) -> pd.DataFrame:
    """Raw vs adjusted, for minutes alone and the whole early score: Spearman
    with NBA impact in years 3-6 after removing the pick, in each half."""
    q = h[h["early_min"] >= EARLY_MIN_MINUTES]
    rows = []
    for label, col in [("minutes per game (raw)", "mpg"), ("minutes, team-adjusted", "mpg_team_adj"),
                       ("early score (raw)", "early_score_raw"),
                       ("early score, team-adjusted", "early_score")]:
        row = {"number": label}
        for lo, hi in HALVES:
            half = q[q["draft_year"].between(lo, hi)]
            raw, adj, n = pick_adjusted_correlation(half, col, "later_impact")
            row[f"{lo}-{hi} raw"], row[f"{lo}-{hi} adj"] = raw, adj
        rows.append(row)
    return pd.DataFrame(rows)


def biggest_movers(h: pd.DataFrame, n: int = 6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Who the adjustment helps most and hurts most (by early-score change)."""
    q = h[h["early_score"].notna() & h["early_score_raw"].notna()].assign(
        change=lambda d: d["early_score"] - d["early_score_raw"])
    cols = ["player_name", "draft_year", "overall_pick", "early_team_win", "mpg", "mpg_team_adj",
            "early_score_raw", "early_score", "change"]
    return q.nlargest(n, "change")[cols], q.nsmallest(n, "change")[cols]


def build_adjust_report(h: pd.DataFrame, adj: dict, watch: pd.DataFrame | None = None,
                        watch_raw: pd.DataFrame | None = None) -> str:
    lines: list[str] = []
    add = lines.append
    add("STEP 15: ROOKIE MINUTES ADJUSTED FOR TEAM QUALITY")
    add("=" * 60)
    add(f"Fit on {adj['n']} qualified 2010-2020 picks: early minutes per game = "
        f"{adj['intercept']:.1f} {adj['slope']:+.1f} x team win %.")
    diff = adj["slope"] * (0.300 - 0.500)
    add(f"So from the record alone, a rookie on a .300 team gets {abs(diff):.1f} "
        f"{'more' if diff > 0 else 'fewer'} minutes per game than one on a .500 team.\n")
    add("Spearman with NBA impact in years 3-6; adj = after removing the pick's effect.")
    for r in compare_scores(h).itertuples(index=False):
        add(f"   {r[0]:<28} 2010-15 raw {r[1]:+.2f} adj {r[2]:+.2f}   2016-20 raw {r[3]:+.2f} adj {r[4]:+.2f}")
    up, down = biggest_movers(h)
    add("\nScore went up most:")
    for r in up.itertuples():
        add(f"   {r.player_name:<24} #{r.overall_pick:<3} {r.draft_year}  team {r.early_team_win:.3f}  "
            f"mpg {r.mpg:4.1f} -> {r.mpg_team_adj:4.1f}  score {r.early_score_raw:3.0f} -> {r.early_score:3.0f}")
    add("Score went down most:")
    for r in down.itertuples():
        add(f"   {r.player_name:<24} #{r.overall_pick:<3} {r.draft_year}  team {r.early_team_win:.3f}  "
            f"mpg {r.mpg:4.1f} -> {r.mpg_team_adj:4.1f}  score {r.early_score_raw:3.0f} -> {r.early_score:3.0f}")

    if watch is not None and watch_raw is not None:
        both = watch[["player_id", "player_name", "draft_year", "overall_pick", "early_score", "zone"]].merge(
            watch_raw[["player_id", "early_score", "zone"]], on="player_id", suffixes=("", "_raw"))
        moved = both[both["zone"] != both["zone_raw"]].sort_values(["draft_year", "overall_pick"])
        add(f"\nSteal watch 2021-2025: {len(moved)} players change zone with the adjustment:")
        for r in moved.itertuples():
            add(f"   {r.player_name:<24} #{r.overall_pick:<3} {r.draft_year}  "
                f"{r.early_score_raw:3.0f} {r.zone_raw} -> {r.early_score:3.0f} {r.zone}")
    return "\n".join(lines) + "\n"
