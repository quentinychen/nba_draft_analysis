"""Download draft picks from stats.nba.com and save them to SQLite.

nba_api is a free Python library that calls the same (unofficial) web
endpoints the NBA's stats website uses. The `DraftHistory` endpoint returns
every pick of a draft: who, which pick, which team, which college.
"""

import sqlite3
import time
from pathlib import Path

import pandas as pd

from nba_draft.config import MAX_ATTEMPTS, PAUSE_SECONDS, RAW_DIR

# The columns nba_api gives back, renamed to the snake_case names in our schema.
COLUMN_MAP = {
    "PERSON_ID": "player_id",
    "PLAYER_NAME": "player_name",
    "SEASON": "draft_year",
    "ROUND_NUMBER": "round_number",
    "ROUND_PICK": "round_pick",
    "OVERALL_PICK": "overall_pick",
    "TEAM_ID": "team_id",
    "TEAM_ABBREVIATION": "team_abbreviation",
    "ORGANIZATION": "organization",
    "ORGANIZATION_TYPE": "organization_type",
}


def fetch_draft_class(year: int) -> pd.DataFrame:
    """Return one draft class (e.g. 2015) as a pandas DataFrame.

    The import is inside the function so the rest of this module (and the
    offline tests) work even on a machine that can't reach the NBA site.
    """
    from nba_api.stats.endpoints import drafthistory

    # season_year_nullable is nba_api's name for "which draft year".
    # timeout: stats.nba.com is sometimes slow, so give it 60 seconds.
    response = drafthistory.DraftHistory(season_year_nullable=str(year), timeout=60)
    raw = response.get_data_frames()[0]  # the endpoint returns one table
    return clean_draft_frame(raw)


def clean_draft_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep the columns we use, rename them and fix their types.

    Split out from fetch_draft_class so tests can feed it fake data.
    """
    df = raw[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
    int_cols = ["player_id", "draft_year", "round_number", "round_pick", "overall_pick"]
    df[int_cols] = df[int_cols].astype(int)
    return df.sort_values("overall_pick").reset_index(drop=True)


def save_draft_class(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    """Write a cleaned draft class into the players and draft_picks tables.

    Uses INSERT OR REPLACE ("upsert"): if a row with the same key is already
    there, it's overwritten. So downloading 2015 twice doesn't create duplicates.
    Returns the number of picks saved.
    """
    # 1) players table: just id + name
    players = df[["player_id", "player_name"]].drop_duplicates()
    conn.executemany(
        "INSERT OR REPLACE INTO players (player_id, player_name) VALUES (?, ?)",
        players.itertuples(index=False, name=None),
    )

    # 2) draft_picks table: everything except the name (it lives in players)
    pick_cols = [c for c in COLUMN_MAP.values() if c != "player_name"]
    placeholders = ", ".join("?" for _ in pick_cols)
    conn.executemany(
        f"INSERT OR REPLACE INTO draft_picks ({', '.join(pick_cols)}) VALUES ({placeholders})",
        df[pick_cols].itertuples(index=False, name=None),
    )
    conn.commit()
    return len(df)


def fetch_with_retries(
    year: int,
    fetch=fetch_draft_class,
    max_attempts: int = MAX_ATTEMPTS,
    first_wait: float = 5.0,
    sleep=time.sleep,
) -> pd.DataFrame:
    """Download one draft class, retrying if the NBA site hiccups.

    stats.nba.com sometimes times out or refuses a request, especially if it
    thinks we're going too fast. Instead of crashing, we wait and try again,
    doubling the wait each time ("exponential backoff"): 5s, 10s, 20s ...
    That gives the site more breathing room the more it struggles.

    `fetch` and `sleep` are parameters so the offline tests can pass in a
    fake downloader and a fake clock, and run instantly without the internet.
    """
    wait = first_wait
    for attempt in range(1, max_attempts + 1):
        try:
            return fetch(year)
        except Exception as err:  # timeouts, connection resets, bad JSON...
            if attempt == max_attempts:
                raise  # out of tries: let the caller decide what to do
            print(f"  {year}: attempt {attempt} failed ({type(err).__name__}: {err}). "
                  f"Waiting {wait:.0f}s and retrying...")
            sleep(wait)
            wait *= 2


def years_already_loaded(conn: sqlite3.Connection) -> set[int]:
    """Draft years that already have picks in the database."""
    return {row[0] for row in conn.execute("SELECT DISTINCT draft_year FROM draft_picks")}


def save_raw_csv(df: pd.DataFrame, year: int, raw_dir: Path = RAW_DIR) -> Path:
    """Keep a CSV copy of a downloaded draft class in data/raw/."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"draft_{year}.csv"
    # utf-8-sig so Excel shows accented names (e.g. Porziņģis) correctly.
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def fetch_and_save_years(
    conn: sqlite3.Connection,
    years,
    pause_seconds: float = PAUSE_SECONDS,
    skip_loaded: bool = True,
    fetch=fetch_draft_class,
    sleep=time.sleep,
    raw_dir: Path | None = RAW_DIR,
) -> dict[int, str]:
    """Download several draft classes and save each one to the database.

    Polite and restartable:
      - waits `pause_seconds` between downloads so we don't hammer the site,
      - retries a failed download (see fetch_with_retries),
      - skips years already in the database (skip_loaded=True), so if the run
        stops halfway you can just run it again and it carries on,
      - one bad year doesn't stop the others; it's reported at the end.

    Returns {year: outcome} where outcome is "saved N", "skipped" or "FAILED: ...".
    """
    done = years_already_loaded(conn) if skip_loaded else set()
    results: dict[int, str] = {}
    need_pause = False  # no need to wait before the very first download

    for year in years:
        if year in done:
            results[year] = "skipped (already loaded)"
            print(f"{year}: already in the database, skipping")
            continue

        if need_pause:
            sleep(pause_seconds)
        need_pause = True

        try:
            df = fetch_with_retries(year, fetch=fetch, sleep=sleep)
        except Exception as err:
            results[year] = f"FAILED: {type(err).__name__}: {err}"
            print(f"{year}: FAILED after retries ({err})")
            continue

        if raw_dir is not None:
            save_raw_csv(df, year, raw_dir)
        n = save_draft_class(conn, df)
        results[year] = f"saved {n} picks"
        print(f"{year}: saved {n} picks")

    return results
