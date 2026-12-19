# Database schema

The database is one SQLite file, `data/nba_draft.db`. Tables are defined in
[`sql/schema.sql`](../sql/schema.sql).

## How the tables connect

```
players (player_id) ──┬── draft_picks        one row per pick           [step 1, live]
                      ├── player_salaries    pay per season and team    [step 3, live]
                      ├── rookie_contracts   pay per rookie season      [step 3, live]
                      ├── second_contracts   the "market verdict"       [step 3, live]
                      └── player_seasons     stats per season           [step 4, planned]
```

salary_cap (season)                                            [step 3, live]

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

### player_salaries (step 3)
Facts from the salary source, for our drafted players only.
| column | meaning |
|---|---|
| player_id, season, team_abbreviation | Who, which season ('2015-16'), which team paid (primary key) |
| salary_usd | Pay from that team that season |
| source | `salaries_history`, `current_contracts` or `manual` |
| matched_by | How the row was linked to the player: `nba_id`, `id_by_name`, `alias`, `name` or `manual` |

### salary_cap (step 3)
| column | meaning |
|---|---|
| season | e.g. '2015-16' (primary key) |
| salary_cap_usd | The league salary cap that season |

### rookie_contracts (step 3, worked out)
| column | meaning |
|---|---|
| player_id, season | Primary key |
| season_number | 1 to 4: which season of the rookie deal |
| salary_usd | Pay that season, added up across teams |
| cap_share | salary_usd / that season's cap (0.08 = 8%) |

### second_contracts (step 3, worked out) — the market verdict
One row per draft pick.
| column | meaning |
|---|---|
| player_id | Primary key |
| verdict | `max`, `starter`, `rotation`, `minimum`, `out_of_league`, `never_paid`, `data_gap`, `too_early` (see [step 3](steps/03-salaries.md)) |
| rookie_first_season, rookie_last_season | The seasons counted as the rookie deal |
| rookie_seasons_found, rookie_total_usd | Seasons with pay found (0-4) and total rookie pay |
| next_season, next_team, next_salary_usd, next_cap_share | The first paid season after the rookie deal |
| stayed_with_team | 1 = same team as his last rookie season, 0 = moved |

## Planned tables
`player_seasons` (step 4) is still commented out at the bottom of
`schema.sql`. Its exact columns will be finalised once we see the real stats data.

## Example query
Every 2015 first-rounder with his verdict:
```sql
SELECT d.overall_pick, p.player_name, s.verdict, s.next_season, s.next_salary_usd
FROM draft_picks d
JOIN players p USING (player_id)
JOIN second_contracts s USING (player_id)
WHERE d.draft_year = 2015 AND d.round_number = 1
ORDER BY d.overall_pick;
```

## Glossary
- **Primary key:** the column(s) that uniquely identify a row. No two rows can share it.
- **Foreign key / REFERENCES:** a column that must match a row in another table.
- **JOIN:** combining rows from two tables where a shared column matches.
