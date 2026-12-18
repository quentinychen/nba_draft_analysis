"""Smoke test: can we pull real draft data from the NBA and store it?

A "smoke test" is a quick end-to-end check that the basic plumbing works
(internet -> nba_api -> pandas -> SQLite) before we build anything bigger.

Run from the repo root:
    python scripts/smoke_test_draft.py            # 2015 draft
    python scripts/smoke_test_draft.py 2018       # any other year
"""

import sys
from pathlib import Path

# Let Python find our package in src/ without installing it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.db import connect, init_db  # noqa: E402
from nba_draft.fetch_draft import fetch_draft_class, save_draft_class  # noqa: E402


def main() -> None:
    year = int(sys.argv[1]) if len(sys.argv) > 1 else 2015

    print(f"Downloading the {year} draft from stats.nba.com ...")
    df = fetch_draft_class(year)
    print(f"Got {len(df)} picks.\n")

    conn = connect()
    init_db(conn)  # creates tables if this is the first run
    save_draft_class(conn, df)

    # Read it back out of SQLite with a JOIN, to prove the data really landed.
    rows = conn.execute(
        """
        SELECT d.overall_pick, p.player_name, d.team_abbreviation, d.organization
        FROM draft_picks AS d
        JOIN players AS p ON p.player_id = d.player_id
        WHERE d.draft_year = ?
        ORDER BY d.overall_pick
        LIMIT 10
        """,
        (year,),
    ).fetchall()

    print(f"Top 10 picks of {year}, read back from the database:")
    for pick, name, team, org in rows:
        print(f"  #{pick:>2}  {name:<25} {team:<4} {org}")
    conn.close()


if __name__ == "__main__":
    main()
