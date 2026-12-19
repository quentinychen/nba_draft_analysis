# Step 4: Production stats

**Goal:** for every pick from 2010 to 2020, record what he actually did on
the court, season by season, and sum it up over his rookie deal: box score,
then true shooting %, then advanced metrics. Also use games played to
settle the 55 step 3 verdicts marked `data_gap`.

## Where the stats come from (D26, D27, D30)
stats.nba.com, through nba_api's `LeagueDashPlayerStats` endpoint: the same
table as the "Players > Traditional / Advanced" pages on NBA.com. One
download gives **every player's line for a whole season**, so the whole
job is 32 downloads:

| table | what's in it | settings |
|---|---|---|
| `base` | box-score totals: games, minutes, points, rebounds, assists, shots ... | `Totals` |
| `advanced` | the NBA's rates: usage %, assist %, rebound %, off/def/net rating, pace, **PIE**, TS% | `PerGame` (rates don't change) |

x 16 regular seasons, **2010-11 to 2025-26**. That covers every rookie deal
(the 2020 class's ends in 2023-24) and the 2 seasons after it that the
verdict looks at. Playoffs are left out (D27).

## What was built, in order

1. **Three new tables in `sql/schema.sql`** (details in [schema.md](../schema.md)):
   `player_seasons`, `rookie_production`, `verdict_fixes`.
2. **Settings in `config.py`**: which seasons, and the two download types.
3. **`src/nba_draft/stats.py`**, in four stages:
   1. *Download* each season's two tables into `data/raw/stats/`
      (e.g. `2015-16_base.csv`). Same manners as step 2: 3 seconds between
      downloads, up to 4 tries with a doubling wait. A file already saved is
      never downloaded again, so a run that stops halfway just carries on.
      Files are written under a temporary name and renamed when complete,
      so a half-written file can't be mistaken for a finished one.
   2. *player_seasons*: join base + advanced by player ID, keep our 660
      picks, and work out TS% and eFG% from the totals.
   3. *rookie_production*: add up each pick's seasons inside his rookie deal.
   4. *Settle data gaps* (below).
4. **`src/nba_draft/stats_checks.py`**: six checks and a first-look summary.
5. **`scripts/load_stats.py`**: the one command you run.
6. **`tests/test_stats.py`**: 9 offline tests with fake NBA tables.
7. Step 3's `build_salary_tables` now re-applies the data-gap fixes after it
   rebuilds `second_contracts`, so re-running step 3 doesn't undo step 4.

## Key numbers, explained

- **TS% (true shooting)** = PTS / (2 x (FGA + 0.44 x FTA)). Points per
  shooting attempt, scaled to read like a FG%. Counts 3-pointers and free
  throws, which plain FG% ignores. League average is about .560-.580 lately.
- **eFG% (effective FG%)** = (FGM + 0.5 x 3PM) / FGA. Like FG% but a made 3
  counts 1.5 times.
- **Per 36** = a stat scaled to 36 minutes. Lets a bench player and a
  starter be compared on rate, not just volume.
- **Usage %**: share of his team's plays he finished (shot, free throws or
  turnover) while on the floor. ~20% is average; stars are 28-35%.
- **Net rating**: team points scored minus allowed per 100 possessions with
  him on the floor. Depends a lot on teammates, so treat it as context.
- **PIE (Player Impact Estimate)**: the NBA's all-in-one number, his share
  of everything good and bad (points, rebounds, assists, misses, turnovers
  ...) that happened in his games. 10% is about average; MVP seasons reach
  18-20%.

## How the rookie deal is summed up (D28, D31)
- **Seasons counted:** the same ones as his rookie salary from step 3, so
  production and pay line up. No NBA salary at all → the 4 seasons after
  his draft.
- **Every pick gets a row**, zeros included. A pick who never played is part
  of what that pick slot usually produces.
- **Totals** are added up; **TS%** is worked out from the added-up points
  and shots; **per-36** from added-up minutes; **usage, PIE and net rating**
  are averaged, weighting each season by its minutes.

## Settling the data gaps (D29)
Step 3 marked 55 players (mostly 2019 and 2020 picks) `data_gap`: no pay
found after the rookie deal, but the salary source is missing 2024-25, so
it couldn't tell "out of the league" from "missing data". Games played
can, for the 2 seasons after the rookie deal:

| games found | new verdict |
|---|---|
| played in either season | `played_pay_unknown`: he was in the league (so paid), amount unknown |
| no games in both, and we have stats for both | `out_of_league` |
| otherwise | stays `data_gap` |

Each change is listed in the `verdict_fixes` table with its evidence (e.g.
"0 games in 2024-25 and 2025-26"). For a `played_pay_unknown` player,
adding his real pay to `reference/salary_additions.csv` and re-running step
3 gives him a proper tier, and the fix steps aside.

## The data checks

| check | what a LOOK would mean |
|---|---|
| Every season 2010-11 to 2025-26 has stats | a download failed: run again |
| Every player-season has advanced stats | the two tables didn't line up |
| Our TS% matches the NBA's (50+ shots) | a column got mixed up |
| No stats from before a player's draft | a player ID mix-up |
| Games 1-86, minutes ≥ 0, makes ≤ attempts | bad data |
| Every first-round pick played on his rookie deal | usually a "draft and stash" player who stayed in Europe (a real answer) |

## How to run it (Windows, PowerShell or the VS Code terminal)
This one talks to stats.nba.com, so it has to run on your laptop. From the
repo folder, after steps 2 and 3:
```powershell
git checkout main
git pull                                   # get the step 4 code
.\.venv\Scripts\Activate.ps1               # prompt starts with (.venv)
pytest                                     # 40 tests should pass
python scripts\load_salaries.py            # once, so step 3's tables are current
python scripts\load_stats.py               # 32 downloads, 2-4 minutes
```
If some downloads fail, run `python scripts\load_stats.py` again: saved
files are skipped. `--offline` rebuilds the tables from the saved files
without downloading; `--refresh` downloads everything again.

## Results
*To be filled in after the first real run on Quentin's laptop.*

## Known limits
- **Traded players** have one combined line per season; the team shown is
  the last one he played for.
- **No BPM or Win Shares** (D30). PIE stands in as the all-in-one number.
- **Net rating and plus/minus depend on teammates.** A good player on a
  bad team looks worse than he is; use them as context, not as a grade.
- **`played_pay_unknown`** players have no pay tier yet; step 5 has to
  decide how to treat them (or we add their pay by hand).
