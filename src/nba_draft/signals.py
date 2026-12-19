"""Analysis 1: which early NBA numbers predict a steal or a bust?

The question: after a player's first two NBA seasons, can we already tell
whether he'll be a Jokić / Brunson / Draymond (a late pick who becomes a
star), a solid rotation wing like Harrison Barnes, or a bust like Anthony
Bennett? And which numbers tell us?

The big picture:

  1. EARLY: for every pick, add up his first 2 NBA seasons he actually
     played (D38): minutes per game, PIE, true shooting, free-throw %,
     plus-minus per 100 possessions, steals and blocks per 100, and more.
  2. LATER: what he did in seasons 3-6 after the draft (D39): minutes, and
     "impact minutes" (minutes x PIE / 0.10, the same as step 5), plus the
     share of the cap his next contract paid (step 3).
  3. CORRELATE each early number with each later outcome, twice:
        raw         - does it go with a better career at all?
        pick-adjusted - does it still, among players taken at the SAME
                      pick? This is the one that matters for steals: a
                      #3 pick plays more than a #45 pick anyway, so a raw
                      correlation partly just re-discovers draft order.
  4. SCORE: an "early signal score", the average percentile of five early
     numbers (D40), and show what happened to players with high and low
     scores in each part of the draft.

Correlations here are Spearman (rank) correlations: they ask "do players
who rank higher on X also rank higher on Y?", which isn't thrown off by
one huge outlier the way the usual (Pearson) correlation is.

Every function after the database read takes a table and gives a table,
so tests/test_signals.py runs on made-up players.
"""

from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from nba_draft.config import (
    AVERAGE_PIE, EARLY_MIN_MINUTES, EARLY_SCORE_PARTS, EARLY_SEASONS, LATER_FIRST_YEAR,
    LATER_LAST_YEAR, STAR_PERCENTILE, STARTER_LATER_MINUTES, WASHED_OUT_LATER_MINUTES,
)

# The early numbers we test, with a plain-English label for the report.
EARLY_FEATURES = {
    "draft_age": "age at the draft",
    "mpg": "minutes per game",
    "pie": "PIE (all-in-one box score)",
    "ts_pct": "true shooting %",
    "ft_pct": "free-throw %",
    "fg3a_rate": "share of shots that are 3s",
    "ft_rate": "free throws per shot",
    "usg_pct": "usage % (plays he finishes)",
    "pts_100": "points per 100 possessions",
    "ast_pct": "assist %",
    "ast_tov": "assists per turnover",
    "tov_pct": "turnover %",
    "reb_pct": "rebound %",
    "stl_100": "steals per 100",
    "blk_100": "blocks per 100",
    "stocks_100": "steals + blocks per 100",
    "pf_100": "fouls per 100",
    "plus_minus_100": "plus-minus per 100",
    "net_rating": "net rating (on court)",
    "def_rating": "defensive rating (on court)",
}

OUTCOMES = {
    "later_min": "minutes, years 3-6",
    "later_impact": "impact minutes, years 3-6",
    "next_cap_share": "2nd contract, % of cap",
}

# Totals we add up over the early seasons; the rates are rebuilt from them.
_TOTALS = ["gp", "min", "pts", "reb", "ast", "stl", "blk", "tov", "pf", "fga", "fta",
           "ftm", "fg3a", "poss", "plus_minus"]
# Rates the NBA already calculates; we average them weighted by minutes.
_WEIGHTED = ["usg_pct", "ast_pct", "reb_pct", "tov_pct", "net_rating", "def_rating", "pie"]


# ---------------------------------------------------------------------------
# 1. Read the database
# ---------------------------------------------------------------------------

