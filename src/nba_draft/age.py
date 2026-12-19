"""Step 12: exact age at the draft, and whether it beats college class.

Why: step 10's prospect model leans hardest on class year (freshman best),
and analysis 1 found younger picks do better. But class is a rough stand-in
for age: a 19-year-old sophomore and a 21-year-old freshman both exist. A
quick test with the rough age we already had (from NBA season ages, about
half a year off, and missing for picks who never played) suggested age
beats class slightly. This step gets exact birthdates to check properly.

  1. DOWNLOAD each pick's birthdate from stats.nba.com (CommonPlayerInfo,
     one call per player, ~535 college picks of 2010-2020; laptop only,
     about 15-20 minutes). Saved
     row by row in data/raw/birthdates.csv, so a stopped run picks up
     where it left off.
  2. AGE AT DRAFT = years from birthdate to June 25 of the draft year
     (drafts are held in the last week of June; D60).
  3. TESTS, on the 2010-2020 college picks: age and "young for his class"
     (age minus the average age of his class), pick-adjusted, split-half
     (D46); then step 10's model with class year swapped for exact age.
"""

from __future__ import annotations

import csv
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from nba_draft.config import MAX_ATTEMPTS, PROSPECT_FEATURES, RAW_DIR
from nba_draft.prospects import out_of_sample
from nba_draft.signals import pick_adjusted_correlation

BIRTHDATES_PATH = RAW_DIR / "birthdates.csv"
DRAFT_DAY = "06-25"          # month-day used for every draft (D60)
HALVES = [(2010, 2015), (2016, 2020)]


# ---------------------------------------------------------------------------
# 1. Download
# ---------------------------------------------------------------------------

def fetch_birthdate(player_id: int) -> str:
    """'1996-03-14' from stats.nba.com, or '' if the NBA has none."""
    from nba_api.stats.endpoints import commonplayerinfo

    try:
        info = commonplayerinfo.CommonPlayerInfo(player_id=player_id, timeout=60).get_data_frames()[0]
    except KeyError:
        # The site answered, but with no player table (nba_api then fails on
        # 'resultSet'). It happens every time for a few picks who never
        # played in the NBA, so it's "no birthdate", not a hiccup to retry.
        return ""
    if info.empty or not str(info.loc[0, "BIRTHDATE"]).strip():
        return ""
    return str(info.loc[0, "BIRTHDATE"])[:10]


def read_birthdates(path: Path = BIRTHDATES_PATH) -> pd.DataFrame:
    if not Path(path).exists():
        return pd.DataFrame(columns=["player_id", "birthdate"])
    df = pd.read_csv(path, dtype={"birthdate": str}, keep_default_na=False)
    return df.drop_duplicates("player_id", keep="last")


