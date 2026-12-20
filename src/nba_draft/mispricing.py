"""Mispricing plan, steps A-E: can pre-draft numbers tell us which picks will
beat (or miss) their draft slot? See docs/analysis/03-mispricing-plan.md.

Step 10's model learned "who becomes good", which NBA teams know too. Here
the target is "who beats his slot" (D64):

    beat_slot = his outcome percentile (NBA impact, years 3-6)
              - what picks within 2 slots of his usually reached
                (all 2010-2020 picks, himself left out)

+0.20 = he ended 20 percentile points above what his slot usually gives.

Experiments, each judged by the same honest test (train on one half of the
drafts, test on the other, both ways):
  A  all college picks
  B  first round only / second round only (teams scout the 2nd round less)
  C  train on the EARLY-NBA version of beat_slot (first 2 seasons), which
     also exists for the 2021-2025 classes (more, fresher players)
  D  add how much he improved from his previous college season
  E  one model per size group (guards, wings, bigs; D59)

A step passes (D65) if, in BOTH directions:
  - "beyond the pick" >= +0.10: Spearman of our score with NBA impact
    after removing the pick's effect, or
  - the flag test: the 10% we rate highest beat their slot by 10+
    percentile points (or the lowest 10% missed it by 10+).
"""

from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from nba_draft.availability import build_availability_table
from nba_draft.config import PROSPECT_FEATURES, PROSPECT_RIDGE_PENALTY
from nba_draft.prospects import fit_ridge, load_history, predict, weights_table
from nba_draft.shot_profile import SIZE_GROUPS, size_group
from nba_draft.signals import build_signal_table, load_signal_inputs, pick_adjusted_correlation

HALVES = [(2010, 2015), (2016, 2020)]
SLOT_BAND = 2                 # picks within 2 slots, as in step 5 (D32)
PASS_CORR = 0.10
PASS_FLAG_POINTS = 10.0
FLAG_SHARE = 0.10

# Inputs: step 10's college numbers + games played (step 14) + shot profile
# (step 11) + the pick itself (allowed now: we're asking who beats HIS slot).
BASE_FEATURES = PROSPECT_FEATURES + ["career_share", "rim_rate", "ftr", "overall_pick"]
CHANGE_STATS = ["bpm", "ft_pct", "three_pct", "usg", "min_pct", "ts"]
CHANGE_FEATURES = [f"{s}_chg" for s in CHANGE_STATS]


# ---------------------------------------------------------------------------
# The target: did he beat his slot?
# ---------------------------------------------------------------------------

def slot_expectation(all_picks: pd.DataFrame, rows: pd.DataFrame, value: str,
                     band: int = SLOT_BAND) -> pd.Series:
    """For each row (player_id, overall_pick): the average `value` of all_picks
    within `band` slots of his pick, leaving him out."""
    pick = all_picks["overall_pick"].to_numpy()
    pid = all_picks["player_id"].to_numpy()
    val = all_picks[value].to_numpy(dtype=float)
    out = []
    for pk, me in zip(rows["overall_pick"], rows["player_id"]):
        m = (np.abs(pick - pk) <= band) & (pid != me) & ~np.isnan(val)
        out.append(val[m].mean() if m.any() else np.nan)
    return pd.Series(out, index=rows.index)


def add_college_changes(df: pd.DataFrame, college: pd.DataFrame) -> pd.DataFrame:
    """<stat>_chg = final college season minus the season before (D: blank for
    one-and-done players, who have no season before)."""
    prev = college[["torvik_id", "season", *CHANGE_STATS]].copy()
    prev["season"] += 1
    prev = prev.rename(columns={s: f"{s}_prev" for s in CHANGE_STATS})
    out = df.merge(prev, on=["torvik_id", "season"], how="left")
    for s in CHANGE_STATS:
        out[f"{s}_chg"] = out[s] - out[f"{s}_prev"]
    out["has_prev_season"] = out["bpm_prev"].notna()
    return out


