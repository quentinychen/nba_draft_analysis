"""Step 10, part 2: a pre-draft prospect score and a "best player available" board.

The question (Quentin, 2026-12-19): using only what is known BEFORE the
draft, who is the best player available?

How it works, in plain steps:

  1. TRAINING SET. Every 2010-2020 college pick we matched in step 8: his
     final college season (what teams saw) next to how his NBA career went
     in years 3-6 (`later_impact_pctile`: 0 = worst of all picks, 1 = best).
  2. MODEL. A ridge regression: a weighted sum of the college numbers in
     PROSPECT_FEATURES, with weights chosen to best match the NBA outcome.
     "Ridge" means the weights are pulled toward zero, so one lucky number
     can't dominate (D57). Numbers are put on the same scale first
     (z-scores), so a weight says how much one standard deviation matters.
  3. HONEST TEST. Fit on the 2010-15 drafts, score the 2016-20 drafts it has
     never seen (and the other way round). Compare with the real draft
     order: if our score can't beat where players were actually picked, it
     isn't a better board, and the report says so.
  4. BOARD. Score this season's college regulars (D58) on the same 0-100
     scale (percentile among the 2010-2020 picks' scores), with the three
     past picks whose college numbers were most alike.

The draft pick is NOT one of the inputs: a prospect has no pick yet.
"""

from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from nba_draft.college import add_college_features, build_college_analysis, match_college_picks
from nba_draft.config import (
    BOARD_MIN_GAMES, BOARD_MIN_MINUTES_PCT, BOARD_SIZE, PROSPECT_FEATURES, PROSPECT_RIDGE_PENALTY,
)
from nba_draft.signals import pick_adjusted_correlation, spearman
from nba_draft.watch import percentile_against

TARGET = "later_impact_pctile"
HALVES = [(2010, 2015), (2016, 2020)]


# ---------------------------------------------------------------------------
# 1-2. Fit and score
# ---------------------------------------------------------------------------

def fit_ridge(df: pd.DataFrame, features=PROSPECT_FEATURES, target: str = TARGET,
              penalty: float = PROSPECT_RIDGE_PENALTY) -> dict:
    """Weights for `features` that best predict `target`, pulled toward zero.

    Missing numbers (e.g. no recruiting score) are filled with the training
    median, so a player isn't dropped for one blank.
    """
    features = list(features)
    X = df[features].astype(float)
    medians = X.median()
    X = X.fillna(medians)
    means, stds = X.mean(), X.std(ddof=0).replace(0, 1.0)
    Z = ((X - means) / stds).to_numpy()
    y = df[target].astype(float).to_numpy()
    intercept = y.mean()
    # Ridge solution: (Z'Z + penalty * I) w = Z'(y - mean)
    w = np.linalg.solve(Z.T @ Z + penalty * np.eye(len(features)), Z.T @ (y - intercept))
    return {"features": features, "medians": medians, "means": means, "stds": stds,
            "weights": pd.Series(w, index=features), "intercept": intercept}


def standardize(model: dict, df: pd.DataFrame) -> pd.DataFrame:
    X = df[model["features"]].astype(float).fillna(model["medians"])
    return (X - model["means"]) / model["stds"]


def predict(model: dict, df: pd.DataFrame) -> pd.Series:
    """Predicted outcome percentile (0-1 scale; can stray slightly outside)."""
    return model["intercept"] + standardize(model, df) @ model["weights"]


