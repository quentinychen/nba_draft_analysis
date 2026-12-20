# New-data step 0: where did the picks come from?

**Plan:** [06-new-data-plan.md](06-new-data-plan.md), step 0. **Run it**
(any computer, seconds, no downloads):

```powershell
python scripts\where_picks_came_from.py
```

It prints the report and saves `data\routes_report.txt`. The code is
`src/nba_draft/routes.py`; hand fixes are in `reference/club_countries.csv`.

## Why count first
Before building a loader for international, G League or Australian stats,
we need to know how many of our 660 picks each source could cover. With
about 60 players per half, chance alone moves a correlation by about ±0.13,
more than our +0.10 pass line, so a source covering fewer than ~100 picks
can only ever be "exploratory" (D69).

## How it works
Our `draft_picks` table already says where each player was drafted from,
e.g. "KK Mega Leks (Serbia)". The code reads the country in the brackets,
fills in the 7 clubs the NBA listed without one (by hand, in
`reference/club_countries.csv`), and groups countries into the league
their clubs mostly play in. Serbian, Croatian and Slovenian clubs share
one league, the ABA (Adriatic) League, where Jokić played. "D-League"
clubs are counted as the G League.

To score how each pick did, it uses **beat_slot** from the mispricing
work (D64): his outcome percentile in seasons 3-6 minus what picks within
2 slots of his usually reached. Players who never came over from Europe
count as reaching nothing, which is the honest view from the team's side:
the pick gave them nothing.

## Results (real data, 2010-2020)

| route | picks | 1st round | played 500+ min in first 2 seasons | average beat_slot | beat slot by 10+ pts | beat slot by 30+ pts |
|---|---|---|---|---|---|---|
| college | 535 | 281 | 373 (70%) | +0.015 | 196 (37%) | 62 (12%) |
| **international** | **113** | 45 | **58 (51%)** | **-0.064** | 24 (21%) | 7 (6%) |
| prep / no team | 7 | 3 | 6 | +0.071 | 3 | 2 |
| G League | 5 | 1 | 1 | -0.194 | 0 | 0 |

The 118 "international or other club" picks from step 2 are really 113
international picks plus 5 who came from the G League (D-League).

**By league (113 international picks):** ABA League 28, Spain (ACB) 26,
France 17, Germany 6, Australia/NZ 5, Lithuania 5, Turkey 5, Greece 4,
Israel 4, China 3, South America 3, and 7 in 5 more countries. Three
leagues hold 71 of the 113.

**The biggest international hits:** Jokić (#41, +0.59, the best of any
non-college pick), Gobert (#27, +0.46), Capela (#25), Lauvergne (#55),
Giannis (#15), Zubac (#32), Schröder (#17), Hartenstein (#43). The prep
picks did well too: KJ Martin, Mitchell Robinson, Anfernee Simons.

### What it means
1. **International picks miss their slot more often than college picks,
   in both rounds** (-0.06 on average for both 1st and 2nd rounders).
   Half of them never played 500 minutes in their first two seasons,
   mostly because they stayed in Europe. A big beat (30+ points) is half
   as common as for college picks: 6% vs 12%. Jokić and Giannis are real,
   but they're the exceptions that make the group look better than it is.
2. **So an international model has two jobs, not one:** predict whether
   he'll come over and play at all, and then how good he'll be. The second
   needs league stats; the first might not.
3. **Coverage, against the D69 gate:**

| source | 2010-2020 picks it could cover | gate |
|---|---|---|
| NBA defense tracking / on-off | 438 who played 500+ early minutes (tracking from the 2013 drafts) | passes |
| Consensus big boards | in principle all 660 | passes |
| EuroLeague / EuroCup API | **at most 100** (every pick from a European club); really only those whose club played in those two competitions that season, probably well under half | exploratory |
| NBL Australia (box scores from 2015-16) | 3 | can't be tested |
| G League before the draft | 5 | can't be tested |

4. **Changes to the plan:** NBL and G League drop out of the 2010-2020
   tests entirely; they stay possible as a look at the 2021+ classes. A
   EuroLeague/EuroCup loader alone would cover a minority of even the
   international picks. Covering the big three leagues (ABA, ACB, France)
   would need each league's own stats site, and none of them has a
   free API we know of. That makes **NBA defense (step 16) and consensus
   boards** the only new sources that can pass the test, which matches the
   recommended order.

## Hand fixes (reference/club_countries.csv)
Seven clubs had no country in the NBA's data: Movistar Estudiantes
(Spain), SPO Rouen (France), KK Mega Vizura (Serbia, 3 picks), Xinjiang
and Fujian (China), Denain (France), FC Bayern (Germany).
