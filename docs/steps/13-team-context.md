# Step 13: Team context

**Question:** does where a player lands change how his career goes? Three
parts:

- **Pre-draft:** does the drafting team's record the season before (a bad,
  rebuilding team) predict how the pick turns out, beyond the pick itself?
- **Development:** do players whose team changed head coach in their first
  two seasons, or who were traded early, do worse than their slot?
- **For the steal watch (step 9):** do bad teams hand rookies extra
  minutes, which would make their early numbers look better than they are?

Run it on the laptop (stats.nba.com ignores cloud servers), after steps 2-5:

```powershell
python scripts\team_context.py             # ~527 calls the first time, 15-20 minutes
python scripts\team_context.py --offline   # report from saved files only
```

## The data (D61)
- **Standings** for every season 2009-10 to 2025-26 (17 calls): each
  team's win %.
- **Head coach** of every team in every season (30 teams x 17 seasons =
  510 calls). A coaching change = a different head coach from the season
  before. The NBA lists the coach at the end of the season, so a
  mid-season firing counts as a change in that season.
- **Trades** come from data we already have: the player's team in his
  second NBA season vs his first (draft-night trades don't count; he
  hadn't played for the drafting team yet).

## What each number means

| number | meaning |
|---|---|
| `draft_team_prev_win` | the drafting team's win % the season before the draft |
| `rookie_team_win` | his team's win % in his first NBA season |
| `coach_changes` | head-coach changes on his rookie team in his first two seasons (0-2), counted whether or not he was still there (D61) |
| `traded_early` | on a different team in season 2 than in season 1 |

Tested the same way as every step: Spearman with NBA impact in years 3-6,
raw and after removing the pick's effect, in both halves of the drafts
(rule D46).

## First result (from data we already had): early trades
Players traded before their second season did clearly worse than their
slot: -0.21 (2010-15) and -0.23 (2016-20) after removing the pick. That
passes the consistency rule. 122 of 539 players were traded that early;
they ended up around the 44th outcome percentile against 62 for everyone
else.

**But read it the right way round.** Those players also got fewer
minutes as rookies (13.4 per game against 18.6). Teams mostly trade young
players who aren't working out, so an early trade is a *symptom*, not a
cause. It's useful as a warning sign for the steal watch, but it isn't
known before the draft. Some stars were traded early too:
Gilgeous-Alexander, Sabonis, Vučević, Middleton, Haliburton.

## Results for team record and coaching changes

_To be filled in after the laptop run._

A note on the code: with made-up random team data, team record and
coaching changes come out near 0 (as they should), so any signal in the
real run comes from the data, not from how it's counted.

## Files
- `src/nba_draft/team_context.py`: download, features, tests, report
- `scripts/team_context.py`: runs it
- `tests/test_team_context.py`: offline tests with fake downloads
