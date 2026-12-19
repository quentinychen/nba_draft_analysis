"""Step 14: injuries and games missed in college. Do prospects who missed
time before the draft turn out worse than their slot?

Torvik doesn't say WHY a player missed games (injury, suspension, a late
eligibility ruling), only how many he played, so this is "availability",
not a medical record (D62). Everything here is known before the draft, so
it could go on a prospect board.

  team games   = the most games any player on that team played that season
                 (Torvik has no team schedule; a full-time starter's count
                 is a close stand-in)
  final_share  = his games / team games in his final college season
  career_share = the same over all his college seasons (up to 5 before the draft)
  missed_big   = 1 if in any college season he played under 60% of team games
"""

from __future__ import annotations

import sqlite3

import pandas as pd

from nba_draft.config import PROSPECT_FEATURES
from nba_draft.prospects import out_of_sample
from nba_draft.signals import pick_adjusted_correlation

MISSED_BIG_SHARE = 0.60
HALVES = [(2010, 2015), (2016, 2020)]
AVAILABILITY_FEATURES = {
    "final_share": "share of team games played, final college season",
    "career_share": "share of team games played, whole college career",
    "missed_big": "missed 40%+ of a college season (1/0)",
}


def team_games(college: pd.DataFrame) -> pd.Series:
    """Games per team-season: the most any of its players played."""
    return college.groupby(["team", "season"])["g"].max().rename("team_g")


def availability(matches: pd.DataFrame, college: pd.DataFrame, lookback: int = 5) -> pd.DataFrame:
    """One row per matched pick: final_share, career_share, worst_share, missed_big.

    `matches`: player_id, torvik_id, final_season (step 8's college_matches).
    `college`: torvik_id, season, team, g (college_player_seasons).
    """
    c = college[["torvik_id", "season", "team", "g"]].join(team_games(college), on=["team", "season"])
    s = matches.merge(c, on="torvik_id")
    s = s[(s["season"] <= s["final_season"]) & (s["season"] > s["final_season"] - lookback)].copy()
    s["share"] = s["g"] / s["team_g"]
    per = s.groupby("player_id").agg(games=("g", "sum"), team_games=("team_g", "sum"),
                                     worst_share=("share", "min"))
    per["career_share"] = per["games"] / per["team_games"]
    per["final_share"] = s[s["season"] == s["final_season"]].set_index("player_id")["share"]
    per["missed_big"] = (per["worst_share"] < MISSED_BIG_SHARE).astype(float)
    return per[["final_share", "career_share", "worst_share", "missed_big"]].reset_index()


def build_availability_table(conn: sqlite3.Connection, history: pd.DataFrame) -> pd.DataFrame:
    matches = pd.read_sql("SELECT player_id, torvik_id, final_season FROM college_matches", conn)
    college = pd.read_sql("SELECT torvik_id, season, team, g FROM college_player_seasons", conn)
    return history.merge(availability(matches, college), on="player_id", how="left")


def build_availability_report(df: pd.DataFrame) -> str:
    lines: list[str] = []
    add = lines.append
    add("STEP 14: INJURIES AND GAMES MISSED IN COLLEGE")
    add("=" * 60)
    add("Spearman with NBA impact in years 3-6, raw and after removing the pick (adj).")
    for f, label in AVAILABILITY_FEATURES.items():
        parts = []
        for lo, hi in HALVES:
            raw, adj, n = pick_adjusted_correlation(df[df["draft_year"].between(lo, hi)], f, "later_impact")
            parts.append(f"{lo}-{str(hi)[2:]} raw {raw:+.2f} adj {adj:+.2f}")
        add(f"   {f:<13} {'   '.join(parts)}")
        add(f"      {label}")

    add(f"\nPicks who missed 40%+ of a college season vs everyone else:")
    for k, g in df.groupby("missed_big"):
        add(f"   {'missed big' if k else 'did not':<11} {len(g):>3} players, average pick "
            f"{g['overall_pick'].mean():4.1f}, outcome percentile {g['later_impact_pctile'].mean() * 100:3.0f}")

    add("\nThe 12 picks who played the smallest share of their final season:")
    for r in df.nsmallest(12, "final_share").itertuples():
        add(f"   {r.player_name:<22} #{r.overall_pick:<3} {r.draft_year}  played {r.final_share:4.0%}  "
            f"outcome percentile {r.later_impact_pctile * 100:3.0f}")

    add("\nStep 10's honest test, with and without availability:")
    for name, extra in [("step 10 model", []), ("+ availability", list(AVAILABILITY_FEATURES))]:
        for r in out_of_sample(df, PROSPECT_FEATURES + extra).itertuples():
            add(f"   {name:<15} tested {r.tested_on}: score {r.model_corr:+.2f}, "
                f"blend {r.blend_corr:+.2f}, beyond pick {r.model_beyond_pick:+.2f}")
    return "\n".join(lines) + "\n"
