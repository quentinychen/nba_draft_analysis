# Analysis 1: what predicts a steal or a bust?

**Question (Quentin, 2026-12-19):** can we find the next Jokić, Brunson or
Draymond Green, or even a high-quality role player / defensive wing like
Harrison Barnes? Which stats would show it, and is there any correlation?
And can we tell whether highly rated prospects will bust?

**Short answer:** after a player's first two NBA seasons, yes, a fair
amount. Before the draft, not with the data we have yet (see the last
section for what that would need).

Run it yourself (no downloads, a few seconds):
```powershell
python scripts\find_signals.py
```
It prints the report below, saves it to `data\signals_report.txt`, and
saves every pick's early numbers and score to `data\early_signals.csv`
(open it in Excel and sort).

## The idea in plain words

We split every career in two:

- **Early** = the first 2 NBA seasons he actually played (D38). For a
  stashed pick like Jokić that's 2015-16 and 2016-17, not the season he
  spent in Serbia.
- **Later** = seasons 3-6 after the draft (D39). We measure three things:
  minutes (did coaches keep playing him?), impact minutes (minutes x PIE,
  same as step 5) and the size of his second contract (step 3).

Then for each early number we ask: **do players who rank higher on it go
on to rank higher later?** That's a correlation. 0 means no link, 1 means
a perfect one, negative means the opposite direction. In sports data
anything above about 0.3 is a real, useful link; above 0.5 is strong.

### The important twist: "pick-adjusted"
A #3 pick gets more minutes and more chances than a #45 pick no matter
what. So "players who played more early did better later" is partly just
"high picks do better", which we already knew. To find **steals** we need
"among players taken at the same pick, the one with more X did better".
So every correlation is worked out twice:

- **raw**: straight correlation.
- **pick-adjusted**: first take out what draft position explains, on both
  sides, then correlate what's left (a "partial correlation", D40).

For comparison, draft position by itself correlates about 0.44 with later
impact.

Only the 438 picks with 500+ minutes in their first two seasons get early
numbers. Under 500 the rates are mostly noise (same rule as step 5).

## Results (real data, 2026-12-19)

### 1. Which early numbers matter
Pick-adjusted correlation with later impact minutes (higher = stronger):

| early number (first 2 seasons) | pick-adjusted | in plain words |
|---|---|---|
| PIE | **0.52** | the all-in-one box score number is the best single signal |
| minutes per game | **0.44** | coaches see things in practice the box score doesn't |
| true shooting % | **0.42** | efficient scorers keep getting minutes |
| points per 100 possessions | 0.40 | |
| plus-minus per 100 | 0.30 | team does better with him on the floor |
| free-throw % | 0.20 | shooting touch; the classic "will his shot develop" signal |
| assist % | 0.18 | the Jokić / Brunson / Draymond signal |
| steals + blocks per 100 | 0.14 | weak, and only in 2010-15 (see below) |
| age at the draft | -0.05 | strong raw (-0.25), but teams already draft by it |
| defensive rating | -0.02 | nothing: it's mostly the team's defense |

Each early number above beats **draft position itself** once you know
the pick. In other words: after two seasons, what a player has shown
tells you more than where he was picked.

**Is it stable?** We checked the 2010-15 and 2016-20 drafts separately.
PIE (0.55 / 0.50), minutes (0.43 / 0.47), true shooting (0.42 / 0.46) and
FT% (0.19 / 0.24) hold up in both halves. Steals + blocks (0.22 / 0.03)
does not, so we don't trust it.

### 2. The early signal score
We made one number from the five signals that held up: the average
percentile of minutes per game, PIE, true shooting %, plus-minus per 100
and FT% (0-100, D40). Equal weights, nothing fitted, so it can't be
tuned to the answers.

What happened to players in each fifth of the score (in %):

| picks | early score | players | became a star | became a starter | washed out |
|---|---|---|---|---|---|
| 1-10 | bottom 20% | 14 | 0 | 14 | 21 |
| 1-10 | top 20% | 34 | 62 | 88 | 0 |
| 11-30 | bottom 20% | 33 | 0 | 6 | 52 |
| 11-30 | top 20% | 39 | 36 | 79 | 0 |
| 31-60 | bottom 20% | 41 | 0 | 12 | 68 |
| 31-60 | top 20% | 15 | 20 | 60 | 7 |

(Star = top 10% of all 660 picks in later impact. Starter = 5,400+
minutes in seasons 3-6. Washed out = under 1,000. Full table in the report.)

- **No player in the bottom fifth became a star, at any pick.**
- **A top-fifth second-rounder did better than a typical lottery pick:**
  60% became starters.

