# Database schema

The database is one SQLite file, `data/nba_draft.db`. Tables are defined in
[`sql/schema.sql`](../sql/schema.sql).

## How the tables connect

```
players (player_id) ──┬── draft_picks        one row per pick           [step 1, live]
                      ├── player_salaries    pay per season and team    [step 3, live]
                      ├── rookie_contracts   pay per rookie season      [step 3, live]
                      ├── second_contracts   the "market verdict"       [step 3, live]
                      ├── player_seasons     stats per season           [step 4, live]
                      ├── rookie_production  stats over the rookie deal [step 4, live]
                      └── verdict_fixes      data_gap verdicts settled  [step 4, live]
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
| verdict | `max`, `starter`, `rotation`, `minimum`, `out_of_league`, `never_paid`, `data_gap`, `too_early` (see [step 3](steps/03-salaries.md)), or `played_pay_unknown` (set by step 4, see `verdict_fixes`) |
| rookie_first_season, rookie_last_season | The seasons counted as the rookie deal |
| rookie_seasons_found, rookie_total_usd | Seasons with pay found (0-4) and total rookie pay |
| next_season, next_team, next_salary_usd, next_cap_share | The first paid season after the rookie deal |
| stayed_with_team | 1 = same team as his last rookie season, 0 = moved |

### player_seasons (step 4)
Facts from stats.nba.com, regular season, our drafted players only. One row
per player per season he played; a traded player's teams are combined.
| column | meaning |
|---|---|
| player_id, season | Primary key ('2015-16') |
| team_id, team_abbreviation | Last team he played for that season |
| age | Age during the season |
| gp, min | Games and minutes |
| fgm, fga, fg3m, fg3a, ftm, fta | Shots made and attempted: all, 3-pointers, free throws |
| oreb, dreb, reb, ast, stl, blk, tov, pf, pts | Box score totals |
| plus_minus | Team's points margin while he was on the floor |
| ts_pct, efg_pct | True shooting % and effective FG%, worked out by us from the totals |
| usg_pct, ast_pct, reb_pct, oreb_pct, dreb_pct, tov_pct | The NBA's rate stats (0.20 = 20%) |
| off_rating, def_rating, net_rating, pace, poss | Team points per 100 possessions with him on, and possessions |
| pie | Player Impact Estimate, the NBA's all-in-one number (0.10 = average) |
| nba_ts_pct | The NBA's own TS%, kept to check ours |

### rookie_production (step 4, worked out)
One row per draft pick, every pick included.
| column | meaning |
|---|---|
| player_id | Primary key |
| window_first, window_last | The seasons counted |
| window_source | `salary` (step 3's rookie deal) or `draft` (4 seasons after the draft) |
| seasons_played | Seasons in the window with a game |
| gp, min, pts, reb, ast, stl, blk, tov, fga, fta, fg3m, plus_minus | Totals over the window (0 if he never played) |
| mpg, pts_per36, reb_per36, ast_per36 | Per game / per 36 minutes |
| ts_pct | True shooting % over the whole window |
| usg_pct, pie, net_rating | Averages weighted by minutes |

### verdict_fixes (step 4, worked out)
| column | meaning |
|---|---|
| player_id | Primary key |
| verdict_before | `data_gap` |
| verdict_after | `out_of_league` or `played_pay_unknown` |
| evidence | e.g. "0 games in 2024-25 and 2025-26" |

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

Each 2015 first-rounder's rookie-deal production next to his verdict:
```sql
SELECT d.overall_pick, p.player_name, r.gp, r.pts_per36, r.ts_pct, r.pie, s.verdict
FROM draft_picks d
JOIN players p USING (player_id)
JOIN rookie_production r USING (player_id)
JOIN second_contracts s USING (player_id)
WHERE d.draft_year = 2015 AND d.round_number = 1
ORDER BY d.overall_pick;
```

## Glossary
- **Primary key:** the column(s) that uniquely identify a row. No two rows can share it.
- **Foreign key / REFERENCES:** a column that must match a row in another table.
- **JOIN:** combining rows from two tables where a shared column matches.
