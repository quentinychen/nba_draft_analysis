# Step 3: Rookie salaries and the market verdict

**Goal:** for every pick from 2010 to 2020, record what he was paid on his
rookie deal, and the "market verdict": did the league pay him afterwards,
and how much?

## Why this needs a second data source
nba_api has no salary data. After comparing Basketball-Reference, Spotrac,
HoopsHype/ESPN and a published dataset (full comparison in decision
**D18**), we use a dataset someone has already collected and published on
GitHub. We download three CSV files once and scrape nothing. The key
reason: most rows carry the **NBA's own player ID**, the same ID our
database uses, so salaries join onto picks reliably.

| File | What's in it |
|---|---|
| `nba_salaries_master.csv` | Salary history: one row per player, season and team, 1990-91 to 2023-24 |
| `salary.csv` | Contracts on the books now; we use only its first season, 2025-26 |
| `cap.csv` | The salary cap every season |

## What was built, in order

1. **New tables in `sql/schema.sql`** (details in [schema.md](../schema.md)):
   `player_salaries`, `salary_cap`, `rookie_contracts`, `second_contracts`.
2. **Settings in `config.py`**: where the files come from, the 4-season
   rookie deal, and the verdict tiers.
3. **`src/nba_draft/salaries.py`**, in four stages:
   1. *Download* the 3 files to `data/raw/salaries/` (reused on later runs).
   2. *Match* each salary row to one of our players (rules below).
   3. *Rookie deal*: each player's first 4 paid seasons.
   4. *Verdict*: his pay in the season after, as a share of the cap.
4. **`src/nba_draft/salary_checks.py`**: four checks and a first-look summary.
5. **`scripts/load_salaries.py`**: the one command you run.
6. **`reference/name_aliases.csv`**: 6 players the source spells differently
   (Enes Kanter → Enes Freedom, Dennis Schroeder → Schröder, ...).
7. **`tests/test_salaries.py`**: 19 offline tests with made-up players, one
   per rule.

## How salary rows are matched to our players (D20)
In order, stopping at the first that works:

1. **The row has an NBA ID** → use it. (3,144 rows)
2. **No ID on this row, but every other row with this name has the same
   single ID** → use that ID. (332 rows; e.g. one season of "Michael
   Porter" is missing its ID.)
3. **The name is in `reference/name_aliases.csv`** → use the ID listed. (46 rows)
4. **No ID anywhere for this name, and exactly one of our picks has it** →
   that player. (10 history rows, and the 146 rows from today's contracts,
   which have no IDs at all)

Names are compared after removing accents, dots, apostrophes and "Jr./II".
If a name could be two people, the row is skipped rather than guessed.

## How the rookie deal and verdict are worked out (D21, D22, D23)

- **Rookie deal** = the first 4 seasons, counting from his first paid
  season. It ends early if pay more than doubles and reaches 5% of the cap
  (a new contract started early, e.g. Jokić).
- **Next season** = the first paid season after that, looking up to 2
  seasons ahead (so one missing season doesn't make someone look gone).
- **Verdict**, from next-season pay as a share of the salary cap:

| verdict | meaning |
|---|---|
| `max` | 20% of the cap or more: a max or near-max deal |
| `starter` | 12-20% |
| `rotation` | 5-12%: role-player money |
| `minimum` | under 5%: minimum, two-way or partial contracts |
| `out_of_league` | no NBA pay in the 2 seasons after the rookie deal |
| `never_paid` | never had an NBA salary (mostly 2nd-rounders who stayed overseas) |
| `data_gap` | no pay found, but a season we needed is missing from the source |
| `too_early` | the season after his rookie deal isn't in the data yet |

`stayed_with_team` says whether the next deal came from the team he played
for in his last rookie season (an extension or re-signing) or a new team.

## How to run it (Windows, PowerShell or the VS Code terminal)
From the repo folder, after step 2:
```powershell
git pull                                   # get the step 3 code
.\.venv\Scripts\Activate.ps1               # prompt starts with (.venv)
pytest                                     # 31 tests should pass
python scripts\load_salaries.py            # a few seconds
```
Unlike step 2 this doesn't touch stats.nba.com, so it works anywhere with
internet. Re-running is safe: it rebuilds the step 3 tables from the saved
files. `--refresh` downloads the files again.

## Results (real data, 2026-12-18)
Built in the cloud from a copy of the database loaded on Quentin's laptop,
so the numbers below are the real 660 picks.

- **601 of 660 picks** have NBA salary data. 3,678 salary rows matched.
- **Every first-round pick but one** has salary data. The exception,
  Nikola Milutinov (2015 #26), really never came to the NBA.
- **Only 2 holes** inside first-round rookie deals (Jared Cunningham,
  Guerschon Yabusele), out of 330. Data coverage is good.
- No rookie season is above 15% of the cap, so no salary was linked to the
  wrong player in an obvious way.

### What the first look shows
**Verdict by pick range, % of picks:**

| picks | max | starter | rotation | minimum | out of league | data gap | never paid |
|---|---|---|---|---|---|---|---|
| 1-5 | 55 | 15 | 11 | 15 | 4 | 2 | 0 |
| 6-10 | 15 | 13 | 31 | 36 | 2 | 4 | 0 |
| 11-20 | 12 | 18 | 25 | 25 | 15 | 5 | 0 |
| 21-30 | 6 | 16 | 16 | 24 | 32 | 5 | 1 |
| 31-45 | 3 | 3 | 16 | 22 | 39 | 11 | 6 |
| 46-60 | 0 | 1 | 6 | 15 | 33 | 15 | 29 |

- **The drop-off after pick 5 is steep.** More than half of top-5 picks
  earned a max or near-max next deal; at picks 6-10 it's 15%.
- **Late first-rounders are a coin flip:** a third of picks 21-30 were out
  of the league right after their rookie deal.
- **Good players stay.** 87% of max-level next deals came from the player's
  own team, versus 30% of minimum deals.
- **Second-round bargains** with the biggest next deals: Nikola Jokić,
  Chandler Parsons, Jalen Brunson, Khris Middleton, Draymond Green,
  Allen Crabbe, Malcolm Brogdon. These are exactly the "production per
  dollar" stories step 5 is built to find.
- **No. 1 picks**: 7 of 11 got a max next deal. Anthony Bennett (2013) was
  out of the league; Markelle Fultz's next deal was starter money.

## Known limits (worth knowing before step 5)
- **No 2024-25 season in the source.** This hits the 2019 and 2020 classes:
  55 players are `data_gap` rather than guessed. Step 4 settles them with
  games played (see [step 4](04-production.md#settling-the-data-gaps-d29)),
  or rows can be added by hand to `reference/salary_additions.csv`.
- **First-year pay, not total contract value.** The source has pay per
  season, not contract terms, so "how much" means the first season of the
  next deal as a share of the cap. For comparing players that's the fairer
  number anyway.
- **Extension vs re-signing vs signing elsewhere** isn't told apart directly;
  `stayed_with_team` is the closest thing we have.
- **Team codes** come from the salary source, which uses each franchise's
  current code (Seattle rows say OKC). That only matters for `stayed_with_team`.
