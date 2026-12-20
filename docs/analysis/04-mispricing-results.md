# Mispricing plan, steps A-E: results

The plan ([03-mispricing-plan.md](03-mispricing-plan.md)) asked one question:
**using only what's known before the draft, can we tell which players will
beat (or miss) their draft slot?** Quentin approved steps A-E on 2026-12-19.

Run it (any computer, seconds; on the laptop step C also uses the 2021-2024 picks):

```powershell
python scripts\mispricing.py
```

## The target (D64)
For each pick, **beat_slot** = his NBA outcome percentile (impact, years
3-6) minus the average outcome of every 2010-2020 pick within 2 slots of
his, leaving him out. +0.20 means he finished 20 percentile points above
what his slot usually gives. This is what "the draft got him wrong" means
in numbers.

The inputs are everything we've found so far: step 10's 17 college numbers,
college games played (step 14), rim rate and free-throw rate (step 11),
and the pick itself (allowed now, because the question is "who beats his
own slot").

## The test (D65)
Train on the 2010-15 drafts and test on 2016-20, then the other way round.
A step **passes** if, in both directions:
- **beyond the pick** is +0.10 or more (Spearman with NBA impact after
  removing the pick's effect; step 10's model got about 0), or
- **the flag test:** the 10% we rate highest beat their slot by 10+
  percentile points (or the lowest 10% missed it by 10+).

## Results (2010-2020, 531 college picks)

| step | beyond pick (tested 16-20 / 10-15) | top 10% vs slot | bottom 10% vs slot | verdict |
|---|---|---|---|---|
| A all college picks | +0.05 / +0.05 | +0.1 / +4.8 | -0.0 / -1.9 | no |
| B first round | +0.00 / -0.01 | +0.5 / +0.4 | -3.8 / +6.9 | no |
| B second round | +0.07 / +0.07 | +7.0 / -1.0 | +1.4 / -10.6 | no |
| C trained on early-NBA target | +0.06 / +0.05 | +3.4 / +2.3 | +4.0 / -5.6 | no (laptop run adds 2021-24) |
| D + college improvement | +0.07 / +0.02 | +3.4 / +7.8 | +3.9 / +0.8 | no |
| E guards (6-5 and under) | -0.12 / -0.17 | +5.1 / -6.2 | +1.5 / -0.6 | no (worse than nothing) |
| **E wings (6-6 to 6-8)** | **+0.25 / +0.18** | **+14.2 / +10.2** | +2.4 / +4.7 | **passes** |
| E bigs (6-9 and up) | +0.07 / +0.11 | +7.0 / +1.3 | -8.1 / -5.0 | no |

### What failed, in plain words
- **A:** aiming the model straight at "beats his slot" instead of "is good"
  helps only a little (+0.05 in both halves, under the +0.10 line).
- **B:** the second round isn't the easy win we hoped. The flags worked in
  one half each, never both.
- **C:** training on the first-two-seasons version of the target, with
  only 2010-2020, is no better. Its real test is adding the 2021-2024
  picks, which needs the laptop.
- **D:** how much a player improved between college seasons doesn't help.
  No single change holds up in both halves (FT% change -0.05/-0.16, 3-point
  % change -0.08/+0.17: noise).
- **E guards:** the guard model does *worse* than nothing, so we've found
  nothing for guards.

### What passed: wings
For **6-6 to 6-8 college players**, a model trained on one half of the
drafts found the wings who beat their slot in the other half:
+0.25 and +0.18 beyond the pick, and its top 10% beat their slot by 14 and
10 percentile points.

**What it leans on** (weights per standard deviation, all 2010-2020 wings):

| number | weight | in plain words |
|---|---|---|
| 3-point rate | -0.054 | wings who *didn't* live behind the arc |
| assist/turnover | +0.032 | wings who passed well and kept the ball |
| FT% | +0.029 | made their free throws (step 11's hint) |
| defensive BPM | +0.023 | defended |
| defensive rebound % | -0.021 | |
| FT rate | -0.017 | |

So the wing that beats his slot is **a two-way, passing wing who can
shoot free throws but wasn't a pure 3-point specialist in college.** The
draft seems to pay for college 3-point volume in wings and underpay for
passing, defense and touch. That's close to the Harrison Barnes-type
role player from Quentin's original goal.

**Out-of-sample flags** (each scored by the model trained on the other
half): Spencer Dinwiddie (#38: slot usually 40th percentile, he reached
87), Caris LeVert (#20: 59 to 77), Brandon Clarke (#21: 60 to 70), Grant
Williams (#22: 57 to 68), Xavier Tillman (#35: 40 to 54). Misses: Jon
Diebler (#51: 29 to 14), Justin Anderson (#21: 60 to 45).

### How much to trust it
- **For:** it passes both tests in both directions, on drafts the model
  never saw. It holds across ridge penalties from 5 to 400 (beyond pick
  +0.21 to +0.27 and +0.13 to +0.20) and without the pick as an input
  (+0.25 / +0.18). The size groups were fixed in step 11 (D59) before this
  test, not picked to make wings look good.
- **Against:** 178 wings (about 90 per half), and we tried 10 experiments,
  so one passing by luck is possible. Moving the wing range to 6-6 to 6-9
  keeps one half (+0.21) but drops the other to +0.06. That's the shakiest
  part.
- **The real test is new players.** The 2021-2024 wings haven't reached
  years 3-6, but their early-NBA scores (step 15) can show whether the
  wing flags hold.

## Next
**Update 2026-12-20:** the laptop run of step C is done (adding 178 picks
from 2021-2025 doesn't make it pass: +0.08/+0.06), and the wing check is
in [05-wing-check.md](05-wing-check.md): the wing model did **not** pass
on the 2021-2024 wings.

1. **Laptop run** of `scripts\mispricing.py`: step C with the 2021-2024 picks.
2. **Wing check on new players:** score the 2021-2024 college wings with
   this model and compare with their team-adjusted early score. Then add
   the wing flags to the prospect board (step 10) for the 2026-27 wings.
3. Then the rest of the plan: Streamlit, consensus boards, defense
   tracking, international.