def load_signal_inputs(conn: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(picks, seasons): one row per pick, and every player-season we have."""
    picks = pd.read_sql(
        """SELECT d.player_id, d.draft_year, d.overall_pick, p.player_name,
                  s.verdict, s.next_cap_share
           FROM draft_picks d
           JOIN players p USING (player_id)
           LEFT JOIN second_contracts s USING (player_id)""",
        conn,
    )
    seasons = pd.read_sql("SELECT * FROM player_seasons", conn)
    return picks, seasons


# ---------------------------------------------------------------------------
# 2. Early profile and later outcome
# ---------------------------------------------------------------------------

def _safe_div(a: pd.Series, b: pd.Series) -> pd.Series:
    """a / b, blank where b is 0 (instead of infinity)."""
    return a / b.where(b != 0)


def early_profile(seasons: pd.DataFrame, picks: pd.DataFrame,
                  n_seasons: int = EARLY_SEASONS) -> pd.DataFrame:
    """One row per player who played: his first `n_seasons` NBA seasons, summed up (D38)."""
    s = seasons.copy()
    s["start"] = s["season"].str[:4].astype(int)
    s = s.sort_values(["player_id", "start"])
    s["nth"] = s.groupby("player_id").cumcount() + 1
    s = s[s["nth"] <= n_seasons]

    g = s.groupby("player_id")
    out = g[_TOTALS].sum()
    out["first_start"] = g["start"].min()
    out["first_age"] = g["age"].min()
    # Minutes-weighted average of the NBA's own rates.
    s_w = s.assign(**{c: s[c] * s["min"] for c in _WEIGHTED})
    weighted = s_w.groupby("player_id")[_WEIGHTED].sum()
    for c in _WEIGHTED:
        out[c] = _safe_div(weighted[c], out["min"])

    per100 = out["poss"] / 100
    out["mpg"] = _safe_div(out["min"], out["gp"])
    out["ts_pct"] = _safe_div(out["pts"], 2 * (out["fga"] + 0.44 * out["fta"]))
    out["ft_pct"] = _safe_div(out["ftm"], out["fta"])
    out["fg3a_rate"] = _safe_div(out["fg3a"], out["fga"])
    out["ft_rate"] = _safe_div(out["fta"], out["fga"])
    out["ast_tov"] = _safe_div(out["ast"], out["tov"])
    out["pts_100"] = _safe_div(out["pts"], per100)
    out["stl_100"] = _safe_div(out["stl"], per100)
    out["blk_100"] = _safe_div(out["blk"], per100)
    out["stocks_100"] = _safe_div(out["stl"] + out["blk"], per100)
    out["pf_100"] = _safe_div(out["pf"], per100)
    out["plus_minus_100"] = _safe_div(out["plus_minus"], per100)
    out = out.rename(columns={"min": "early_min", "gp": "early_gp"}).reset_index()

    # Age at the draft, roughly: his age in his first NBA season, minus the
    # seasons he spent elsewhere first (a stash). Good to about half a year.
    out = out.merge(picks[["player_id", "draft_year"]], on="player_id", how="left")
    out["draft_age"] = out["first_age"] - (out["first_start"] - out["draft_year"])
    return out.drop(columns=["draft_year"])


def later_outcome(seasons: pd.DataFrame, picks: pd.DataFrame,
                  first_year: int = LATER_FIRST_YEAR, last_year: int = LATER_LAST_YEAR) -> pd.DataFrame:
    """One row per pick: minutes and impact minutes in years 3-6 after the draft (D39).

    Year 1 is the season that starts in the draft year (2014 draft -> 2014-15).
    Impact minutes = minutes x PIE / 0.10, as in step 5, with a negative
    PIE counted as 0.
    """
    s = seasons.merge(picks[["player_id", "draft_year"]], on="player_id")
    s["year"] = s["season"].str[:4].astype(int) - s["draft_year"] + 1
    s = s[(s["year"] >= first_year) & (s["year"] <= last_year)]
    s = s.assign(impact=s["min"] * s["pie"].clip(lower=0).fillna(0) / AVERAGE_PIE)
    out = s.groupby("player_id").agg(later_min=("min", "sum"), later_impact=("impact", "sum"))
    out = picks[["player_id"]].merge(out.reset_index(), on="player_id", how="left")
    return out.fillna({"later_min": 0.0, "later_impact": 0.0})


def build_signal_table(picks: pd.DataFrame, seasons: pd.DataFrame) -> pd.DataFrame:
    """Every pick with his early profile (blank if he never played) and later outcome."""
    df = (picks.merge(early_profile(seasons, picks), on="player_id", how="left")
               .merge(later_outcome(seasons, picks), on="player_id", how="left"))
    # A player who was never paid again or left the league gets 0% of the cap.
    df["next_cap_share"] = df["next_cap_share"].fillna(0.0)
    df["later_impact_pctile"] = df["later_impact"].rank(pct=True)
    return df


# ---------------------------------------------------------------------------
# 3. Correlations
# ---------------------------------------------------------------------------

def spearman(a: pd.Series, b: pd.Series) -> float:
    """Spearman correlation: rank both columns, then the ordinary correlation of the ranks.

    That is exactly what Spearman is. Doing it by hand means we don't need
    scipy, which pandas asks for when you write .corr(method="spearman").
    """
    return float(a.rank().corr(b.rank()))


def _remove_pick_effect(values: pd.Series, picks: pd.Series) -> pd.Series:
    """What's left of `values` (as ranks) after taking out what draft position explains.

    Fit a straight line of rank(values) on rank(pick) and keep the leftovers
    ("residuals"). A positive leftover means "higher than you'd expect at
    his pick".
    """
    y = values.rank(pct=True)
    x = picks.rank(pct=True)
    slope, intercept = np.polyfit(x, y, 1)
    return y - (slope * x + intercept)


def pick_adjusted_correlation(df: pd.DataFrame, feature: str, outcome: str) -> tuple[float, float, int]:
    """(raw, pick_adjusted, n) Spearman correlations between an early number and an outcome.

    pick_adjusted is a "partial" correlation: both sides have the effect of
    draft position removed first, so it answers "among players taken at
    the same pick, does the one with more X go on to more Y?"
    """
    m = df[[feature, outcome, "overall_pick"]].dropna()
    if len(m) < 10 or m[feature].nunique() < 2 or m[outcome].nunique() < 2:
        return float("nan"), float("nan"), len(m)   # too few players, or nothing varies
    raw = spearman(m[feature], m[outcome])
    rx = _remove_pick_effect(m[feature], m["overall_pick"])
    ry = _remove_pick_effect(m[outcome], m["overall_pick"])
    return float(raw), float(rx.corr(ry)), len(m)


def correlation_table(df: pd.DataFrame, features=None, outcomes=None) -> pd.DataFrame:
    """One row per early number: raw and pick-adjusted correlation with each outcome.

    Only players with EARLY_MIN_MINUTES+ early minutes: below that their
    rates are mostly luck (D34).
    """
    features = features or list(EARLY_FEATURES)
    outcomes = outcomes or list(OUTCOMES)
    q = df[df["early_min"] >= EARLY_MIN_MINUTES]
    rows = []
    for f in features:
        row = {"feature": f}
        for o in outcomes:
            raw, adj, n = pick_adjusted_correlation(q, f, o)
            row[f"{o}_raw"], row[f"{o}_adj"] = raw, adj
        row["n"] = n
        rows.append(row)
    out = pd.DataFrame(rows)
    return out.sort_values("later_impact_adj", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 4. The early signal score and what happened next
# ---------------------------------------------------------------------------

def add_early_score(df: pd.DataFrame, parts=EARLY_SCORE_PARTS) -> pd.DataFrame:
    """Add early_score (0-100) and its fifth (quintile) for players with 500+ early minutes (D40).

    early_score = the average percentile of the parts, among qualified
    players. 90 = near the top on all five; 10 = near the bottom.
    """
    q = df[df["early_min"] >= EARLY_MIN_MINUTES].copy()
    q["early_score"] = q[parts].rank(pct=True).mean(axis=1) * 100
    q["early_fifth"] = pd.qcut(q["early_score"], 5,
                               labels=["bottom 20%", "20-40%", "40-60%", "60-80%", "top 20%"])
    out = df.drop(columns=["early_score", "early_fifth"], errors="ignore")
    return out.merge(q[["player_id", "early_score", "early_fifth"]], on="player_id", how="left")


def add_outcome_labels(df: pd.DataFrame) -> pd.DataFrame:
    """star / starter / washed_out labels from the later outcome (D41)."""
    df = df.copy()
    df["star"] = df["later_impact_pctile"] >= STAR_PERCENTILE
    df["starter"] = df["later_min"] >= STARTER_LATER_MINUTES
    df["washed_out"] = df["later_min"] < WASHED_OUT_LATER_MINUTES
    return df


PICK_RANGES = [(1, 10, "picks 1-10"), (11, 30, "picks 11-30"), (31, 60, "picks 31-60")]


def outcomes_by_score(df: pd.DataFrame, ranges=PICK_RANGES) -> pd.DataFrame:
    """For each pick range and early-score fifth: how many, and % star / starter / washed out."""
    q = df[df["early_score"].notna()]
    parts = []
    for lo, hi, label in ranges:
        r = q[(q["overall_pick"] >= lo) & (q["overall_pick"] <= hi)]
        t = r.groupby("early_fifth", observed=True).agg(
            players=("player_id", "size"), star=("star", "mean"),
            starter=("starter", "mean"), washed_out=("washed_out", "mean"))
        t[["star", "starter", "washed_out"]] = (t[["star", "starter", "washed_out"]] * 100).round(0)
        t.insert(0, "picks", label)
        parts.append(t.reset_index())
    return pd.concat(parts, ignore_index=True)


def role_player_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Medians of the early numbers for 'role players' vs 'washed out' (D42).

    Role players: 5,400+ later minutes but a later PIE under .095, i.e.
    coaches played them a lot although the box score rates them as average
    or below (the Harrison Barnes / KCP / Avery Bradley type).
    Washed out: under 2,000 later minutes. Both among 500+ early minutes.
    """
    q = df[df["early_min"] >= EARLY_MIN_MINUTES].copy()
    later_pie = _safe_div(q["later_impact"] * AVERAGE_PIE, q["later_min"])
    role = q[(q["later_min"] >= STARTER_LATER_MINUTES) & (later_pie < 0.095)]
    washed = q[q["later_min"] < 2000]
    cols = ["overall_pick", "draft_age", "mpg", "pie", "ts_pct", "ft_pct", "fg3a_rate",
            "plus_minus_100", "stl_100", "blk_100", "reb_pct", "tov_pct", "usg_pct"]
    return pd.DataFrame({
        f"role players ({len(role)})": role[cols].median(),
        f"washed out ({len(washed)})": washed[cols].median(),
        f"everyone ({len(q)})": q[cols].median(),
    })


def build_signal_analysis(conn: sqlite3.Connection) -> pd.DataFrame:
    """Read the database and return every pick with early numbers, score and outcome labels."""
    picks, seasons = load_signal_inputs(conn)
    return add_outcome_labels(add_early_score(build_signal_table(picks, seasons)))


# ---------------------------------------------------------------------------
# 5. The printed report
# ---------------------------------------------------------------------------

# Players named in the report so the numbers have faces.
EXAMPLE_PLAYERS = [
    "Nikola Jokić", "Jalen Brunson", "Draymond Green", "Harrison Barnes", "Kawhi Leonard",
    "Khris Middleton", "Mikal Bridges", "Kentavious Caldwell-Pope", "Anthony Bennett",
    "Jarrett Culver", "Dragan Bender", "Markelle Fultz",
]
_SHOW = ["player_name", "draft_year", "overall_pick", "early_score", "mpg", "pie", "ts_pct",
         "ft_pct", "plus_minus_100", "later_min", "later_impact_pctile", "verdict"]


def split_half_check(df: pd.DataFrame, features=("mpg", "pie", "ts_pct", "ft_pct",
                                                 "plus_minus_100", "draft_age", "stocks_100")) -> pd.DataFrame:
    """Pick-adjusted correlation with later impact, for 2010-15 and 2016-20 separately.

    A real signal should show up in both halves. One that's strong in one
    half and gone in the other was probably luck.
    """
    rows = {}
    for lo, hi in [(2010, 2015), (2016, 2020)]:
        half = df[df["draft_year"].between(lo, hi)]
        t = correlation_table(half, list(features), ["later_impact"])
        rows[f"{lo}-{hi}"] = t.set_index("feature")["later_impact_adj"]
    return pd.DataFrame(rows).round(2)


def build_signals_report(df: pd.DataFrame) -> str:
    """The text report printed by scripts/find_signals.py."""
    pd.set_option("display.width", 200)
    lines = []
    add = lines.append
    q = df[df["early_min"] >= EARLY_MIN_MINUTES]
    add(f"Picks: {len(df)}. With {EARLY_MIN_MINUTES}+ minutes in their first {EARLY_SEASONS} "
        f"NBA seasons: {len(q)} (only these get early numbers and a score).")
    add("")
    pick_corr = q[["overall_pick", "later_min", "later_impact", "next_cap_share"]].rank().corr()
    add("For comparison, draft position alone vs later outcome (Spearman; negative = earlier pick does better):")
    add("  " + ", ".join(f"{OUTCOMES[o]}: {pick_corr.loc['overall_pick', o]:+.2f}" for o in OUTCOMES))
    add("")
    add("-- Early numbers vs later outcome (raw, and pick-adjusted = among players taken at the same pick) --")
    t = correlation_table(df)
    t.insert(1, "what it is", t["feature"].map(EARLY_FEATURES))
    add(t.round(2).to_string(index=False))
    add("")
    add("-- Is it stable? Pick-adjusted correlation with later impact, each half of the drafts --")
    add(split_half_check(df).to_string())
    add("")
    add(f"-- What happened next, by early signal score (score = average percentile of {', '.join(EARLY_SCORE_PARTS)}) --")
    add("   star = top 10% of all picks in years 3-6 impact; starter = 5,400+ minutes in years 3-6; "
        "washed out = under 1,000. All in %.")
    add(outcomes_by_score(df).to_string(index=False))
    add("")
    add("-- Example players --")
    add(df[df["player_name"].isin(EXAMPLE_PLAYERS)].sort_values("overall_pick")[_SHOW].round(3).to_string(index=False))
    add("")
    add("-- Late-pick stars (pick 15+, top 10% later impact), lowest early score first: who the score would have missed --")
    stars = df[(df["overall_pick"] >= 15) & df["star"]].sort_values("early_score")
    add(stars[_SHOW].round(3).to_string(index=False))
    add("")
    add("-- Top-10 picks with an early score under 40 --")
    busts = df[(df["overall_pick"] <= 10) & (df["early_score"] < 40)].sort_values("early_score")
    add(busts[_SHOW].round(3).to_string(index=False))
    add("")
    add("-- Role players (lots of later minutes, modest PIE) vs players who washed out: early medians --")
    add(role_player_profile(df).round(3).to_string())
    return "\n".join(lines)
