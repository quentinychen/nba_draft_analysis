# Step 15: Rookie minutes adjusted for team quality

**Why:** step 13 found that, at the same draft slot, rookies on bad teams
play clearly more minutes (-0.33 and -0.34 after removing the pick). Minutes
per game is one of the five parts of the early score that runs the steal
watch (analysis 1, step 9). So part of a high early score can just mean
"his team had minutes to give." Quentin asked to fix that (2026-12-19).

Run it on the laptop, after step 13 has saved its team files:

```powershell
python scripts\watch_list.py         # team-adjusted (the default once step 13's files exist)
python scripts\watch_list.py --raw   # the old step 9 score, for comparison
```

It prints a comparison (saved to `data\team_adjust_report.txt`), then the
usual watch list, now scored with adjusted minutes.

## How it works (D63)
1. **His team's record as a rookie.** For every player, his teams' win %
   over his first two NBA seasons, weighted by his minutes on each (so a
   mid-season trade counts both teams fairly). Uses step 13's standings.
2. **How much record alone moves minutes.** Among the 2010-2020 picks, a
   straight line through early minutes per game against that win %. The
   slope says how many minutes a rookie gains or loses per point of team
   win %.
3. **Adjusted minutes** = his minutes minus what his team's record alone
   would explain:
   `mpg - slope x (his team's win % - average win %)`.
   A rookie on a 20-win team has a few minutes taken off; one on a 55-win
   team has a few added. A player with no team record found keeps his raw
   minutes.
4. **New early score:** the same five parts, with adjusted minutes in place
   of raw minutes. History (2010-2020) and the watch players (2021-2025)
   are both re-scored, so the zones still mean the same thing.

## What the report shows
- The fitted line (how many minutes a .300 team gives a rookie compared
  with a .500 team).
- **Does it predict better?** Spearman with NBA impact in years 3-6, after
  removing the pick, for raw minutes, adjusted minutes, the raw early
  score and the adjusted early score, in both halves of the drafts.
- Whose scores move the most, up and down.
- Which 2021-2025 players change zone (steal watch, bust warning...).

## One thing to keep in mind
The outcome itself (impact in years 3-6) is built from minutes too, and
bad teams keep handing out minutes in years 3-6. So raw minutes get some
credit for "stayed on a bad team" in both the input and the outcome. If
the adjusted score predicts about as well as the raw one, that's still an
improvement: it reaches the same accuracy without leaning on the team's
record.

## Real results (laptop run)

_To be filled in after the laptop run._

## Files
- `src/nba_draft/team_adjust.py`: team win %, the fit, adjusted minutes, comparison report
- `src/nba_draft/watch.py`: `build_watch_list` takes the adjusted parts
- `scripts/watch_list.py`: uses the adjustment when step 13's files exist (`--raw` to skip)
- `tests/test_team_adjust.py`: offline tests on made-up data
