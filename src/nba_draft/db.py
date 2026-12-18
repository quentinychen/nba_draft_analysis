"""Opening the SQLite database and creating its tables.

SQLite is a database that lives in a single file (data/nba_draft.db).
There's no server to install: Python ships with the `sqlite3` module.
"""

import sqlite3
from pathlib import Path

from nba_draft.config import DB_PATH, SCHEMA_PATH


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Open (or create) the database file and return a connection.

    A "connection" is the handle we send SQL through. If the file doesn't
    exist yet, SQLite creates an empty one.
    """
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)  # make data/ if missing
    conn = sqlite3.connect(db_path)
    # SQLite doesn't enforce foreign keys unless we ask it to.
    # Turning this on means a draft pick can't point to a player who doesn't exist.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection, schema_path: Path = SCHEMA_PATH) -> None:
    """Create every table in sql/schema.sql.

    The schema uses CREATE TABLE IF NOT EXISTS, so running this twice is safe:
    existing tables (and their data) are left alone.
    """
    sql = Path(schema_path).read_text()
    conn.executescript(sql)  # runs every statement in the file
    conn.commit()
