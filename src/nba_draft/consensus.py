"""New-data plan, source 2: consensus big boards (2020 pilot).

The question: the pick is one team's choice on one night. A consensus big
board says where the public experts ranked a player. If teams know more
than the public, players who slid past their consensus rank should do
WORSE than their slot (the teams were right to pass). If teams overthink
it, they should do BETTER. Either way, "slide" (pick minus consensus rank)
would add something beyond the pick.

Pilot data: one compilation of 2020 rankings, about 140 prospects, from
six mock drafts, five analysts' boards and seven statistical models, shared
publicly as a GitHub gist (data credited to Jesse Fischer, @jessefischer33):
https://gist.github.com/benjaminrobinson/e9b4b259dfe5026174fcc961e3eb89c5
It's read from the gist's web page (the page shows the CSV as a table) and
saved to data/raw/consensus/consensus_2020.csv. Not committed, not
republished: personal, non-commercial use, like every source here.

One draft is ~60 players, far under the ~100 needed to pass our test (D69),
so the pilot is EXPLORATORY: it tells us whether collecting 2010-2019 boards
by hand is worth the evenings, not whether boards beat the pick.
"""

from __future__ import annotations

import html
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from nba_draft.config import RAW_DIR
from nba_draft.signals import pick_adjusted_correlation, spearman

CONSENSUS_RAW_DIR = RAW_DIR / "consensus"
GIST_2020_URL = "https://gist.github.com/benjaminrobinson/e9b4b259dfe5026174fcc961e3eb89c5"
EXPERT_KINDS = ("Mock", "Analyst")    # people: mock drafts and big boards
MODEL_KINDS = ("Model",)              # stat models, kept separate (D75)
BOOTSTRAP_DRAWS = 2000


# ---------------------------------------------------------------------------
# 1. Get the 2020 rankings
# ---------------------------------------------------------------------------

def parse_gist_table(page: str) -> pd.DataFrame:
    """The gist page shows the CSV as an HTML table. Its first row is the
    source TYPE (Mock / Analyst / Model), its second the source NAME. Returns
    one row per prospect: name, then one column per source, e.g.
    'Mock:@espn', with the rank (blank = that source didn't rank him)."""
    i = page.find('<table class="js-csv-data')
    if i < 0:
        raise ValueError("No CSV table found on the gist page.")
    table = page[i:page.find("</table>", i)]
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S):
        cells = re.findall(r"<t[hd](?![^>]*blob-num)[^>]*>(.*?)</t[hd]>", tr, re.S)
        rows.append([html.unescape(re.sub("<[^>]+>", "", c)).strip() for c in cells])
    return rows_to_table(rows)


def rows_to_table(rows: list[list[str]]) -> pd.DataFrame:
    kinds, names = rows[0], rows[1]
    cols = [n if not k else f"{k}:{n}" for k, n in zip(kinds, names)]
    t = pd.DataFrame(rows[2:], columns=cols).rename(columns={"name": "prospect"})
    for c in t.columns:
        if ":" in c:
            t[c] = pd.to_numeric(t[c], errors="coerce")
    return t.drop(columns=["url"], errors="ignore")


def download_2020(raw_dir: Path = CONSENSUS_RAW_DIR, fetch=None) -> Path:
    """Save the 2020 table as CSV once (re-runs reuse the file)."""
    dest = Path(raw_dir) / "consensus_2020.csv"
    if dest.exists():
        return dest
    if fetch is None:
        import urllib.request

        def fetch(url):
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read().decode("utf-8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    parse_gist_table(fetch(GIST_2020_URL)).to_csv(dest, index=False, encoding="utf-8")
    return dest


# ---------------------------------------------------------------------------
# 2. Consensus ranks
# ---------------------------------------------------------------------------

def name_key(name: str) -> str:
    """'Nikola Jokić' -> 'nikola jokic'; 'Kenyon Martin Jr.' -> 'kenyon martin'."""
    n = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[^a-z ]", "", n.replace("-", " "))
    n = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n)
    return " ".join(n.split())


def consensus_rank(board: pd.DataFrame, kinds) -> pd.Series:
    """One consensus rank per prospect from the sources of these kinds (D75).

    A prospect a source didn't rank gets that source's last rank + 1 (it
    thought he was worse than everyone it ranked). The ranks are averaged
    over sources and the averages re-ranked 1, 2, 3 ... (ties share).
    """
    cols = [c for c in board.columns if c.split(":")[0] in kinds]
    filled = board[cols].apply(lambda s: s.fillna(s.max() + 1))
    return filled.mean(axis=1).rank(method="min")


def add_consensus(board: pd.DataFrame) -> pd.DataFrame:
    b = board.copy()
    b["expert_rank"] = consensus_rank(b, EXPERT_KINDS)
    b["model_rank"] = consensus_rank(b, MODEL_KINDS)
    b["key"] = b["prospect"].map(name_key)
    return b


