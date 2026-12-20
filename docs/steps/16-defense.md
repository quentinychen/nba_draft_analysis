# Step 16: NBA defensive tracking and on/off

**Plan:** [new data plan](../analysis/06-new-data-plan.md), source 1.
**Status:** done 2026-12-20. Real data: 516 files downloaded on the laptop,
8,067 player-seasons. **Answer: no.** Defense numbers don't improve the
outcome or the early score.

## Why
Our outcome score, "impact minutes", is minutes x PIE. PIE is built from
the box score, so it rewards rebounds and blocks and can't see a wing who
locks up the other team's best scorer. That matters twice:

1. **Every test so far was graded on it.** If the target misses defense,
   a pre-draft number that predicts defense would look useless even if it
   worked.
2. **The early score (steps 9 and 15) has no defense in it.** It's the
   result that works for players from anywhere, so making it see defense is
   the most direct way to catch the Draymond and Mikal Bridges types.

## The data (all stats.nba.com, so the laptop runs it)

| file | endpoint | what it says | seasons | calls |
|---|---|---|---|---|
| `hustle_<season>.csv` | `LeagueHustleStatsPlayer` | deflections, contested shots, charges, loose balls, box-outs | 2016-17 on | 10 |
| `defend_overall_<season>.csv`, `defend_rim_<season>.csv` | `LeagueDashPtDefend` | opponents' FG% when he's the closest defender vs their usual FG%; "rim" = shots within 6 feet | 2013-14 on (tracking cameras) | 26 |
| `onoff_<season>_<team>.csv` | `TeamPlayerOnOffSummary` | the team's defensive and net rating with him on vs off the floor | every season | 480 |

About 520 calls, 20-30 minutes. Every file is saved in `data\raw\defense\`
and never downloaded twice, so if it stops, run it again.

## The numbers we build (all turned so bigger = better)
- **def_onoff:** team defensive rating with him off minus on. +3 means the
  team allows 3 fewer points per 100 possessions with him on the floor.
- **net_onoff:** team net rating on minus off.
- **dfg_diff / rim_dfg_diff:** opponents' usual FG% minus their FG% when
  he's guarding them (all shots / at the rim).
- **deflections_36, contests_36:** per 36 minutes (500+ minutes needed).

A season's on/off only counts if he played 250+ minutes **and** the team
played 250+ without him; otherwise it's noise. A player traded mid-season
has his teams combined, weighted by minutes.

## The questions
**Q1. A better outcome?** Two new outcomes for seasons 3-6:
- **on/off impact** = minutes on x net on/off, summed (like impact minutes,
  it rewards playing a lot *and* helping);
- **two-way** = the average of the PIE impact-minutes percentile and the
  on/off impact percentile (D72).

Which one agrees best with what the league actually paid (the second
contract, as a share of the cap), after removing the pick? The market sees
defense, so an outcome that agrees with it better is a fairer target.

**Q2. A better early score?** For each defense piece from the first two
seasons:
- alone, its beyond-the-pick correlation with seasons 3-6 (pass = +0.10 in
  both halves, as always);
- added to the early score as a sixth part, does the score's
  beyond-the-pick correlation go up by **+0.03 or more in both halves**
  (D73)? Only then does it join the steal watch.

Both questions are asked against the old outcome and the new two-way one.

**The halves:** 2010-15 vs 2016-20 drafts, as usual. Hustle stats only
start in 2016-17, so the 2010-15 drafts barely have them; for those pieces
the halves are odd vs even draft years instead (D72).

## Run it (laptop)
The first real run crashed after all the downloads finished. The rim
file names its columns differently (`FGA_LT_06`, `NS_LT_06_PCT` ...) from
the overall file. That's fixed, with a test using the real header. A rerun
uses the saved files.

```powershell
git pull
python scripts\defense.py
```
Then upload `data\defense_report.txt`. `--offline` rebuilds the report from
saved files.

## What the report has
1. Data checks: 250+ qualifying players a season, 300+ of our picks with
   on/off, defended-FG% gaps within ±25 points.
2. A spot check: Draymond, Gobert, Bridges, Smart, Thybulle, Bennett.
3. Q1 and Q2 tables.

## Results (real data, 2026-12-20)

**The data looks right.** Every season has 377-446 players with qualifying
on/off, and 492 of our picks have on/off in some season. Spot check, first
two seasons (bigger = better defense):

| player | pick | team defense on-off | opp. FG% drop | at the rim |
|---|---|---|---|---|
| Rudy Gobert | 27 | **+7.9** | +4 pts | **+11 pts** |
| Draymond Green | 35 | **+4.4** | +4 pts | +1 pt |
| Mikal Bridges | 10 | +2.4 | -4 pts | 0 |
| Anthony Bennett | 1 | -1.4 | -6 pts | -8 pts |

One check says LOOK: 126 of 6,895 player-seasons have a defended-FG% gap
beyond ±25 points. These are players who defended a handful of shots; the
code weights by shots defended, so they barely count.

**Q1. A better outcome? No.** Agreement with the second contract (share of
the cap), after removing the pick:

| outcome (years 3-6) | 2010-15 | 2016-20 |
|---|---|---|
| PIE impact minutes (the one we use) | **+0.85** | **+0.85** |
| two-way (PIE + on/off) | +0.65 | +0.67 |
| on/off impact | +0.23 | +0.28 |
| team-defense on/off impact | -0.06 | -0.09 |

What teams pay follows minutes and box-score production, not on/off, and
not team defense with the player on the floor. So the PIE-based outcome
stays. That doesn't prove PIE sees defense; it says the market and PIE
agree, and on/off adds mostly noise to both.

**Q2. A better early score? No.** No defense piece raised the early score
by +0.03 in both halves, against either outcome. Alone, against the outcome
we use (beyond the pick):

| early piece (first 2 seasons) | half 1 | half 2 | passes |
|---|---|---|---|
| team net rating, on minus off | +0.14 | +0.30 | yes, alone |
| opponents' FG% drop when he defends | +0.15 | +0.04 | no |
| same, at the rim | +0.15 | +0.07 | no |
| team defense, on minus off | -0.10 | -0.12 | no (wrong way) |
| deflections per 36 (odd/even years) | -0.01 | +0.06 | no |
| contests per 36 (odd/even years) | +0.01 | -0.11 | no |

Net on/off works alone, but it adds nothing to the score. The score
already has on-court plus-minus per 100, which carries the same
information. Adding it lowered the score a little (+0.58/+0.70 went to
+0.53/+0.68).

### What it means
- **The early score is already as good as public NBA data makes it.** It
  stays as it is: team-adjusted minutes, PIE, TS%, plus-minus and FT%.
- **Defense tracking numbers are noisy over two seasons.** Defended FG%
  only helped in the 2010-15 drafts. Team defense on/off even pointed the
  wrong way, probably because it depends on who a rookie shares the floor
  with.
- **For the thesis:** a second "no" from new data. The edge in the first two
  NBA seasons comes from minutes, efficiency and plus-minus, which the
  existing score already has.
- **Next in the plan:** consensus big boards (source 2), the only other
  source that passes the coverage gate.

## Code
`src/nba_draft/defense.py` (download, build, tests), `scripts/defense.py`,
`tests/test_defense.py` (made-up players, no internet).
