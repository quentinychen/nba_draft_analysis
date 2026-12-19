# Step 9: Steal-and-bust watch (2021-2025 drafts)

**Goal (Quentin, 2026-12-19):** use the top-pick busts, starting with
Anthony Bennett, as the benchmark for what a bust looks like, and use what
we've learned to flag current young players who look like the next steal
or the next bust.

## What we already know (analyses so far)
- **Before the draft**, body measurements (step 7) and college numbers
  (step 8) are almost fully priced into the pick. Only college assist /
  turnover ratio beats the slot, and only slightly.
- **After two NBA seasons** the early signal score (analysis 1: minutes per
  game, PIE, true shooting, plus-minus per 100, FT%) predicts seasons 3-6
  better than the draft slot. Nobody in the bottom fifth became a star.

So the watch list runs on the early NBA numbers, and the bust benchmarks
show what the busts looked like at every stage.

## The bust benchmarks (D54)
The three top-3 picks from 2010-2020 with the weakest seasons 3-6:

| | Bennett (#1, 2013) | Wiseman (#2, 2020) | Okafor (#3, 2015) |
|---|---|---|---|
| college BPM | 8.2 | 17.2 (3 games) | 9.5 |
| college assist/turnover | 0.54 | 0.50 | 0.52 |
| college FT% | .70 | .70 | .51 |
| early score | **14** | 48 | 51 |
| early plus-minus per 100 | -11.8 | **-14.0** | **-14.8** |
| early TS% / PIE | .44 / .061 | .57 / .100 | .54 / .110 |

What they share:
- **College passing was poor** (assist/turnover about 0.5), the one
  college number step 8 found that teams under-value. But plenty of top
  picks who did fine had the same (Derrick Favors 0.32, Wiggins 0.58), so
  it's a warning, not a verdict.
- **Their teams were crushed while they played:** -12 to -15 points per
  100 possessions, among the worst of any top-3 pick. Okafor and Wiseman
  had decent box scores (PIE ~.10, TS% .54-.57), so their early score was
  middling (around 50). **Bennett is the only one the early score caught
  clearly.** Okafor and Wiseman look like "scores well on bad teams,
  doesn't help the team win", which is where on/off and defensive
  tracking (the next step) should help.

The report lists every top-3 pick, weakest career first, with college,
combine and early numbers side by side, so you can see where the busts
separate and where they don't.

## How the watch list works
1. **Draft classes 2021-2025** are downloaded like step 2 (5 downloads,
   once) and kept in `data/raw/`. They're **not** added to `draft_picks`,
   so every earlier step still studies 2010-2020 only (D52).
2. **Early numbers** come from the stats files step 4 already saved (they
   cover every NBA player), with analysis 1's rules: first two NBA
   seasons he played, 500+ minutes. Seasons through 2025-26 (the last
   complete one); 2025 draftees have one season so far.
3. **Scored against history** (D53): each of the five numbers is ranked
   against the 438 qualified 2010-2020 picks, then averaged. So "70" means
   the same thing for a 2024 rookie as in analysis 1.
4. **Zones** (D55):

   | zone | rule | what history says |
   |---|---|---|
   | bust warning | lottery pick (1-14), score 25 or under | no star from this zone in 2010-2020 |
   | struggling | pick 15+, score 25 or under | about 2 in 3 washed out |
   | steal watch | pick 15+, score 70 or over | 39% of picks 11-30 became stars, 82% starters |
   | living up to it | lottery pick, score 70 or over | 72% of picks 1-10 became stars |
   | in between | everything else | |

5. **Comps:** the 3 historical players whose five early numbers were
   closest to his, and which bust benchmark he's nearest to (a distance;
   under about 0.5 is close).
6. **A test on players the method never saw:** the 2021-2023 classes have
   already played seasons 3+, so the report checks whether their early
   scores went with more minutes since.

## How to run it (Windows, PowerShell or the VS Code terminal)
```powershell
git checkout main
git pull
.\.venv\Scripts\Activate.ps1
pytest                              # 82 tests should pass
python scripts\watch_list.py        # 5 draft downloads the first time, then seconds
```
The report is saved to `data\watch_report.txt` and every player to
`data\watch_list.csv` (open it in Excel and sort by early_score).
It needs step 4's stats files for 2021-22 to 2025-26, which
`load_stats.py` already downloaded.

## Tested before the real run
On a stand-in: the 2016-2020 picks relabelled as 2021-2025 (their real
seasons shifted 5 years). Jarrett Culver came out as the only bust
warning, nearest to Bennett. Brogdon, Derrick White and Brandon Clarke
were on the steal watch. That's the right answer for those players, which
is what a stand-in can show.

## Results
Not run on real 2021-2025 data yet (it needs the laptop). The results go
here after the first run.