def download_birthdates(player_ids, path: Path = BIRTHDATES_PATH, fetch=fetch_birthdate,
                        pause_seconds: float = 1.5, max_attempts: int = MAX_ATTEMPTS,
                        first_wait: float = 5.0, sleep=time.sleep) -> dict[str, int]:
    """Fetch every player not saved yet, appending one line per player.

    Returns counts: {'saved earlier', 'downloaded', 'failed'}. A failed
    player is simply tried again next run.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set(read_birthdates(path)["player_id"].astype(int))
    todo = [int(p) for p in dict.fromkeys(player_ids) if int(p) not in done]
    counts = {"saved earlier": len(set(map(int, player_ids)) & done), "downloaded": 0, "failed": 0}
    new_file = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["player_id", "birthdate"])
        for i, pid in enumerate(todo, 1):
            if i > 1:
                sleep(pause_seconds)
            wait, value = first_wait, None
            for attempt in range(1, max_attempts + 1):
                try:
                    value = fetch(pid)
                    break
                except Exception as err:   # timeouts, resets
                    if attempt < max_attempts:
                        sleep(wait)
                        wait *= 2
                    else:
                        print(f"  {pid}: failed ({type(err).__name__}: {err}); will retry next run")
            if value is None:
                counts["failed"] += 1
                continue
            w.writerow([pid, value])
            f.flush()                       # saved even if the run is stopped
            counts["downloaded"] += 1
            if i % 50 == 0:
                print(f"  {i} of {len(todo)} done")
    return counts


# ---------------------------------------------------------------------------
# 2. Age at draft
# ---------------------------------------------------------------------------

def age_at_draft(birthdate: pd.Series, draft_year: pd.Series) -> pd.Series:
    """Years (with decimals) from birthdate to June 25 of the draft year."""
    born = pd.to_datetime(birthdate, errors="coerce")
    draft_day = pd.to_datetime(draft_year.astype(int).astype(str) + "-" + DRAFT_DAY)
    return (draft_day - born).dt.days / 365.25


def add_ages(history: pd.DataFrame, birthdates: pd.DataFrame) -> pd.DataFrame:
    """Add exact_age and young_for_class (negative = younger than his class's average)."""
    b = birthdates.assign(player_id=birthdates["player_id"].astype(int))
    df = history.merge(b, on="player_id", how="left")
    df["exact_age"] = age_at_draft(df["birthdate"], df["draft_year"])
    df["young_for_class"] = df["exact_age"] - df.groupby("class_year")["exact_age"].transform("mean")
    return df


# ---------------------------------------------------------------------------
# 3. Tests
# ---------------------------------------------------------------------------

def age_consistency(df: pd.DataFrame, features=("exact_age", "young_for_class", "class_year")
                    ) -> pd.DataFrame:
    rows = []
    for f in features:
        row = {"feature": f}
        for lo, hi in HALVES:
            half = df[df["draft_year"].between(lo, hi)].dropna(subset=[f])
            raw, adj, n = pick_adjusted_correlation(half, f, "later_impact")
            row[f"{lo}-{hi} raw"], row[f"{lo}-{hi}"], row[f"n {lo}"] = raw, adj, n
        a, b = row["2010-2015"], row["2016-2020"]
        row["consistent"] = bool(a * b > 0 and abs(a) >= 0.10 and abs(b) >= 0.10)
        rows.append(row)
    return pd.DataFrame(rows).set_index("feature")


def class_vs_age_models(df: pd.DataFrame) -> pd.DataFrame:
    """Step 10's honest test three ways, on players with a known age."""
    d = df.dropna(subset=["exact_age"])
    no_class = [f for f in PROSPECT_FEATURES if f != "class_year"]
    variants = {"class year (step 10)": PROSPECT_FEATURES,
                "exact age instead": no_class + ["exact_age"],
                "both": PROSPECT_FEATURES + ["exact_age"]}
    return pd.concat([out_of_sample(d, f).assign(model=name) for name, f in variants.items()],
                     ignore_index=True)


def build_age_report(df: pd.DataFrame) -> str:
    lines: list[str] = []
    add = lines.append
    add("STEP 12: AGE AT THE DRAFT")
    add("=" * 60)
    known = df["exact_age"].notna()
    add(f"Birthdates found for {known.sum()} of {len(df)} college picks (2010-2020).")
    add("Average age at the draft by class: " + ", ".join(
        f"{c:.0f}: {a:.1f}" for c, a in df.groupby("class_year")["exact_age"].mean().items()))
    add("(class 1 = freshman ... 4 = senior)\n")
    add("Spearman with NBA impact in years 3-6; adj = after removing the pick's effect.")
    t = age_consistency(df)
    for f, r in t.iterrows():
        add(f"   {f:<16} 2010-15 raw {r['2010-2015 raw']:+.2f} adj {r['2010-2015']:+.2f}   "
            f"2016-20 raw {r['2016-2020 raw']:+.2f} adj {r['2016-2020']:+.2f}"
            f"{'   CONSISTENT' if r['consistent'] else ''}")
    add("\nStep 10's honest test (players with a known age):")
    for r in class_vs_age_models(df).itertuples():
        add(f"   {r.model:<22} tested {r.tested_on}: score {r.model_corr:+.2f}, "
            f"blend {r.blend_corr:+.2f}, beyond pick {r.model_beyond_pick:+.2f}")
    youngest = df[known].nsmallest(5, "exact_age")
    add("\nYoungest picks: " + ", ".join(f"{r.player_name} {r.exact_age:.1f}" for r in youngest.itertuples()))
    return "\n".join(lines) + "\n"


def college_pick_ids(conn: sqlite3.Connection, drafts: pd.DataFrame | None = None) -> list[int]:
    """Every college pick 2010-2020 (and of `drafts`, if given)."""
    ids = pd.read_sql("SELECT player_id FROM draft_picks WHERE organization_type LIKE 'College%'",
                      conn)["player_id"].tolist()
    if drafts is not None:
        more = drafts[drafts["organization_type"].fillna("").str.startswith("College")]
        ids += more["player_id"].tolist()
    return [int(i) for i in dict.fromkeys(ids)]