### 3. The players you asked about
| player | pick | early score | what the early numbers showed |
|---|---|---|---|
| Nikola Jokić | 41 | **90** | PIE .157 as a young player, 62% true shooting, +5 per 100. The loudest signal in the data. |
| Jalen Brunson | 33 | 69 | assist % 24, good TS and FT%, positive plus-minus on limited minutes |
| Khris Middleton | 39 | 63 | 27 minutes a game, 86% FT |
| Draymond Green | 35 | **44** | missed. Shot 47% TS. Only hints: +1 per 100 and high steals + assists for a big |
| Harrison Barnes | 7 | 56 | average box score, but 27 minutes a game from day one |
| Anthony Bennett | 1 | **14** | the lowest top-5 score: 44% TS, -12 per 100, 14 minutes a game |
| Jarrett Culver | 6 | 24 | 47% TS, 50% FT |
| Dragan Bender | 4 | 29 | -9 per 100, PIE .053 |

Every top-10 pick with a score under 40 is listed in the report: almost
all ended on minimum deals or out of the league. The exceptions were
role players (Biyombo, Austin Rivers, Wesley Johnson).

### 4. Role players and defensive wings (the Barnes type)
These are players who got 5,400+ minutes in seasons 3-6 with a PIE under
.095: coaches kept playing them although the box score calls them average.
58 players, including Barnes, Caldwell-Pope, Avery Bradley, Marcus Smart,
OG Anunoby, Jaden McDaniels. Compared with players who washed out
(medians of their first two seasons):

| early number | role players | washed out |
|---|---|---|
| minutes per game | **23.0** | 14.4 |
| share of shots that are 3s | **42%** | 33% |
| true shooting | .527 | .500 |
| plus-minus per 100 | -2.9 | -5.2 |
| steals per 100 | 1.42 | 1.43 |
| PIE | .070 | .068 |

What separates them: **coaches played them early, they took 3s, and they
didn't hurt the team**. What doesn't: PIE, steals, blocks. **Their defense
is invisible in the box score.** That matches step 5, where Barnes, KCP,
Shumpert and Bradley were flagged "paid more than produced": the market
was paying for defense our numbers can't see.

## What this means and its limits
- **Minutes are a signal, not just a result.** Coaches watch every
  practice; minutes carry that information. But they also depend on the
  team: a rookie on a deep contender plays less than he would on a
  rebuilding team. Read a low-minutes rookie on a good team with care.
- **Correlation, not cause.** Shooting well early doesn't *make* a player
  a star; it's a sign of skills that do.
- **Draymond is the warning.** His value (defense, passing, organising)
  barely shows in 2010s box scores. Any box-score method will miss some
  players like him.
- **Small samples.** There are only ~20 late-pick stars in 11 drafts, so
  the star percentages above move a lot with one player.
- A stashed player's two early seasons can overlap with "year 3" (Jokić:
  his second NBA season is year 3). It affects a handful of players.

## Next: seeing defense, and judging prospects before they play

### A. Defense the box score misses (doable now with nba_api, on the laptop)
stats.nba.com has tracking data we haven't pulled yet, which is exactly
what the Barnes / KCP type needs:
- **Hustle stats** (from 2015-16): deflections, contested shots, charges
  drawn, loose balls (`LeagueHustleStatsPlayer`).
- **Defensive tracking** (from 2013-14): opponents' shooting % when he's
  the closest defender (`LeagueDashPtDefend`).

Only covers about the 2013-2020 drafts' early seasons. To be checked
before building.

### B. Judging a prospect before he plays an NBA game (needs new data)
The analysis above needs two NBA seasons. For a Bennett Stirtz before the
draft you need pre-draft numbers:
- **Draft combine measurements** (height, wingspan, standing reach,
  vertical, agility): nba_api has these (`DraftCombinePlayerAnthro`,
  `DraftCombineStats`). Free, same source as the rest of the project.
  Not every player attends.
- **College stats** (TS%, assist %, steals, blocks, usage, age, team
  strength): nba_api doesn't have college stats. A source with terms that
  allow this use still needs to be found (Basketball Reference was
  rejected on terms in step 3, D18). International players would need yet
  another source.

With those, the same method works: correlate pre-draft numbers with the
later outcome, pick-adjusted.

### C. Judging this year's rookies (doable soon)
Bennett Stirtz was picked #16 in 2026 (by Memphis, traded to Oklahoma
City). Once 2026-27 is pulled with step 4's loader, his early score can be
worked out against the 438 players here. A half-season is noisy, and on a
deep Thunder team his minutes will understate him, so treat a first-season
read as a rough early look; the full score needs his second season.