def weights_table(model: dict) -> pd.DataFrame:
    """What the model leans on, biggest first (per one standard deviation)."""
    w = model["weights"]
    return pd.DataFrame({"feature": w.index, "weight": w.to_numpy()}).sort_values(
        "weight", key=abs, ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 3. Honest test
# ---------------------------------------------------------------------------

def top_k_by_class(df: pd.DataFrame, score: str, k: int = 5) -> float:
    """Average outcome percentile of each class's top `k` college players by `score`."""
    tops = df.sort_values(score, ascending=False).groupby("draft_year").head(k)
    return float(tops[TARGET].mean())


def out_of_sample(df: pd.DataFrame, features=PROSPECT_FEATURES,
                  penalty: float = PROSPECT_RIDGE_PENALTY) -> pd.DataFrame:
    """Fit on one half of the drafts, test on the other, both ways.

    For the test half we report how well three orderings line up with the
    NBA outcome (Spearman, -1..1) and what the top 5 per class turned into:
      - model:  our score alone (what a team could know pre-draft)
      - pick:   the real draft order (what the 30 teams' scouting produced)
      - blend:  average of the two rankings
    plus `model_beyond_pick`: the score's correlation with the outcome after
    the pick's effect is removed (0 = it only knows what the teams knew).
    """
    rows = []
    for train_years, test_years in [(HALVES[0], HALVES[1]), (HALVES[1], HALVES[0])]:
        train = df[df["draft_year"].between(*train_years)]
        test = df[df["draft_year"].between(*test_years)].copy()
        model = fit_ridge(train, features, penalty=penalty)
        test["model"] = predict(model, test)
        test["pick_order"] = -test["overall_pick"]
        test["blend"] = test["model"].rank(pct=True) + test["pick_order"].rank(pct=True)
        row = {"trained_on": f"{train_years[0]}-{train_years[1]}",
               "tested_on": f"{test_years[0]}-{test_years[1]}", "n": len(test)}
        for s in ["model", "pick_order", "blend"]:
            row[f"{s}_corr"] = spearman(test[s], test["later_impact"])
            row[f"{s}_top5"] = top_k_by_class(test, s) * 100
        # Does the score know anything the pick didn't? (pick-adjusted, as in steps 7-8)
        row["model_beyond_pick"] = pick_adjusted_correlation(test, "model", "later_impact")[1]
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 4. Board
# ---------------------------------------------------------------------------

def closest_past_picks(model: dict, history: pd.DataFrame, player: pd.Series,
                       n: int = 3) -> pd.DataFrame:
    """The `n` 2010-2020 picks whose final college season was most like this one
    (straight-line distance across the model's numbers, each as a z-score)."""
    zh = standardize(model, history).to_numpy()
    zp = standardize(model, player.to_frame().T).to_numpy()[0]
    out = history.assign(distance=np.sqrt(((zh - zp) ** 2).sum(axis=1)))
    return out.nsmallest(n, "distance")


def comps_text(model: dict, history: pd.DataFrame, player: pd.Series) -> str:
    c = closest_past_picks(model, history, player)
    return ", ".join(f"{r.player_name} (#{r.overall_pick}, {r.later_impact_pctile * 100:.0f})"
                     for r in c.itertuples())


def score_rows(model: dict, history: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """Add prospect_score (0-100: percentile among the 2010-2020 picks' own scores)."""
    hist_scores = predict(model, history)
    out = rows.copy()
    out["prospect_score"] = percentile_against(hist_scores, predict(model, out)) * 100
    return out


def build_board(model: dict, history: pd.DataFrame, college: pd.DataFrame, season: int,
                size: int = BOARD_SIZE) -> pd.DataFrame:
    """The top `size` college regulars of `season` by prospect score, with comps."""
    pool = add_college_features(college[college["season"] == season])
    pool = pool[(pool["min_pct"] >= BOARD_MIN_MINUTES_PCT) & (pool["g"] >= BOARD_MIN_GAMES)]
    if pool.empty:
        return pool.assign(prospect_score=[], comps=[])
    board = score_rows(model, history, pool).nlargest(size, "prospect_score").reset_index(drop=True)
    board["comps"] = [comps_text(model, history, r) for _, r in board.iterrows()]
    return board


def score_recent_draftees(model: dict, history: pd.DataFrame, college: pd.DataFrame,
                          drafts: pd.DataFrame, aliases: pd.DataFrame | None = None) -> pd.DataFrame:
    """Players drafted after 2020 (not in the training set): their final college
    season's score next to where they were actually picked.

    Only drafts whose last college season is loaded are scored. Without it, a
    2025 draftee would be matched to an older season (say his 2023 freshman
    year) and scored on numbers that weren't his final ones.
    """
    loaded = set(college["season"].unique())
    picks = drafts[drafts["organization_type"].fillna("").str.startswith("College")
                   & drafts["draft_year"].isin(loaded)]
    m = match_college_picks(picks, college, aliases)
    final = m.merge(college, left_on=["torvik_id", "final_season"], right_on=["torvik_id", "season"])
    final = add_college_features(final).merge(
        picks[["player_id", "player_name", "draft_year", "overall_pick"]], on="player_id")
    if final.empty:
        return final.assign(prospect_score=[])
    return score_rows(model, history, final)


def benchmark_scores(model: dict, history: pd.DataFrame, names) -> pd.DataFrame:
    """In-sample scores for named past picks (e.g. the #1-pick busts)."""
    rows = history[history["player_name"].isin(names)]
    return score_rows(model, history, rows)[
        ["player_name", "draft_year", "overall_pick", "prospect_score", TARGET]]


def load_history(conn: sqlite3.Connection) -> pd.DataFrame:
    """The training set: matched 2010-2020 college picks with their outcome."""
    return build_college_analysis(conn).dropna(subset=[TARGET]).reset_index(drop=True)


def nba_so_far(recent: pd.DataFrame, seasons: pd.DataFrame, last_season_start: int
               ) -> tuple[pd.DataFrame, dict]:
    """For post-2020 draftees: NBA minutes per season since the draft, against
    the prospect score and against the real pick. Truly new data for the model.

    Returns (table, {'n', 'score_corr', 'pick_corr', 'score_beyond_pick'}).
    """
    r = recent[recent["draft_year"] <= last_season_start].copy()
    s = seasons[seasons["season"].str[:4].astype(int) <= last_season_start]
    total = s.groupby("player_id")["min"].sum()
    r["seasons_since"] = last_season_start - r["draft_year"] + 1
    r["nba_min_per_season"] = r["player_id"].map(total).fillna(0) / r["seasons_since"]
    if len(r) < 10:
        return r, {"n": len(r), "score_corr": np.nan, "pick_corr": np.nan, "score_beyond_pick": np.nan}
    _, beyond, _ = pick_adjusted_correlation(r, "prospect_score", "nba_min_per_season")
    return r, {"n": len(r),
               "score_corr": spearman(r["prospect_score"], r["nba_min_per_season"]),
               "pick_corr": spearman(-r["overall_pick"], r["nba_min_per_season"]),
               "score_beyond_pick": beyond}
