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
                      ├── verdict_fixes      data_gap verdicts settled  [step 4, live]
                      └── rookie_grades      every pick graded          [step 5, live]
```

salary_cap (season)                                            [step 3, live]
pick_baselines (overall_pick)  what each pick slot usually gives [step 5, live]
combine_measurements (player_id, combine_year)  every combine attendee, drafted by us or not [step 7]
college_player_seasons (torvik_id, season)  every D-I player-season 2008-2027 [steps 8, 10]
college_matches (player_id -> torvik_id)  which Torvik player each college pick is [step 8]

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

### pick_baselines (step 5, worked out)
One row per pick number, 1-60. Medians are over every player in the band
(e.g. #12 → picks 10-14, all drafts). See [step 5](steps/05-grades.md).
| column | meaning |
|---|---|
| overall_pick | Primary key |
| band_first, band_last | The pick slots in the band |
| players | Players in the band (about 55) |
| pct_qualified | % with 500+ rookie-deal minutes |
| median_min_per_season, median_pie, median_ts_pct | Typical production (PIE and TS% among 500+ minute players) |
| median_production | Typical production score, 0-100 |
| pct_second_deal | % whose next deal was rotation, starter or max |
| pct_out | % out of the league or never paid |
| median_rookie_cap_pct | Typical rookie-deal cost, % of cap added up over the seasons |
| median_value_per_cap | Typical impact minutes per 1% of cap |

### rookie_grades (step 5, worked out)
One row per draft pick. `*_pct` = % of his band he did better than (ties
count half); `*_grade` = A (80+), B (60+), C (40+), D (20+), F.
| column | meaning |
|---|---|
| player_id | Primary key |
| draft_year, overall_pick, band_first, band_last | The pick and who he's compared with |
| seasons_in_deal, min_per_season | Rookie-deal seasons and minutes per season |
| pie_used, ts_used | PIE and TS% if 500+ minutes, else blank |
| production_score | 0-100, same scale for every pick |
| production_pct, production_grade | Production vs his band |
| market_verdict, market_rung | Step 3's verdict and its ladder rung (0 out ... 4 max) |
| market_pct, market_grade | Market vs his band (blank if pay unknown) |
| impact_minutes | Minutes x PIE / 0.10 |
| rookie_cap_pct, cost_cap_pct | Rookie pay as % of cap (added up); the same with a 1%-a-season floor |
| value_per_cap, value_pct, value_grade | Impact minutes per 1% of cap, and vs his band |
| market_vs_production | `agrees`, `paid_less_than_produced`, `paid_more_than_produced`, or blank |

### combine_measurements (step 7, facts from stats.nba.com)
One row per player per combine he attended, **every attendee** (not only
our picks), so it has no foreign key to `players`. Joins to our tables on
`player_id`. Blank = didn't attend that part (many top picks skip drills).
| column | meaning |
|---|---|
| player_id, combine_year | Primary key: NBA player ID and the year the combine was held |
| player_name, position | As listed at the combine |
| height_wo_shoes, height_w_shoes | Inches |
| weight, body_fat_pct | Pounds, % |
| wingspan, standing_reach | Inches |
| hand_length, hand_width | Inches |
| standing_vertical, max_vertical | Inches, no step / running start |
| lane_agility_time, three_quarter_sprint | Seconds, lower is better |
| bench_press | Reps of 185 lb |

### college_player_seasons, college_matches (step 8, from BartTorvik)
`college_player_seasons` is every Division I player-season Torvik has,
2008-2023 (step 8) plus 2024 onward from barttorvik.com (step 10), keyed by Torvik's own player ID and the year the season ended
(2015 = 2014-15). Rates are Torvik's: per 100 possessions or percentages.
Column meanings are commented in `sql/schema.sql`. `college_matches` links
our college picks (`player_id`) to `torvik_id`, with his last college
season and whether the match was by name or by a hand alias.

Every pick's final college season:
```sql
SELECT p.player_name, d.overall_pick, c.team, c.bpm, c.dbpm, c.ast, c.tov
FROM college_matches m
JOIN college_player_seasons c ON c.torvik_id = m.torvik_id AND c.season = m.final_season
JOIN draft_picks d USING (player_id) JOIN players p USING (player_id);
```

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

Best production per dollar among 2018 picks, with grades:
```sql
SELECT g.overall_pick, p.player_name, g.production_grade, g.market_grade,
       g.value_per_cap, g.value_grade
FROM rookie_grades g
JOIN players p USING (player_id)
WHERE g.draft_year = 2018
ORDER BY g.value_per_cap DESC
LIMIT 10;
```

## Glossary
- **Percentile:** "better than X% of the group". 80 = better than 80%.
- **Primary key:** the column(s) that uniquely identify a row. No two rows can share it.
- **Foreign key / REFERENCES:** a column that must match a row in another table.
- **JOIN:** combining rows from two tables where a shared column matches.