def match_board(picks: pd.DataFrame, board: pd.DataFrame) -> pd.DataFrame:
    """Picks (player_id, player_name, overall_pick ...) with their ranks.
    A pick nobody ranked gets the board's last rank + 1 on both."""
    b = add_consensus(board)
    out = picks.assign(key=picks["player_name"].map(name_key)).merge(
        b[["key", "expert_rank", "model_rank"]], on="key", how="left")
    out["on_board"] = out["expert_rank"].notna()
    for c in ["expert_rank", "model_rank"]:
        out[c] = out[c].fillna(len(b) + 1)
    out["slide"] = out["overall_pick"] - out["expert_rank"]
    return out.drop(columns=["key"])


# ---------------------------------------------------------------------------
# 3. The pilot test (exploratory, one draft)
# ---------------------------------------------------------------------------

def bootstrap_range(df: pd.DataFrame, feature: str, outcome: str, draws: int = BOOTSTRAP_DRAWS,
                    seed: int = 0) -> tuple[float, float]:
    """Middle 90% of the beyond-the-pick correlation when the players are
    resampled: the 'luck range' (as in the wing check)."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(draws):
        s = df.iloc[rng.integers(0, len(df), len(df))]
        _, adj, _ = pick_adjusted_correlation(s, feature, outcome)
        if not np.isnan(adj):
            vals.append(adj)
    return (float(np.percentile(vals, 5)), float(np.percentile(vals, 95))) if vals else (np.nan, np.nan)


def pilot_table(df: pd.DataFrame, outcome: str = "later_impact") -> pd.DataFrame:
    """How well does each ranking predict years 3-6, on its own and beyond the pick?"""
    rows = []
    for label, col in [("actual pick", "overall_pick"), ("expert consensus rank", "expert_rank"),
                       ("stat-model consensus rank", "model_rank"),
                       ("slide (pick minus expert rank)", "slide")]:
        m = df[list(dict.fromkeys([col, outcome, "overall_pick"]))].dropna()
        raw = spearman(-m[col], m[outcome])         # lower rank = better, so flip the sign
        if col == "overall_pick":
            adj, lo, hi = np.nan, np.nan, np.nan
        else:
            d = df.assign(x=-df[col])
            _, adj, _ = pick_adjusted_correlation(d, "x", outcome)
            lo, hi = bootstrap_range(d, "x", outcome)
        rows.append({"ranking": label, "with years 3-6": raw, "beyond the pick": adj,
                     "luck range low": lo, "luck range high": hi, "n": len(m)})
    return pd.DataFrame(rows)


def biggest_slides(df: pd.DataFrame, n: int = 8) -> tuple[pd.DataFrame, pd.DataFrame]:
    cols = ["player_name", "overall_pick", "expert_rank", "model_rank", "slide", "beat_slot"]
    return df.nlargest(n, "slide")[cols], df.nsmallest(n, "slide")[cols]


def build_consensus_table(conn: sqlite3.Connection, board: pd.DataFrame, year: int = 2020) -> pd.DataFrame:
    """The year's picks with ranks, years 3-6 impact and beat_slot (D64)."""
    from nba_draft.mispricing import slot_expectation
    from nba_draft.signals import build_signal_table, load_signal_inputs

    picks, seasons = load_signal_inputs(conn)
    allp = build_signal_table(picks, seasons)
    allp["beat_slot"] = allp["later_impact_pctile"] - slot_expectation(allp, allp, "later_impact_pctile")
    return match_board(allp[allp["draft_year"] == year], board)


def build_consensus_report(df: pd.DataFrame, board: pd.DataFrame) -> str:
    pd.set_option("display.width", 200)
    fmt = lambda t: t.round(2).to_string(index=False)  # noqa: E731
    srcs = [c for c in board.columns if ":" in c]
    lines = ["CONSENSUS BOARDS: 2020 PILOT (exploratory: one draft, D69)", "=" * 60,
             f"{len(board)} prospects ranked by {len(srcs)} sources "
             f"({sum(c.startswith(EXPERT_KINDS) for c in srcs)} mock drafts and boards, "
             f"{sum(c.startswith(MODEL_KINDS) for c in srcs)} stat models).",
             f"2020 picks matched to the board: {int(df['on_board'].sum())} of {len(df)}; "
             f"not ranked: {', '.join(df.loc[~df['on_board'], 'player_name']) or 'none'}", "",
             "HOW EACH RANKING GOES WITH NBA IMPACT IN YEARS 3-6 (Spearman; bigger = better)",
             "'beyond the pick' removes what the actual pick predicts; luck range = middle 90%",
             "of 2,000 resamples of the 60 players", fmt(pilot_table(df)), ""]
    fell, rose = biggest_slides(df)
    lines += ["FELL FURTHEST PAST THE EXPERTS (slide = pick minus expert rank)", fmt(fell), "",
              "TAKEN FURTHEST AHEAD OF THE EXPERTS", fmt(rose), ""]
    return "\n".join(lines)
