# Step 16: NBA defensive tracking and on/off

**Plan:** [new data plan](../analysis/06-new-data-plan.md), source 1.
**Status:** code and tests done; waiting on the laptop download for real
results.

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

## Results
Waiting on the laptop run.

## Code
`src/nba_draft/defense.py` (download, build, tests), `scripts/defense.py`,
`tests/test_defense.py` (made-up players, no internet).
