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

## Real results (laptop run, 2026-12-19)

**The fit (438 qualified 2010-2020 picks):** early minutes per game =
26.4 - 14.8 x team win %. From the record alone, a rookie on a .300 team
gets **3.0 more minutes per game** than one on a .500 team.

| | 2010-15 raw | after pick | 2016-20 raw | after pick |
|---|---|---|---|---|
| minutes per game (raw) | +0.56 | +0.43 | +0.59 | +0.47 |
| **minutes, team-adjusted** | +0.63 | **+0.51** | +0.66 | **+0.57** |
| early score (raw) | +0.60 | +0.57 | +0.72 | +0.69 |
| early score, team-adjusted | +0.61 | +0.58 | +0.73 | +0.70 |

**What this means:**
- **Adjusted minutes are a clearly better signal than raw minutes:** +0.08
  and +0.10 better after removing the pick, in both halves. Taking the
  team's record out makes minutes say more about the player.
- **The whole early score improves only a little (+0.01)**, because
  minutes are one part of five and the other parts (PIE, true shooting,
  plus-minus, FT%) already carried most of the signal. It's still the
  better score and is now the default.
- **Who it moves:** rookies who played real minutes on great teams go up
  (Kyle Anderson on the Spurs: 14.4 -> 19.5 adjusted minutes, score 54 ->
  59; Patrick McCaw, Reggie Jackson, Jordan Bell). Rookies padded by bad
  teams come down (Nik Stauskas 20.1 -> 16.6 on the 2014-15 Kings;
  Richaun Holmes, Andrew Nicholson, Anthony Brown).

**Steal watch 2021-2025:** 8 players change zone, all of them near a zone
line (scores within 3 points of 25 or 70):

| player | pick | before | after |
|---|---|---|---|
| Kennedy Chandler | #38, 2022 | 26 in between | 25 struggling |
| Kris Murray | #23, 2023 | 26 in between | 24 struggling |
| **Cody Williams** | #10, 2024 | 27 in between | **25 bust warning** |
| **Pelle Larsson** | #44, 2024 | 69 in between | **70 steal watch** |
| Bronny James | #55, 2024 | 25 struggling | 26 in between |
| Collin Murray-Boyles | #9, 2025 | 69 in between | 70 living up to it |
| Micah Peavy | #40, 2025 | 27 in between | 24 struggling |
| Javon Small | #48, 2025 | 72 steal watch | 69 in between |

Cody Williams picks up a bust warning (his minutes came on a bad Utah
team), and Pelle Larsson joins the steal watch (real minutes on a good
Miami team). A player right on a line can flip with a small change, so
treat these as "close calls" rather than new verdicts.

## Files
- `src/nba_draft/team_adjust.py`: team win %, the fit, adjusted minutes, comparison report
- `src/nba_draft/watch.py`: `build_watch_list` takes the adjusted parts
- `scripts/watch_list.py`: uses the adjustment when step 13's files exist (`--raw` to skip)
- `tests/test_team_adjust.py`: offline tests on made-up data
