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

## Results (real data, Quentin's laptop, 2026-12-19)
293 picks drafted 2021-2025, 205 with 500+ minutes in their first two NBA
seasons (through 2025-26). The 2025 class has only one season so far, so
their scores are a first look.

### First: does the score work on players it never saw? Yes.
The 2021-2023 classes have already played seasons 3 and later. Their
early scores went with their minutes per season since at **+0.53** (125
players), almost exactly what analysis 1 found for 2010-2020 (+0.56). By
fifths of the score:

| early score fifth | median score | minutes per season since |
|---|---|---|
| 1 (lowest) | 26 | 408 |
| 2 | 47 | 861 |
| 3 | 53 | 996 |
| 4 | 62 | 1,485 |
| 5 (highest) | 73 | 1,748 |

The bottom fifth plays about a quarter as much as the top fifth.

### Bust warnings (lottery picks, score 25 or under)
All three are nearest to Anthony Bennett of the bust benchmarks:

| player | pick | early score | what stands out |
|---|---|---|---|
| Johnny Davis | #10, 2022 | 9 | PIE .042, 45% TS, 55% FT, -9 per 100; distance to Bennett 0.23 (very close) |
| Jett Howard | #11, 2023 | 17 | under 10 minutes a game, PIE .047 |
| James Bouknight | #11, 2021 | 23 | PIE .054, 46% TS, -8 per 100 |

History: no lottery pick in this zone became a star (2010-2020).

Lottery picks just above the line (25-40, "in between" but worth
watching): Cody Williams (#10, 2024) 27, Rob Dillingham (#8, 2024) 28,
Tidjane Salaün (#6, 2024) 35, Joshua Primo (#12, 2021) 36, Devin Carter
(#13, 2024) 38. Nikola Topić (#12, 2024), Khaman Maluach (#10, 2025) and
Noa Essengue (#12, 2025) haven't played 500 minutes yet, so no score.

### Steal watch (pick 15+, score 70 or over): 19 players
The top of the list:

| player | pick | early score | closest comps |
|---|---|---|---|
| Ajay Mitchell | #38, 2024 | 88 | Desmond Bane, Immanuel Quickley, Monté Morris (+14 per 100) |
| Cam Spencer | #53, 2024 | 83 | Isaiah Thomas, Tyrese Maxey, Monté Morris (95% FT, 64% TS) |
| Trey Murphy III | #17, 2021 | 82 | Malcolm Brogdon, Cameron Johnson, Luke Kennard |
| Jared McCain | #16, 2024 | 77 | Luke Kennard, Payton Pritchard, Cameron Johnson |
| Baylor Scheierman | #30, 2024 | 76 | Payton Pritchard, Davis Bertans, Luke Kennard |
| Corey Kispert | #15, 2021 | 75 | Mikal Bridges, Landry Shamet, Cameron Johnson |
| Herbert Jones | #35, 2021 | 74 | Landry Shamet, Cameron Johnson, Mikal Bridges |

Also: Kasparas Jakučionis, Ryan Kalkbrenner, Kel'el Ware, Brandin
Podziemski, Tristan da Silva, Jaime Jaquez Jr., Nikola Jović, Quentin
Grimes, Javon Small, Quinten Post, Bones Hyland, Jaylon Tyson.

**Herbert Jones is the defensive-wing case Quentin asked about:** a #35
pick who played 30 minutes a game from the start. His comps are 3-and-D
wings (Bridges, Cameron Johnson), and his defense mostly doesn't show in
the score, so if anything the score undersells him.

The steal list leans towards **shooters** (FT% 80-95%, TS% 57-64%), which
is what the score rewards. Most players' nearest bust benchmark is far
away (distance about 1), as it should be.

### Living up to it (lottery, 70+): 21 players
Led by Kon Knueppel (#4, 2025) 96 after one season, Jalen Williams (#12,
2022) 91, Chet Holmgren (#2, 2022) 90, Victor Wembanyama (#1, 2023) 87.
Cooper Flagg (#1, 2025) is at 77 after one season: strong PIE (.128),
but the team was -5 per 100 with him on the floor.

### The bust benchmarks, confirmed on real data
Same as the stand-in: Bennett, Wiseman and Okafor all had about 0.5
assists per turnover in college and -12 to -15 per 100 in their first
two NBA seasons. Only Bennett had a low early score. The combine columns
are blank for all three: none of them did the full measurements.

### Limits
- A score is two seasons of box-score numbers. Defense, injuries and
  role (a rookie on a contender plays less) aren't in it.
- 2025 draftees have one season: treat their scores as provisional.
- The zones come from 2010-2020 odds, which are small samples (a few
  dozen players per cell).
