"""Wing check: does the mispricing wing model (step E, D64-D65) hold up on
wings it has never seen, and which 2026-27 college wings does it flag?

Step E found one model that passed the honest test: for college wings
(6-6 to 6-8), a model trained on 2010-2015 found the wings who beat their
draft slot in 2016-2020, and the other way round. But it was one pass out of
ten experiments, so it could be luck. The cleanest way to find out is new
players: the 2021-2024 college wings.

The problem: those players haven't reached years 3-6 yet, which is what the
model was trained to predict. So the check uses the EARLY version of "beat
the slot" (D66):

    early_beat = his team-adjusted early score, as a percentile of the
                 2010-2020 picks (step 15; 0 if he never reached 500 minutes
                 in his first two seasons)
               - the average of that percentile for 2010-2020 picks within
                 2 slots of his

and, to know what a "good" result looks like on this noisier target, the
same thing for the 2010-2020 wings (each half scored by the other half's
model): the BENCHMARK. If the model works as well on new wings as on old
ones, the new-wing numbers should look like the benchmark.

The pass line is set before looking (D66): beyond the pick +0.10 or more on
the 2021-2024 wings, the same line as D65.

Then the board (D67): the 2026-27 college wings, scored by the wing model
WITHOUT the pick as an input (they haven't been drafted).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from nba_draft.mispricing import BASE_FEATURES, HALVES, slot_expectation
from nba_draft.prospects import fit_ridge, predict
from nba_draft.shot_profile import SIZE_GROUPS, size_group
from nba_draft.signals import pick_adjusted_correlation, spearman

WINGS = "wings (6-6 to 6-8)"
NO_PICK_FEATURES = [f for f in BASE_FEATURES if f != "overall_pick"]
PASS_CORR = 0.10            # D66: same line as D65
FLAG_SHARE = 0.10           # top 10%, as in D65
BOARD_FLAG_PCTILE = 90.0    # D67: rates like the top 10% of 2010-2020 drafted wings
BOARD_DRAFTABLE = 100       # D67: wings in the top 100 of step 10's prospect score
BOOTSTRAP_DRAWS = 2000


# ---------------------------------------------------------------------------
# 1. The early target for the 2021-2024 picks, team-adjusted
# ---------------------------------------------------------------------------

def add_team_adjusted_target(recent: pd.DataFrame, history_adj: pd.DataFrame,
                             watch_adj: pd.DataFrame) -> pd.DataFrame:
    """Add early_pct_adj, early_slot_adj and early_beat_adj to `recent`.

    `history_adj`: the 2010-2020 picks with the team-adjusted early score
    (team_adjust.prepare_history). `watch_adj`: the 2021-2025 picks scored
    the same way (watch.build_watch_list with ADJUSTED_PARTS).
    """
    from nba_draft.watch import percentile_against

    h = history_adj.copy()
    h["early_pct_adj"] = h["early_score"].rank(pct=True).fillna(0.0)   # never 500 minutes = bottom
    w = watch_adj[["player_id", "early_score"]].rename(columns={"early_score": "early_score_adj"})
    out = recent.drop(columns=["early_score_adj"], errors="ignore").merge(w, on="player_id", how="left")
    out["early_pct_adj"] = percentile_against(h["early_score"].dropna(),
                                              out["early_score_adj"]).fillna(0.0)
    out["early_slot_adj"] = slot_expectation(h, out, "early_pct_adj")
    out["early_beat_adj"] = out["early_pct_adj"] - out["early_slot_adj"]
    return out


# ---------------------------------------------------------------------------
# 2. Scoring a group of players and the numbers we judge it by
# ---------------------------------------------------------------------------

def fit_group_model(history: pd.DataFrame, group: str = WINGS, features=BASE_FEATURES) -> dict:
    """The step E model, fit on ALL 2010-2020 college players of one size group."""
    train = history[history["size_group"] == group].dropna(subset=["beat_slot"])
    return fit_ridge(train, features, target="beat_slot")


def judge(scored: pd.DataFrame, target: str, early_pct: str) -> dict:
    """The numbers for one scored group (`flag` column already added).

    beyond_pick: Spearman of flag with the early percentile, pick removed (D65's test).
    top10 / bottom10 / top_quarter: average `target` of those groups, in percentile points.
    vs_group: how much better the top quarter did than the group as a whole,
              which takes out any drift between eras (see D66).
    """
    t = scored.dropna(subset=["flag", target])
    k = max(1, int(round(len(t) * FLAG_SHARE)))
    q = max(1, int(round(len(t) * 0.25)))
    top_q = t.nlargest(q, "flag")[target].mean() * 100
    return {
        "n": len(t),
        "rank_corr": spearman(t["flag"], t[target]),
        "beyond_pick": pick_adjusted_correlation(t, "flag", early_pct)[1],
        "top10": t.nlargest(k, "flag")[target].mean() * 100,
        "bottom10": t.nsmallest(k, "flag")[target].mean() * 100,
        "top_quarter": top_q,
        "group_avg": t[target].mean() * 100,
        "vs_group": top_q - t[target].mean() * 100,
    }


def benchmark(history: pd.DataFrame, features=BASE_FEATURES, group: str = WINGS) -> pd.DataFrame:
    """What the wing model does on the EARLY target for the 2010-2020 wings,
    each half scored by the model trained on the other half (no peeking)."""
    d = history[history["size_group"] == group]
    rows = []
    for train_years, test_years in [(HALVES[0], HALVES[1]), (HALVES[1], HALVES[0])]:
        model = fit_ridge(d[d["draft_year"].between(*train_years)].dropna(subset=["beat_slot"]),
                          features, target="beat_slot")
        t = d[d["draft_year"].between(*test_years)].copy()
        t["flag"] = predict(model, t)
        rows.append({"tested_on": f"{test_years[0]}-{test_years[1]}",
                     **judge(t, "early_beat_slot", "early_pct")})
    return pd.DataFrame(rows)


def score_recent(recent: pd.DataFrame, history: pd.DataFrame, group: str, features) -> pd.DataFrame:
    t = recent[recent["size_group"] == group].copy()
    t["flag"] = predict(fit_group_model(history, group, features), t)
    return t


def recent_check(recent: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """The wing model (with and without the pick) on the 2021-2024 wings, plus
    the guard and big models as a comparison (they failed step E)."""
    rows = []
    for label, features in [("with pick", BASE_FEATURES), ("without pick", NO_PICK_FEATURES)]:
        for group, _, _ in SIZE_GROUPS:
            t = score_recent(recent, history, group, features)
            rows.append({"model": label, "group": group,
                         **judge(t, "early_beat_adj", "early_pct_adj")})
    out = pd.DataFrame(rows)
    wing = out[out["group"] == WINGS]
    out.attrs["passed"] = bool((wing["beyond_pick"] >= PASS_CORR).all())
    return out


def bootstrap_range(scored: pd.DataFrame, draws: int = BOOTSTRAP_DRAWS, seed: int = 0
                    ) -> tuple[float, float, float]:
    """5th, 50th and 95th percentile of beyond_pick when the players are
    resampled with replacement: how much the number could move by luck."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(draws):
        s = scored.sample(len(scored), replace=True, random_state=int(rng.integers(1 << 31)))
        vals.append(pick_adjusted_correlation(s, "flag", "early_pct_adj")[1])
    lo, mid, hi = np.nanpercentile(vals, [5, 50, 95])
    return float(lo), float(mid), float(hi)


def by_class(scored: pd.DataFrame) -> pd.DataFrame:
    """Beyond the pick, one draft class at a time (about 13-27 wings each)."""
    rows = []
    for year, t in scored.groupby("draft_year"):
        rows.append({"draft_year": int(year), "n": len(t),
                     "beyond_pick": pick_adjusted_correlation(t, "flag", "early_pct_adj")[1]})
    return pd.DataFrame(rows)


def played_split(scored: pd.DataFrame) -> dict:
    """Who never reached 500 NBA minutes in two seasons, and the check without them.

    A look AFTER the main test, so it's a clue, not a pass (D66)."""
    never = scored["early_score_adj"].isna()
    q = max(1, int(round(len(scored) * 0.25)))
    top_q = scored.nlargest(q, "flag")
    played = scored[~never]
    return {
        "never_share_all": float(never.mean()),
        "never_share_top_quarter": float(top_q["early_score_adj"].isna().mean()),
        "n_played": len(played),
        "beyond_pick_played": pick_adjusted_correlation(played, "flag", "early_pct_adj")[1],
    }


# ---------------------------------------------------------------------------
# 3. The 2026-27 board: wing flags
# ---------------------------------------------------------------------------

def board_career_share(college: pd.DataFrame, season: int) -> pd.Series:
    """career_share (step 14) for every player in `season`, by torvik_id: share
    of his team's games he played over his college seasons up to `season`."""
    from nba_draft.availability import availability

    c = college[college["season"] <= season][["torvik_id", "season", "team", "g"]]
    # one row per player-season (keep his main team if a season is listed twice)
    c = c.sort_values("g").drop_duplicates(["torvik_id", "season"], keep="last")
    ids = c.loc[c["season"] == season, ["torvik_id"]]
    matches = ids.assign(player_id=ids["torvik_id"], final_season=season)
    a = availability(matches, c)
    return a.set_index("player_id")["career_share"]


def add_wing_scores(rows: pd.DataFrame, history: pd.DataFrame, model: dict) -> pd.DataFrame:
    """wing_score (0-100): where the no-pick wing model rates each row, as a
    percentile of the 2010-2020 drafted wings' own scores. wing_flag = 1 if
    he rates like their top 10% (D67). Non-wings get blanks."""
    from nba_draft.watch import percentile_against

    hist_wings = history[history["size_group"] == WINGS]
    hist_scores = predict(model, hist_wings)
    out = rows.copy()
    is_wing = size_group(out["inches"]) == WINGS
    raw = predict(model, out[is_wing])
    out["wing_score"] = np.nan
    out.loc[is_wing, "wing_score"] = percentile_against(hist_scores, raw).to_numpy() * 100
    out["wing_flag"] = np.where(out["wing_score"].isna(), np.nan,
                                (out["wing_score"] >= BOARD_FLAG_PCTILE).astype(float))
    return out


def wing_board(board: pd.DataFrame, college: pd.DataFrame, history: pd.DataFrame,
               season: int) -> pd.DataFrame:
    """Every wing among the top BOARD_DRAFTABLE of step 10's board, with the
    wing model's score next to the prospect score.

    `board`: step 10's board for `season` (all regulars, with prospect_score,
    from prospects.build_board), which has the college columns the model needs.
    """
    model = fit_group_model(history, WINGS, NO_PICK_FEATURES)
    b = board.nlargest(BOARD_DRAFTABLE, "prospect_score").copy()
    b["board_rank"] = np.arange(1, len(b) + 1)
    b["career_share"] = b["torvik_id"].map(board_career_share(college, season))
    if "ftr" not in b:
        b["ftr"] = np.nan
    b = add_wing_scores(b, history, model)
    return b[b["wing_score"].notna()].sort_values("wing_score", ascending=False)


def wing_weights(history: pd.DataFrame) -> pd.DataFrame:
    """The no-pick wing model's weights (the one the board uses)."""
    from nba_draft.prospects import weights_table

    return weights_table(fit_group_model(history, WINGS, NO_PICK_FEATURES))
