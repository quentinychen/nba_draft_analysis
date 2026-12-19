# Step 11: College shot profile

**Question:** before the draft, does *how* a prospect scored in college
(where his shots came from, how often he got to the line, how well he
made each kind) tell us anything about his NBA career that his draft slot
didn't already say?

Run it (any computer, offline, seconds, after step 8):

```powershell
python scripts\shot_profile.py
```

## The numbers (from Torvik, final college season)

| number | meaning |
|---|---|
| `three_rate` | share of his shots that were 3s |
| `rim_rate` | share at the rim (layups, dunks, putbacks) |
| `mid_rate` | share of 2s away from the rim (everything else) |
| `ftr` | free throws per shot: how often he got fouled |
| `rim_pct`, `three_pct`, `ft_pct` | how well he made each kind |

## How it's tested
Same as steps 7 and 8: Spearman correlation with NBA impact in years 3-6,
**after removing the draft pick's effect** (so 0 = nothing teams didn't
already know), checked separately for the 2010-15 and 2016-20 drafts. A
number counts as consistent only with the same sign and 0.10+ in both
halves (D46).

Then again inside three size groups (D59): guards (6-5 and under), wings
(6-6 to 6-8) and bigs (6-9 and up). A 7-footer taking 3s and a guard
taking 3s are different stories, so a signal could hide inside one group.

Finally, any consistent hint is added to step 10's prospect model to see
whether the honest test improves.

## Results (2010-2020 college picks, 531 players)

**All picks together: nothing.** Every shot-profile number is between
-0.04 and +0.05 after removing the pick, in both halves.

**By size:**
- **Wings: free-throw % passes the rule** (+0.14 and +0.15). A 6-6 to 6-8
  prospect who made his free throws did better than his draft slot
  suggested. FT% is a well-known sign that a player's shooting will carry
  over to the NBA, and this matches step 8's hint for lottery picks (FT%
  +0.15).
- **Bigs: free throws per shot nearly passes** (+0.14 and +0.10, just under
  the line once rounding is removed). Bigs who drew fouls did a little
  better.
- Guards: nothing that holds in both halves. Rim FG% flips from -0.27 to
  +0.26, which is what noise looks like.

**Caveat:** that's 7 numbers in 3 groups, 21 tries, so one or two can pass
by luck. Wing FT% is believable because it has a basketball reason and
agrees with step 8, but treat it as a hint.

**Does it make the board better?** Barely. Adding wing FT% to step 10's
model moves the honest test by about 0.01. The model still doesn't beat
the real draft order.

## What this means
NBA teams already price in shot profile. The one useful thing for a draft
board is a tie-breaker: **between two similar wings, take the better
free-throw shooter.** That rule is worth keeping in mind for the board,
even though it doesn't change the overall ranking.

## Files
- `src/nba_draft/shot_profile.py`: features, consistency tables, size groups, model test, report
- `src/nba_draft/college.py`: `add_college_features` now also adds `rim_rate` and `mid_rate`
- `scripts/shot_profile.py`: runs it
- `tests/test_shot_profile.py`: offline tests on made-up data
