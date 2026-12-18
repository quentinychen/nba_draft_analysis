# Database schema

The database is one SQLite file, `data/nba_draft.db`. Tables are defined in
[`sql/schema.sql`](../sql/schema.sql).

## How the tables connect

```
players (player_id) ──┬── draft_picks        one row per pick           [step 1, live]
                      ├── rookie_contracts   salary per rookie season   [step 3, planned]
                      ├── second_contracts   the "market verdict"       [step 3, planned]
                      └── player_seasons     stats per season           [step 4, planned]
```

Every table links back to `players` through `player_id` (the NBA's own ID).
That shared column is what lets us JOIN a pick to its salary and its stats.

## Live tables

### players
| column | meaning |
|---|---|
| player_id | NBA PERSON_ID (primary key) |
| player_name | Name as the NBA spells it |

### draft_picks
| column | meaning |
|---|---|
| draft_year, overall_pick | Together they identify a pick (primary key) |
| round_number, round_pick | Round 1 or 2, and pick within the round |
| player_id | Who was picked (links to players) |
| team_id, team_abbreviation | Team that made the pick |
| organization, organization_type | College or club they came from |

## Planned tables
See the commented-out SQL at the bottom of `schema.sql`. Their exact columns
will be finalised once we see the real salary and stats data.

## Glossary
- **Primary key:** the column(s) that uniquely identify a row. No two rows can share it.
- **Foreign key / REFERENCES:** a column that must match a row in another table.
- **JOIN:** combining rows from two tables where a shared column matches.
