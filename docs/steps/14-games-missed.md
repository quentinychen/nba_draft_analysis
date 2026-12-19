# Step 14: Injuries and games missed in college

**Question:** do prospects who missed time in college (usually injuries)
turn out worse than their draft slot? A team picking the best player
available would want to know whether to mark them down.

Run it (any computer, offline, seconds, after step 8):

```powershell
python scripts\availability.py
```

## What we can measure (D62)
Torvik records how many games each player played, not *why* he missed
any. Injury, suspension and a late eligibility ruling all look the same.
So this measures **availability**, not medical history:

| number | meaning |
|---|---|
| `final_share` | his games / his team's games, final college season |
| `career_share` | the same over his whole college career (up to 5 seasons before the draft) |
| `missed_big` | 1 if he played under 60% of his team's games in any college season |

A team's games = the most games any of its players played that season
(Torvik has no schedule; a starter who never missed a game is a close
stand-in).

## Results (2010-2020 college picks, 531 players)

| | 2010-15 raw | after pick | 2016-20 raw | after pick |
|---|---|---|---|---|
| final-season share | -0.01 | +0.03 | +0.00 | +0.02 |
| career share | +0.15 | +0.07 | +0.11 | +0.08 |
| missed 40%+ of a season | -0.07 | +0.00 | +0.04 | +0.05 |

**Missing college games did not predict busts.** 44 picks missed 40% or
more of a college season. They were taken a little later on average
(pick 32.8 against 29.1) and turned out about the same (51st percentile
against 53rd).

The players who barely played their final college season mostly did
fine:

| player | pick | final season played | NBA outcome percentile |
|---|---|---|---|
| Michael Porter Jr. | #14, 2018 | 9% | 83 |
| James Wiseman | #2, 2020 | 10% (suspension) | 52 |
| Darius Garland | #5, 2019 | 16% | 95 |
| Mitch McGary | #21, 2014 | 22% | 14 |
| Kyrie Irving | #1, 2011 | 30% | 96 |
| CJ McCollum | #10, 2013 | 40% | 96 |
| OG Anunoby | #23, 2017 | 47% | 81 |

Ten of the twelve lowest were at or above the middle of the outcomes.

**Career availability** (playing nearly every game across college) points
the right way in both halves (+0.07, +0.08) but stays under the 0.10 line.
It's a faint durability hint, not a signal. Adding all three to step 10's
model changes the honest test by 0.00 to 0.03.

## What this means for a draft board
- **Don't mark a prospect down just for a missed college season.** If
  anything, injured players who slid a few picks (Porter, Anunoby,
  McCollum) were bargains. Teams seem to discount injuries about right,
  or a little too much.
- The limit: this only covers players who were drafted. A prospect whose
  medicals were bad enough to go undrafted isn't in the data, and teams
  see the medical reports, which we don't.

## Files
- `src/nba_draft/availability.py`: features, tests, report
- `scripts/availability.py`: runs it
- `tests/test_availability.py`: offline tests on made-up data
