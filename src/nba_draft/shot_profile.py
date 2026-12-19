"""Step 11: does a prospect's college shot profile tell us anything the pick didn't?

Shot profile = where his shots came from and how often he got fouled:
  three_rate  share of his shots that were 3s
  rim_rate    share at the rim (layups, dunks, putbacks)
  mid_rate    share of 2s away from the rim (the rest)
  ftr         free throws per shot (getting to the line)
  rim_pct, three_pct, ft_pct   how well he made each kind

Same tests as steps 7-8 (pick-adjusted Spearman, split-half rule D46), plus
the same tests inside three size groups, because a big man shooting 3s and
a guard shooting 3s are different stories (D59). Finally each hint is added
to step 10's prospect model to see if the honest test improves.
"""

from __future__ import annotations

import pandas as pd

from nba_draft.college import college_correlations
from nba_draft.config import PROSPECT_FEATURES
from nba_draft.prospects import out_of_sample

SHOT_FEATURES = {
    "three_rate": "share of shots that are 3s",
    "rim_rate": "share of shots at the rim",
    "mid_rate": "share of shots that are 2s away from the rim",
    "ftr": "free throws per shot",
    "rim_pct": "FG % at the rim",
    "three_pct": "3-point %",
    "ft_pct": "free-throw %",
}
# Listed college height, in inches (D59): 6-5 and under, 6-6 to 6-8, 6-9 and up.
SIZE_GROUPS = [("guards (6-5 and under)", 0, 77.5), ("wings (6-6 to 6-8)", 77.5, 80.5),
               ("bigs (6-9 and up)", 80.5, 200)]
HALVES = [(2010, 2015), (2016, 2020)]


def size_group(inches: pd.Series) -> pd.Series:
    out = pd.Series(pd.NA, index=inches.index, dtype="object")
    for label, lo, hi in SIZE_GROUPS:
        out[(inches > lo) & (inches <= hi)] = label
    return out


def consistency_table(df: pd.DataFrame, features=None) -> pd.DataFrame:
    """Pick-adjusted correlation with later impact: all years, each half, and the D46 verdict."""
    features = list(features or SHOT_FEATURES)
    cols = {"all": college_correlations(df, features, ["later_impact"]).set_index("feature")}
    out = pd.DataFrame({"all": cols["all"]["later_impact_adj"]})
    for lo, hi in HALVES:
        half = df[df["draft_year"].between(lo, hi)]
        out[f"{lo}-{hi}"] = college_correlations(half, features, ["later_impact"]).set_index(
            "feature")["later_impact_adj"]
    a, b = out[f"{HALVES[0][0]}-{HALVES[0][1]}"], out[f"{HALVES[1][0]}-{HALVES[1][1]}"]
    out["consistent"] = (a * b > 0) & (a.abs() >= 0.10) & (b.abs() >= 0.10)
    out["n"] = len(df)
    return out.reindex(features)


def by_size(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    groups = size_group(df["inches"])
    return {label: consistency_table(df[groups == label]) for label, _, _ in SIZE_GROUPS}


def add_size_hints(df: pd.DataFrame, hints: list[tuple[str, str]]) -> pd.DataFrame:
    """For each (feature, size group): a column that is the feature (centred) for
    players in that group and 0 for everyone else, so the model can weight it there only."""
    df = df.copy()
    groups = size_group(df["inches"])
    for feature, label in hints:
        df[f"{feature}@{label.split()[0]}"] = (df[feature] - df[feature].mean()).where(
            groups == label, 0.0)
    return df


def model_with_hints(df: pd.DataFrame, hints: list[tuple[str, str]]) -> pd.DataFrame:
    """Step 10's honest test with and without the size-group hints."""
    rows = []
    base = out_of_sample(df).assign(model="step 10 model")
    rows.append(base)
    if hints:
        d = add_size_hints(df, hints)
        extra = [f"{f}@{label.split()[0]}" for f, label in hints]
        rows.append(out_of_sample(d, PROSPECT_FEATURES + extra).assign(model="+ size hints"))
    return pd.concat(rows, ignore_index=True)


def consistent_hints(tables: dict[str, pd.DataFrame]) -> list[tuple[str, str]]:
    return [(f, label) for label, t in tables.items() for f in t.index[t["consistent"]]]


def build_shot_report(df: pd.DataFrame) -> str:
    lines: list[str] = []
    add = lines.append
    add("STEP 11: COLLEGE SHOT PROFILE")
    add("=" * 60)
    add("Pick-adjusted Spearman with NBA impact in years 3-6 (0 = tells us nothing the pick")
    add("didn't). 'consistent' = same sign and 0.10+ in both halves (rule D46).\n")

    def table(t: pd.DataFrame, title: str) -> None:
        add(f"{title} (n={int(t['n'].iloc[0])})")
        add(f"   {'number':<12} {'all':>6} {'2010-15':>8} {'2016-20':>8}")
        for f, r in t.iterrows():
            add(f"   {f:<12} {r['all']:+6.2f} {r['2010-2015']:+8.2f} {r['2016-2020']:+8.2f}"
                f"{'   CONSISTENT' if r['consistent'] else ''}")
        add("")

    table(consistency_table(df), "All college picks")
    sizes = by_size(df)
    for label, t in sizes.items():
        table(t, label)
    hints = consistent_hints(sizes)
    add("Consistent inside a size group: " + (", ".join(f"{f} for {g}" for f, g in hints) or "none"))
    add(f"(With 7 numbers x 3 groups = 21 tries, one or two can pass by luck.)\n")
    add("Step 10's honest test, with and without those hints:")
    for r in model_with_hints(df, hints).itertuples():
        add(f"   {r.model:<14} tested {r.tested_on}: score corr {r.model_corr:+.2f}, "
            f"blend {r.blend_corr:+.2f}, beyond pick {r.model_beyond_pick:+.2f}")
    return "\n".join(lines) + "\n"
