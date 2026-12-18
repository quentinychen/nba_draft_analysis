"""Download draft picks from stats.nba.com and save them to SQLite.

nba_api is a free Python library that calls the same (unofficial) web
endpoints the NBA's stats website uses. The `DraftHistory` endpoint returns
every pick of a draft: who, which pick, which team, which college.
"""

import sqlite3
import time

import pandas as pd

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


def fetch_and_save_years(conn: sqlite3.Connection, years, pause_seconds: float = 1.0) -> None:
    """Download several draft classes, pausing between calls.

    stats.nba.com blocks clients that send requests too quickly, so we
    wait `pause_seconds` between years to be polite.
    """
    for year in years:
        n = save_draft_class(conn, fetch_draft_class(year))
        print(f"{year}: saved {n} picks")
        time.sleep(pause_seconds)
