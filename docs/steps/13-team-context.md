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

## Results for team record and coaching changes (laptop run, 2026-12-19)

All 527 files downloaded with no failures (17 standings, 510 team-season
head coaches).

| | 2010-15 raw | after pick | 2016-20 raw | after pick |
|---|---|---|---|---|
| drafting team's win % the season before | -0.16 | +0.03 | -0.06 | +0.11 |
| his team's win % as a rookie | -0.16 | -0.04 | -0.09 | +0.03 |
| head-coach changes, first 2 seasons | -0.06 | -0.04 | +0.06 | -0.04 |
| traded before season 2 | -0.29 | **-0.21** | -0.29 | **-0.23** |

- **Team record doesn't matter once you know the pick.** The raw numbers
  are negative only because bad teams pick earlier. After removing the
  pick, it's about 0 in one half and +0.11 in the other, so it isn't
  consistent.
- **Coaching changes don't matter either.** Players whose rookie team
  changed coach twice in two years did as well as anyone (picks 1-30:
  outcome percentile 71 with 2 changes, 65 with 1, 66 with 0).
- **Early trades** stay the only consistent number, and they're read as
  a symptom (see above).

### The big one: bad teams hand rookies minutes
Early minutes per game against his rookie team's win %, after removing
the pick: **-0.33 (2010-15) and -0.34 (2016-20)**. That's one of the
strongest, most stable links in the project. At the same draft slot, a
rookie on a bad team plays clearly more than one on a good team.

**Why that matters:** minutes per game is one of the five parts of step
9's early score (the steal watch). So some of a rookie's early score is
just "his team had minutes to give," not "he earned them." A rookie
playing big minutes on a winning team is a stronger signal than the same
minutes on a 20-win team. The natural follow-up is a team-adjusted
early score: minutes measured against what rookies on similar teams get.

A note on the code: with made-up random team data (before the real run), team record and
coaching changes come out near 0 (as they should), so any signal in the
real run comes from the data, not from how it's counted.

## Files
- `src/nba_draft/team_context.py`: download, features, tests, report
- `scripts/team_context.py`: runs it
- `tests/test_team_context.py`: offline tests with fake downloads
