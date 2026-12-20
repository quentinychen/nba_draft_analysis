# Plan: find where the draft is most likely to be wrong

**Status:** approved by Quentin 2026-12-19. Steps A-E are done: see [04-mispricing-results.md](04-mispricing-results.md).
Steps F (consensus boards), G (international) and H (defense tracking) move
to the [new data plan](06-new-data-plan.md); I (Streamlit) is still open.

## Why a new goal
Steps 7-14 asked "can we rank prospects better than NBA teams do?" The
answer so far is no. College numbers, measurements, shot profile, age and
games missed are almost fully priced into the draft order. Our college
model reaches +0.36 to +0.42 against NBA careers, while the real draft
order reaches +0.60 to +0.64.

A narrower goal is more realistic, and it's still useful for picking the
best player available: **find the players the draft is most likely to have
mispriced, and flag them.** We don't need to beat the whole draft order.
We only need to know, at a given slot, which players are better or worse
bets than the slot suggests.

## How every step will be judged (the same honest test as before)
1. **Train on one half of the drafts, test on the other** (2010-15 to
   2016-20, then the other way round), the same halves as D46.
2. **The main number is "beyond the pick":** Spearman correlation between
   our flag score and NBA impact in years 3-6, after removing the pick's
   effect. Today it's about 0 (-0.03 and +0.07).
   - **It worked** if the number is +0.10 or more in both directions.
3. **The flag test,** which is what a team would actually use: take the
   10% of players we rate most above their slot. Did they beat what their
   slot usually produces (step 5's pick baselines) by 10+ percentile
   points, in both halves? The same goes for the 10% we rate most below
   their slot.
4. **A final check on new players.** Score the 2021-2023 classes, which no
   model has seen, against their team-adjusted early score (step 15),
   since their years 3-6 haven't happened yet.

Anything that passes 2 or 3 joins a single "mispricing score". Anything
that fails is written up as a no, like steps 11 and 14.

## The steps

### A. Predict the draft's mistakes directly
- **What it adds:** step 10's model learned "who becomes good," which the
  teams also know. This one learns **"who beats his slot."** The target
  becomes the outcome minus what the slot usually produces (step 5's
  baselines). It's the single most direct way to look for mispricing.
- **Data:** what we already have (college stats, combine, age, games
  missed, pick baselines).
- **Effort:** small (one module, reusing step 10's ridge model and test).

### B. Second-round focus
- **What it adds:** teams spend far less scouting time on picks 31-60, so
  mispricing should be easier to find there. Step 8 already had a hint
  (defensive BPM +0.17 among second-rounders). We'd run A's model and the
  flag test inside the second round only.
- **Data:** the same as A.
- **Effort:** small (a filter and a section in the same report).
- **Caveat:** 251 second-round college picks in training, so the halves are
  small. We'd need a strong result to trust it.

### C. Train on the early-NBA score instead of years 3-6
- **What it adds:** years 3-6 limit us to the 2010-2020 drafts. The
  team-adjusted early score (step 15) predicts years 3-6 well (+0.58 and
  +0.70 after the pick) and exists for the 2021-2025 classes too. Using it
  as the target adds about 40% more players and much fresher drafts,
  closer to how teams draft today.
- **Data:** the same, plus the 2021-2025 college matches from step 10.
- **Effort:** small.
- **How we'll know:** the same test, plus whether a model trained this way
  still predicts years 3-6 for 2010-2020.

### D. College improvement from year to year
- **What it adds:** every test so far used only the final college season.
  A player whose BPM, FT% or 3-point % jumped between seasons may still be
  improving, and the draft might weight his last year less than it
  deserves (or more).
- **Data:** already loaded (Torvik has every college season, 2008-2027).
- **Effort:** small to medium (change from his previous season, for
  players with 2+ seasons; one-and-done players get none).

### E. Separate models for guards, wings and bigs
- **What it adds:** the same number means different things by size.
  Step 11 found wing FT% and big-man free-throw rate. Three small models
  (or one model with size-specific pieces) could pick these up.
- **Data:** the same.
- **Effort:** small.
- **Caveat:** about 175 players per group, so the risk of fitting noise
  is high. This is the step most likely to look good and fail the test.

### F. Pre-draft consensus boards and mock drafts
- **What it adds:** the pick is one team's choice on one night. A
  consensus big board says where the public ranked a player. **Players who
  fell well below consensus, or rose well above it,** are a classic place
  for mistakes, and comparing pick vs consensus could flag them.
- **Data:** new. We'd need a source of historical consensus rankings,
  2010 onward, that we're allowed to use. I don't know of one yet. This
  starts with a search, and we only go ahead if the terms allow it.
- **Effort:** medium to large, and it depends on what exists.

### G. International prospects
- **What it adds:** every step so far covers college players only (535 of
  660 picks). Jokić came from Serbia, so international players are where
  some of the biggest steals live.
- **Data:** new and hard. Stats from Europe and other leagues aren't
  available from our current sources, and Basketball-Reference's terms
  rule it out.
- **Effort:** large, and uncertain. Last in the order.

### Also on the list (not about pre-draft mispricing)
- **H. NBA defensive tracking** (on/off, matchup defense, hustle stats):
  improves the early score and the steal watch for defensive wings, the
  Harrison Barnes-type role players from the original goal. Medium effort,
  laptop downloads.
- **I. Streamlit app** (roadmap step 6): one place to browse the board,
  the steal watch and each player's comps. Medium effort. It doesn't
  change any results, but it makes them easy to use and show.

## Recommended order
1. **A + B together:** the same model and data, and the biggest chance of
   a real "yes." About one session.
2. **C:** more and newer training data for whatever A finds.
3. **D, then E:** new inputs, tested one at a time.
4. **I (Streamlit):** once there's a mispricing score worth looking at.
5. **F:** only if a usable consensus-board source turns up.
6. **H, then G.**

At the end of steps 1-3 we'll know whether anything known before the
draft flags mispriced players. If nothing passes, that's a real finding
too: the draft is efficient with public stats, and the edge is in the
first two NBA seasons (step 15).
