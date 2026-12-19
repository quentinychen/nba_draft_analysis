"""Step 3: what each drafted player was paid, and the "market verdict".

The big picture, in four stages:

  1. DOWNLOAD three CSV files from a published salary dataset on GitHub
     (salary history, today's contracts, and the salary cap per season).
  2. MATCH each salary row to one of our 660 drafted players. Most rows carry
     the NBA's own player ID, the same ID our database uses, so they join
     directly. Rows without an ID are matched by name, carefully.
  3. WORK OUT the rookie deal: each player's first (up to) 4 paid seasons.
  4. WORK OUT the verdict: what the league paid him the season after that,
     as a share of the salary cap (minimum / rotation / starter / max), or
     whether he was out of the league.

Everything here is a plain function that takes tables in and gives tables
out, so the tests can feed in small made-up tables with no internet.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from pathlib import Path
from typing import Callable

import pandas as pd

from nba_draft.config import (
    NEW_DEAL_JUMP_FACTOR, NEW_DEAL_MIN_CAP_SHARE, REFERENCE_DIR, ROOKIE_DEAL_SEASONS,
    SALARY_RAW_DIR, SALARY_SOURCE_BASE, SALARY_SOURCE_FILES, VERDICT_CAP_SHARE_TIERS,
    VERDICT_TOP_TIER,
)

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def season_label(end_year: int) -> str:
    """2016 -> '2015-16'. The salary source names a season by the year it ends."""
    return f"{end_year - 1}-{str(end_year)[-2:]}"


def season_end_year(label: str) -> int:
    """'2015-16' -> 2016 (the reverse of season_label)."""
    start = int(label[:4])
    return start + 1


# Name endings the salary source often leaves off ("Michael Porter" for
# "Michael Porter Jr."). We drop them from both sides before comparing.
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def normalize_name(name: str) -> str:
    """Make two spellings of a name comparable.

    'Dennis Schröder' -> 'dennis schroder', 'P.J. Tucker' -> 'pj tucker',
    'Gary Payton II' -> 'gary payton'. Steps: remove accents, lower-case,
    drop dots and apostrophes, treat hyphens as spaces, drop Jr./II etc.
    """
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))  # ö -> o
    text = text.lower().replace(".", "").replace("'", "").replace("’", "").replace("-", " ")
    words = [w for w in text.split() if w not in _SUFFIXES]
    return " ".join(words)


# ---------------------------------------------------------------------------
# Stage 1: download
# ---------------------------------------------------------------------------

def _download(url: str, dest: Path) -> None:
    """Save one file from the internet to disk (urllib ships with Python)."""
    import urllib.request
    with urllib.request.urlopen(url, timeout=60) as resp:
        dest.write_bytes(resp.read())


def download_salary_sources(raw_dir: Path = SALARY_RAW_DIR, refresh: bool = False,
                            download: Callable[[str, Path], None] = _download) -> dict[str, Path]:
    """Download the three salary CSVs into data/raw/salaries/.

    Files already there are reused (no internet needed) unless refresh=True.
    That's 3 small files once, so there's no need for pauses or retries here.
    `download` can be swapped for a fake in tests.
    """
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for key, filename in SALARY_SOURCE_FILES.items():
        dest = raw_dir / filename
        if refresh or not dest.exists():
            print(f"  downloading {filename} ...")
            download(f"{SALARY_SOURCE_BASE}/{filename}", dest)
        else:
            print(f"  using saved copy of {filename}")
        paths[key] = dest
    return paths


def read_salary_sources(paths: dict[str, Path]) -> dict[str, pd.DataFrame]:
    return {key: pd.read_csv(path) for key, path in paths.items()}


# ---------------------------------------------------------------------------
# Stage 2: tidy the raw files and match rows to our players
# ---------------------------------------------------------------------------

def tidy_history(raw: pd.DataFrame) -> pd.DataFrame:
    """The salary history file -> columns: source_name, nba_id, season_end, team, salary_usd."""
    out = pd.DataFrame({
        "source_name": raw["player"].astype(str).str.strip(),
        # IDs are stored like 1626157.0 because the column has blanks; make
        # them whole numbers that can be blank ("Int64" with a capital I).
        "nba_id": pd.to_numeric(raw["nba_id"], errors="coerce").astype("Int64"),
        "season_end": raw["year"].astype(int),
        "team": raw["team"].astype(str).str.strip(),
        "salary_usd": pd.to_numeric(raw["salary"], errors="coerce"),
        "source": "salaries_history",
    })
    return out.dropna(subset=["salary_usd"])


def tidy_current(raw: pd.DataFrame) -> pd.DataFrame:
    """Today's contracts -> same columns as tidy_history, for the first season only.

    The file has a column per season ('2025-26', '2026-27', ...). We keep only
    the first one: later columns are promises for the future, not pay received,
    and the verdict only needs the first season after a rookie deal. These rows
    have no NBA ID, so they're matched by name.
    """
    season_cols = [c for c in raw.columns if len(c) == 7 and c[4] == "-" and c[:4].isdigit()]
    first = sorted(season_cols)[0]
    out = pd.DataFrame({
        "source_name": raw["Player"].astype(str).str.strip(),
        "nba_id": pd.array([pd.NA] * len(raw), dtype="Int64"),
        "season_end": season_end_year(first),
        "team": raw["Team"].astype(str).str.strip(),
        "salary_usd": pd.to_numeric(raw[first], errors="coerce"),
        "source": "current_contracts",
    })
    return out[out["salary_usd"] > 0]   # 0 means "no contract that season"


def tidy_cap(raw: pd.DataFrame) -> pd.DataFrame:
    """The cap file -> columns: season_end, season, salary_cap_usd."""
    out = pd.DataFrame({
        "season_end": raw["year"].astype(int),
        "salary_cap_usd": pd.to_numeric(raw["Salary Cap"], errors="coerce"),
    }).dropna()
    out["season"] = out["season_end"].map(season_label)
    out["salary_cap_usd"] = out["salary_cap_usd"].astype(int)
    return out[["season_end", "season", "salary_cap_usd"]]


def load_aliases(path: Path | None = None) -> dict[str, int]:
    """reference/name_aliases.csv: names the salary source spells differently.

    e.g. the source says 'Enes Kanter'; the NBA (and our database) now say
    'Enes Freedom'. Returns {normalized source name: our player_id}.
    """
    path = Path(path) if path else REFERENCE_DIR / "name_aliases.csv"
    if not path.exists():
        return {}
    table = pd.read_csv(path, comment="#")
    return {normalize_name(n): int(pid) for n, pid in zip(table["source_name"], table["player_id"])}


def match_to_players(rows: pd.DataFrame, picks: pd.DataFrame,
                     aliases: dict[str, int] | None = None) -> pd.DataFrame:
    """Give every salary row a player_id from our database, where we safely can.

    `rows` comes from tidy_history/tidy_current; `picks` needs player_id,
    player_name and draft_year. Returns only the rows that belong to one of
    our drafted players, with a `matched_by` column saying how:

      'nba_id'      the row carries the NBA ID itself (most rows)
      'id_by_name'  no ID on this row, but every other row with this exact
                    name has the same single ID (e.g. one season of
                    'Michael Porter' is missing its ID; the rest have it)
      'alias'       the name is listed in reference/name_aliases.csv
      'name'        no ID anywhere for this name, and it matches exactly one
                    of our drafted players

    A name is NOT matched when it could be two people (e.g. two players named
    Justin Jackson were drafted in 2017 and 2018), or when it belongs to an
    older player with the same name (rows with that name carry someone
    else's ID). Better to leave a row out than to give it to the wrong player.
    """
    aliases = aliases or {}
    rows = rows.copy()
    rows["key"] = rows["source_name"].map(normalize_name)
    rows["player_id"] = rows["nba_id"]
    rows["matched_by"] = pd.Series(["nba_id"] * len(rows), index=rows.index).where(rows["nba_id"].notna())

    # Which IDs does the source itself use for each name?
    ids_per_name = rows.dropna(subset=["nba_id"]).groupby("key")["nba_id"].agg(lambda s: set(s))

    # Our drafted players, by normalized name. Names shared by two of our
    # players are ambiguous, so they're left out of name matching.
    picks = picks.assign(key=picks["player_name"].map(normalize_name))
    name_counts = picks["key"].value_counts()
    our_by_name = picks[picks["key"].map(name_counts) == 1].set_index("key")
    draft_year = picks.set_index("player_id")["draft_year"]

    for idx in rows.index[rows["player_id"].isna()]:
        key = rows.at[idx, "key"]
        if key in aliases:
            rows.at[idx, "player_id"], rows.at[idx, "matched_by"] = aliases[key], "alias"
        elif key in ids_per_name.index:
            ids = ids_per_name[key]
            if len(ids) == 1:
                rows.at[idx, "player_id"], rows.at[idx, "matched_by"] = next(iter(ids)), "id_by_name"
            # several IDs for one name: can't tell who this is, leave it out
        elif key in our_by_name.index:
            rows.at[idx, "player_id"], rows.at[idx, "matched_by"] = our_by_name.at[key, "player_id"], "name"

    # Keep only our drafted players, and only seasons after their draft
    # (a salary "before" the draft means a name match went wrong).
    rows = rows[rows["player_id"].isin(set(picks["player_id"]))].copy()
    rows["player_id"] = rows["player_id"].astype(int)
    rows = rows[rows["season_end"] > rows["player_id"].map(draft_year)]
    return rows.drop(columns=["key"])


def load_manual_salaries(path: Path | None = None) -> pd.DataFrame:
    """reference/salary_additions.csv: salary rows added by hand.

    For filling holes in the source (most of all the missing 2024-25 season)
    from a public source you've checked yourself. Columns: player_id,
    season ('2024-25'), team, salary_usd, where_from (a note, not used).
    """
    path = Path(path) if path else REFERENCE_DIR / "salary_additions.csv"
    cols = ["player_id", "season_end", "team", "salary_usd", "source", "matched_by"]
    if not path.exists():
        return pd.DataFrame(columns=cols)
    table = pd.read_csv(path, comment="#")
    if table.empty:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame({
        "player_id": table["player_id"].astype(int),
        "season_end": table["season"].map(season_end_year),
        "team": table["team"].astype(str).str.strip(),
        "salary_usd": table["salary_usd"].astype(float),
        "source": "manual",
        "matched_by": "manual",
    })


def combine_sources(history: pd.DataFrame, current: pd.DataFrame,
                    manual: pd.DataFrame | None = None) -> pd.DataFrame:
    """Stack the history, today's contracts and hand-added rows.

    If a player-season-team appears more than once, the history row wins (it's
    what was actually paid), then today's contracts, then the manual row.
    """
    parts = [history, current] + ([manual] if manual is not None and not manual.empty else [])
    both = pd.concat(parts, ignore_index=True)
    both["_order"] = both["source"].map({"salaries_history": 0, "current_contracts": 1, "manual": 2})
    both = both.sort_values("_order").drop_duplicates(["player_id", "season_end", "team"])
    return both.drop(columns="_order").sort_values(["player_id", "season_end", "team"])


# ---------------------------------------------------------------------------
# Stages 3-4: rookie deal and verdict
# ---------------------------------------------------------------------------

def tier_for(cap_share: float) -> str:
    """0.03 -> 'minimum', 0.08 -> 'rotation', 0.20 -> 'starter', 0.27 -> 'max'."""
    for upper, label in VERDICT_CAP_SHARE_TIERS:
        if cap_share < upper:
            return label
    return VERDICT_TOP_TIER


def derive_contracts(salaries: pd.DataFrame, picks: pd.DataFrame, cap: pd.DataFrame,
                     last_season_end: int,
                     covered_seasons: set[int] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Work out the rookie deal and verdict for every pick.

    salaries: matched rows (player_id, season_end, team, salary_usd)
    picks:    player_id, draft_year
    cap:      season_end, salary_cap_usd
    last_season_end: the latest season the salary data covers (e.g. 2026 for
        2025-26). A player whose rookie deal ends after that is 'too_early'.
    covered_seasons: seasons the source has data for at all. The source has
        no 2024-25 season, so we can't say a player was out of the league
        when that's the season we'd need to look at. Defaults to every
        season that appears in `salaries`.

    Returns (rookie_contracts, second_contracts) as tables ready to save.

    The rules, in plain words:
      * The ROOKIE DEAL is a player's first 4 paid NBA seasons, counted by the
        calendar from his first paid season (so a season with no data or
        spent overseas still uses up one of the 4).
      * It ends EARLY if pay more than doubles AND reaches 5% of the cap:
        that's a new contract starting (e.g. Nikola Jokic, a 2nd-round pick,
        got a big new deal in his 4th season).
      * The VERDICT is the first paid season after the rookie deal, looking
        up to 2 seasons ahead (one season of missing data, or a year abroad,
        shouldn't make someone look out of the league). Its pay as a share
        of the cap gives the tier.
      * 'too_early' means the season after the rookie deal is beyond our
        data; 'out_of_league' means no NBA pay in the 2 seasons after it;
        'data_gap' means no pay found, but one of those 2 seasons is missing
        from the source entirely, so we can't tell.
    """
    cap_by_year = cap.set_index("season_end")["salary_cap_usd"]
    if covered_seasons is None:
        covered_seasons = set(salaries["season_end"])

    # One number per player per season: add up pay from every team that
    # season, and remember which team paid the most (his "main" team).
    per_season = (
        salaries.sort_values("salary_usd", ascending=False)
        .groupby(["player_id", "season_end"])
        .agg(salary_usd=("salary_usd", "sum"), team=("team", "first"))
        .reset_index()
    )
    per_season["cap_share"] = per_season["salary_usd"] / per_season["season_end"].map(cap_by_year)

    rookie_rows, verdict_rows = [], []
    for pick in picks.itertuples():
        seasons = per_season[per_season["player_id"] == pick.player_id].set_index("season_end")
        base = {"player_id": pick.player_id}

        if seasons.empty:
            verdict_rows.append({**base, "verdict": "never_paid"})
            continue

        first = int(seasons.index.min())
        last_rookie = first + ROOKIE_DEAL_SEASONS - 1
        prev_pay = None
        for year in range(first, first + ROOKIE_DEAL_SEASONS):
            if year not in seasons.index:
                continue
            pay, share = seasons.at[year, "salary_usd"], seasons.at[year, "cap_share"]
            if (prev_pay is not None and year > first and pay > NEW_DEAL_JUMP_FACTOR * prev_pay
                    and share >= NEW_DEAL_MIN_CAP_SHARE):
                last_rookie = year - 1   # a new contract starts this season
                break
            prev_pay = pay

        rookie = seasons.loc[(seasons.index >= first) & (seasons.index <= last_rookie)]
        for year, r in rookie.iterrows():
            rookie_rows.append({
                "player_id": pick.player_id, "season": season_label(year),
                "season_number": year - first + 1, "salary_usd": int(r.salary_usd),
                "cap_share": round(float(r.cap_share), 4) if pd.notna(r.cap_share) else None,
            })

        row = {
            **base,
            "rookie_first_season": season_label(first),
            "rookie_last_season": season_label(last_rookie),
            "rookie_seasons_found": len(rookie),
            "rookie_total_usd": int(rookie["salary_usd"].sum()),
        }
        later = [y for y in (last_rookie + 1, last_rookie + 2) if y in seasons.index]
        if later:
            y = later[0]
            nxt = seasons.loc[y]
            last_team = rookie["team"].iloc[-1] if not rookie.empty else None
            row.update({
                "verdict": tier_for(float(nxt.cap_share)),
                "next_season": season_label(y),
                "next_team": nxt.team,
                "next_salary_usd": int(nxt.salary_usd),
                "next_cap_share": round(float(nxt.cap_share), 4),
                "stayed_with_team": int(nxt.team == last_team) if last_team else None,
            })
        elif last_rookie + 1 > last_season_end:
            # The season after his rookie deal hasn't happened yet (in our data).
            row["verdict"] = "too_early"
        elif any(y not in covered_seasons for y in (last_rookie + 1, last_rookie + 2)
                 if y <= last_season_end):
            row["verdict"] = "data_gap"
        else:
            row["verdict"] = "out_of_league"
        verdict_rows.append(row)

    rookie_cols = ["player_id", "season", "season_number", "salary_usd", "cap_share"]
    verdict_cols = ["player_id", "verdict", "rookie_first_season", "rookie_last_season",
                    "rookie_seasons_found", "rookie_total_usd", "next_season", "next_team",
                    "next_salary_usd", "next_cap_share", "stayed_with_team"]
    return (pd.DataFrame(rookie_rows, columns=rookie_cols),
            pd.DataFrame(verdict_rows, columns=verdict_cols).reindex(columns=verdict_cols))


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------

def save_salary_tables(conn: sqlite3.Connection, salaries: pd.DataFrame, cap: pd.DataFrame,
                       rookie: pd.DataFrame, verdicts: pd.DataFrame) -> None:
    """Replace the four step-3 tables with freshly built ones.

    These tables are rebuilt from the raw files every run, so we empty them
    first ("DELETE FROM") and insert everything again. That way a fix to the
    matching rules always shows up, with no stale rows left behind.
    """
    sal = salaries.assign(season=salaries["season_end"].map(season_label))
    # Rows for one player, season and team can appear twice in the source
    # (e.g. a player waived and re-signed by the same team): add them up.
    sal = (sal.groupby(["player_id", "season", "team"], as_index=False)
              .agg(salary_usd=("salary_usd", "sum"), source=("source", "first"),
                   matched_by=("matched_by", "first")))

    def as_rows(df: pd.DataFrame) -> list[tuple]:
        # SQLite wants plain Python values: None for blanks (not pandas' NaN),
        # and int/float rather than numpy's number types.
        return [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in row)
                for row in df.itertuples(index=False)]

    with conn:  # one transaction: either everything is saved or nothing is
        for table in ["second_contracts", "rookie_contracts", "player_salaries", "salary_cap"]:
            conn.execute(f"DELETE FROM {table}")
        conn.executemany("INSERT INTO salary_cap VALUES (?, ?)",
                         [(s, int(c)) for s, c in zip(cap["season"], cap["salary_cap_usd"])])
        conn.executemany(
            "INSERT INTO player_salaries VALUES (?, ?, ?, ?, ?, ?)",
            [(int(r.player_id), r.season, r.team, int(round(r.salary_usd)), r.source, r.matched_by)
             for r in sal.itertuples()])
        conn.executemany("INSERT INTO rookie_contracts VALUES (?, ?, ?, ?, ?)", as_rows(rookie))
        conn.executemany("INSERT INTO second_contracts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                         as_rows(verdicts))


def build_salary_tables(conn: sqlite3.Connection, frames: dict[str, pd.DataFrame],
                        aliases: dict[str, int] | None = None) -> dict[str, pd.DataFrame]:
    """Stages 2-4 plus saving, from the three raw tables. Returns what was built."""
    picks = pd.read_sql_query(
        "SELECT d.player_id, d.draft_year, d.round_number, d.overall_pick, p.player_name "
        "FROM draft_picks d JOIN players p USING (player_id)", conn)
    if picks.empty:
        raise RuntimeError("No draft picks in the database. Run scripts/load_draft_classes.py first.")
    if aliases is None:
        aliases = load_aliases()

    history_all = tidy_history(frames["salaries_history"])
    current_all = tidy_current(frames["current_contracts"])
    # Seasons the downloaded files cover, for ALL players, before we keep
    # only ours. Hand-added rows don't count: they fill in a few players,
    # so they can't tell us who was NOT paid.
    covered = set(history_all["season_end"]) | set(current_all["season_end"])
    last_season_end = int(max(covered))

    history = match_to_players(history_all, picks, aliases)
    current = match_to_players(current_all, picks, aliases)
    salaries = combine_sources(history, current, load_manual_salaries())
    cap = tidy_cap(frames["salary_cap"])
    rookie, verdicts = derive_contracts(salaries, picks, cap, last_season_end, covered)
    save_salary_tables(conn, salaries, cap, rookie, verdicts)
    # Step 4 settles some 'data_gap' verdicts using games played. We just
    # rebuilt second_contracts from scratch, so apply those fixes again
    # (does nothing if step 4 hasn't been run yet).
    from nba_draft.stats import apply_verdict_fixes
    apply_verdict_fixes(conn, undo_previous=False)
    return {"salaries": salaries, "cap": cap, "rookie": rookie, "verdicts": verdicts}