def early_percentile(signals: pd.DataFrame) -> pd.Series:
    """Early score as a 0-1 percentile; picks who never reached 500 early
    minutes count as the bottom (0), since that IS an early-NBA outcome."""
    return signals["early_score"].rank(pct=True).fillna(0.0)


def build_mispricing_table(conn: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(college picks with every input and target, all 2010-2020 picks)."""
    from nba_draft.signals import add_early_score

    picks, seasons = load_signal_inputs(conn)
    all_picks = add_early_score(build_signal_table(picks, seasons))
    all_picks["early_pct"] = early_percentile(all_picks)

    df = build_availability_table(conn, load_history(conn))
    fga = (df["two_a"] + df["three_a"]).where(lambda s: s > 0)
    df["rim_rate"] = df["rim_a"] / fga
    df = df.merge(all_picks[["player_id", "early_pct"]], on="player_id", how="left")
    df["slot_exp"] = slot_expectation(all_picks, df, "later_impact_pctile")
    df["beat_slot"] = df["later_impact_pctile"] - df["slot_exp"]
    df["early_slot_exp"] = slot_expectation(all_picks, df, "early_pct")
    df["early_beat_slot"] = df["early_pct"] - df["early_slot_exp"]
    college = pd.read_sql("SELECT torvik_id, season, " + ", ".join(CHANGE_STATS)
                          + " FROM college_player_seasons", conn)
    df = add_college_changes(df, college)
    df["size_group"] = size_group(df["inches"])
    return df, all_picks


# ---------------------------------------------------------------------------
# The honest test
# ---------------------------------------------------------------------------

def honest_test(df: pd.DataFrame, features, target: str = "beat_slot",
                extra_train: pd.DataFrame | None = None,
                penalty: float = PROSPECT_RIDGE_PENALTY) -> pd.DataFrame:
    """Fit on one half, test on the other, both ways. Always TESTED on years
    3-6 (beat_slot / later_impact), whatever the training target.

    `extra_train` (e.g. 2021-2025 players for step C) is added to the
    training side of both directions; it's never tested on.
    """
    rows = []
    for train_years, test_years in [(HALVES[0], HALVES[1]), (HALVES[1], HALVES[0])]:
        train = df[df["draft_year"].between(*train_years)]
        if extra_train is not None:
            train = pd.concat([train, extra_train], ignore_index=True)
        train = train.dropna(subset=[target])
        test = df[df["draft_year"].between(*test_years)].copy()
        model = fit_ridge(train, features, target=target, penalty=penalty)
        test["flag_score"] = predict(model, test)
        k = max(1, int(round(len(test) * FLAG_SHARE)))
        top = test.nlargest(k, "flag_score")["beat_slot"].mean() * 100
        bottom = test.nsmallest(k, "flag_score")["beat_slot"].mean() * 100
        beyond = pick_adjusted_correlation(test, "flag_score", "later_impact")[1]
        rows.append({"tested_on": f"{test_years[0]}-{test_years[1]}", "n_train": len(train),
                     "n_test": len(test), "beyond_pick": beyond, "top10_vs_slot": top,
                     "bottom10_vs_slot": bottom})
    out = pd.DataFrame(rows)
    out.attrs["passed"] = passes(out)
    return out


def passes(t: pd.DataFrame) -> str:
    """'' if nothing passes, else which test passed in both directions (D65)."""
    hits = []
    if (t["beyond_pick"] >= PASS_CORR).all():
        hits.append("beyond-pick")
    if (t["top10_vs_slot"] >= PASS_FLAG_POINTS).all():
        hits.append("top-10% flags")
    if (t["bottom10_vs_slot"] <= -PASS_FLAG_POINTS).all():
        hits.append("bottom-10% flags")
    return ", ".join(hits)


def run_experiments(df: pd.DataFrame, recent: pd.DataFrame | None = None) -> list[tuple[str, pd.DataFrame]]:
    """Every experiment A-E, in plan order. `recent` = 2021-2025 picks for C (laptop)."""
    out = []
    out.append(("A  all college picks", honest_test(df, BASE_FEATURES)))
    out.append(("B  first round (1-30)", honest_test(df[df["overall_pick"] <= 30], BASE_FEATURES)))
    out.append(("B  second round (31-60)", honest_test(df[df["overall_pick"] > 30], BASE_FEATURES)))
    out.append(("C  trained on early-NBA target, 2010-2020 only",
                 honest_test(df, BASE_FEATURES, target="early_beat_slot")))
    if recent is not None and len(recent):
        out.append((f"C  + {len(recent)} picks from 2021-2025",
                     honest_test(df, BASE_FEATURES, target="early_beat_slot", extra_train=recent)))
    filled = df.assign(**{f: df[f].fillna(0.0) for f in CHANGE_FEATURES})   # no season before = no change
    out.append(("D  + improvement from previous season", honest_test(filled, BASE_FEATURES + CHANGE_FEATURES)))
    multi = df[df["has_prev_season"]]
    out.append(("D  2+ season players only, base", honest_test(multi, BASE_FEATURES)))
    out.append(("D  2+ season players only, + improvement",
                 honest_test(multi, BASE_FEATURES + CHANGE_FEATURES)))
    for label, _, _ in SIZE_GROUPS:
        out.append((f"E  {label}", honest_test(df[df["size_group"] == label], BASE_FEATURES)))
    return out


def change_correlations(df: pd.DataFrame) -> pd.DataFrame:
    """Each year-over-year change on its own, pick-adjusted, per half."""
    rows = []
    for f in CHANGE_FEATURES:
        row = {"feature": f}
        for lo, hi in HALVES:
            half = df[df["draft_year"].between(lo, hi)].dropna(subset=[f])
            row[f"{lo}-{hi}"] = pick_adjusted_correlation(half, f, "later_impact")[1]
        rows.append(row)
    return pd.DataFrame(rows).set_index("feature")


def flagged_players(df: pd.DataFrame, group: str | None = None, n: int = 8) -> pd.DataFrame:
    """Out-of-sample flags: each half scored by the model trained on the other half."""
    d = df if group is None else df[df["size_group"] == group]
    parts = []
    for train_years, test_years in [(HALVES[0], HALVES[1]), (HALVES[1], HALVES[0])]:
        model = fit_ridge(d[d["draft_year"].between(*train_years)], BASE_FEATURES, target="beat_slot")
        t = d[d["draft_year"].between(*test_years)].copy()
        t["flag_score"] = predict(model, t)
        parts.append(t)
    t = pd.concat(parts)
    cols = ["player_name", "draft_year", "overall_pick", "flag_score", "slot_exp", "later_impact_pctile"]
    return t.nlargest(n, "flag_score")[cols]


def build_mispricing_report(df: pd.DataFrame, experiments, wing_weights: pd.DataFrame | None = None,
                            wing_flags: pd.DataFrame | None = None) -> str:
    lines: list[str] = []
    add = lines.append
    add("MISPRICING PLAN, STEPS A-E: WHO BEATS HIS DRAFT SLOT?")
    add("=" * 68)
    add(f"{len(df)} college picks, 2010-2020. Target: outcome percentile minus what picks within")
    add(f"{SLOT_BAND} slots usually reached. Passes (D65) if, in BOTH directions, beyond-pick >= "
        f"+{PASS_CORR:.2f}")
    add(f"or our top/bottom 10% beat/missed their slot by {PASS_FLAG_POINTS:.0f}+ percentile points.\n")
    add(f"   {'experiment':<46} {'tested':<10} {'beyond':>7} {'top10':>7} {'bot10':>7}")
    for name, t in experiments:
        for i, r in enumerate(t.itertuples()):
            label = name if i == 0 else ""
            add(f"   {label:<46} {r.tested_on:<10} {r.beyond_pick:+7.2f} {r.top10_vs_slot:+7.1f} "
                f"{r.bottom10_vs_slot:+7.1f}")
        add(f"   {'':<46} -> {'PASSES: ' + t.attrs['passed'] if t.attrs['passed'] else 'does not pass'}")
    add("\nD: each college improvement on its own (beyond the pick):")
    for f, r in change_correlations(df).iterrows():
        add(f"   {f:<14} 2010-15 {r['2010-2015']:+.2f}   2016-20 {r['2016-2020']:+.2f}")
    if wing_weights is not None:
        add("\nWhat the wing model leans on (fit on all 2010-2020 wings, per standard deviation):")
        for r in wing_weights.head(8).itertuples():
            add(f"   {r.feature:<14} {r.weight:+.3f}")
    if wing_flags is not None:
        add("\nWings the model rated most above their slot (each scored by the other half's model):")
        for r in wing_flags.itertuples():
            add(f"   {r.player_name:<22} #{r.overall_pick:<3} {r.draft_year}  slot usually "
                f"{r.slot_exp * 100:3.0f}, he reached {r.later_impact_pctile * 100:3.0f}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# C: 2021-2024 picks as extra training data (laptop: needs their NBA seasons)
# ---------------------------------------------------------------------------

def build_recent_training(conn: sqlite3.Connection, all_picks: pd.DataFrame, drafts: pd.DataFrame,
                          seasons: pd.DataFrame, last_season_start: int) -> pd.DataFrame:
    """College picks drafted after 2020 who have had two NBA seasons, with the
    same inputs as the history and the early-NBA target (early_beat_slot).

    Their early score is ranked against the 2010-2020 picks (as in step 9);
    one who never reached 500 early minutes counts as the bottom (0).
    """
    from nba_draft.availability import availability
    from nba_draft.college import add_college_features, load_aliases, match_college_picks
    from nba_draft.signals import early_profile

    d = drafts[drafts["organization_type"].fillna("").str.startswith("College")
               & (drafts["draft_year"] <= last_season_start - 1)]
    college = pd.read_sql("SELECT * FROM college_player_seasons", conn)
    d = d[d["draft_year"].isin(set(college["season"]))]          # final season must be loaded
    if d.empty:
        return pd.DataFrame()
    m = match_college_picks(d, college, load_aliases())
    final = m.merge(college, left_on=["torvik_id", "final_season"], right_on=["torvik_id", "season"])
    final = add_college_features(final).merge(
        d[["player_id", "player_name", "draft_year", "overall_pick"]], on="player_id")
    final = final.merge(availability(m, college[["torvik_id", "season", "team", "g"]]),
                        on="player_id", how="left")
    fga = (final["two_a"] + final["three_a"]).where(lambda s: s > 0)
    final["rim_rate"] = final["rim_a"] / fga

    s = seasons[seasons["season"].str[:4].astype(int) <= last_season_start]
    prof = early_profile(s[s["player_id"].isin(final["player_id"])], d)
    return add_early_target(final, prof, all_picks)


def add_early_target(final: pd.DataFrame, prof: pd.DataFrame, all_picks: pd.DataFrame) -> pd.DataFrame:
    """Add early_pct, early_slot_exp and early_beat_slot to `final` (one row per pick).

    The early score is worked out on the NBA numbers alone (`prof`, from
    early_profile) and only the result is joined back. `final` also holds
    COLLEGE columns with the same names (mpg, ft_pct, ts...), so joining the
    NBA numbers onto it would mix the two up.
    """
    from nba_draft.watch import percentile_against, score_against_history

    nba = final[["player_id"]].merge(prof, on="player_id", how="left")
    nba["early_min"] = nba["early_min"].fillna(0)
    scored = score_against_history(all_picks, nba)[["player_id", "early_score"]]
    out = final.merge(scored, on="player_id", how="left")
    pct = percentile_against(all_picks["early_score"].dropna(), out["early_score"])
    out["early_pct"] = pct.fillna(0.0)               # never reached 500 minutes = bottom
    out["early_slot_exp"] = slot_expectation(all_picks, out, "early_pct")
    out["early_beat_slot"] = out["early_pct"] - out["early_slot_exp"]
    return out
