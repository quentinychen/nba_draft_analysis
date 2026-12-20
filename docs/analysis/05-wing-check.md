# Wing check: does the wing model hold up on new wings?

The mispricing work ([04-mispricing-results.md](04-mispricing-results.md))
found one thing that beat the draft: for college wings (6-6 to 6-8), a
model that likes **low 3-point rate, good assist-to-turnover, good FT%
and good defensive BPM** picked out the wings who beat their draft slot,
trained on one half of 2010-2020 and tested on the other.

But it was one pass out of ten experiments, so luck was possible. Quentin
approved the next step on 2026-12-20: test it on wings it has never seen
(the 2021-2024 drafts), then put wing flags on the 2026-27 prospect board.

Run it (any computer with the saved files, about 30 seconds):

```powershell
python scripts\wing_check.py
```

It prints the report, saves it to `data\wing_check_report.txt`, and writes
the board's wings to `data\wing_board.csv`. `scripts\prospect_board.py`
now also adds `wing_score` and `wing_flag` columns to
`data\prospect_board.csv`.

## The problem, and how the check gets around it (D66)

The model was trained to predict **years 3-6** after the draft. The 2021
class has only just reached year 5 and the 2024 class has played two
seasons, so we can't grade them on that yet.

What we *can* grade is the first two seasons. Since analysis 1, the early
score (PIE, minutes, TS%, plus-minus, FT%; minutes adjusted for team
quality in step 15) is the best early sign of years 3-6 (+0.5). So the
check uses the **early version of beat-the-slot**:

> early beat-the-slot = his early score as a percentile of the 2010-2020
> picks (0 if he never reached 500 minutes in two seasons) minus what
> picks within 2 slots of his usually reached

That's a noisier target, so a good model will look weaker on it. To know
what "working" looks like, the check also runs a **benchmark**: the same
model on the 2010-2020 wings, same early target, each half scored by the
model trained on the other half.

The pass line was set before looking: **beyond the pick +0.10 or more**
on the 2021-2024 wings, the same line as D65.

## Result: not confirmed

| | wings | beyond the pick | top 10% vs slot | top quarter vs all wings |
|---|---|---|---|---|
| Benchmark: 2010-15 → tested on 2016-20 | 81 | **+0.21** | +25.1 | +6.2 |
| Benchmark: 2016-20 → tested on 2010-15 | 97 | **+0.17** | +7.9 | +7.5 |
| **New wings 2021-24, model with pick** | 74 | +0.05 | -10.4 | +1.9 |
| **New wings 2021-24, model without pick** | 74 | +0.08 | +4.3 | +1.9 |

On old wings the model reaches about +0.2 on this target. On new wings it
gets +0.05 to +0.08, under the +0.10 line. **The wing model does not pass
on new players.**

(The last column compares the model's top quarter with all wings in the
same group. That removes any drift between eras: on average, recent picks
score a bit higher against the 2010-2020 yardstick.)

### How sure is that?
Not very, in either direction. With 74 wings, resampling the players
shows the "beyond the pick" number could be anywhere from **-0.11 to
+0.26** by luck alone (90% range). One class at a time it swings wildly:
2021 +0.64, 2022 -0.48, 2023 -0.12, 2024 +0.03 (13 to 27 wings each). So
the check doesn't prove the model is wrong. It means **we have no new
evidence that it's right**, and the one result we had stays a maybe.

### Comparison: guards and bigs
The guard and big models failed step E. On new players the guard model is
negative again (-0.12) and the big model is +0.16/+0.17. The big model
didn't pass step E, so that's most likely noise of the same size we're
seeing here: a reminder that 50-75 players can't settle anything.

### A clue (found after the test, so it isn't a pass)
- A quarter of these wings (26%) never reached 500 NBA minutes in two
  seasons. A third (33%) of the model's top quarter didn't, mostly
  second-rounders the model liked (Jordan Miller #48, Anton Watson #54,
  RaiQuan Gray #59, Kevin McCullar #56). Those count as the bottom.
- **Among the 55 wings who did play, the model's score is +0.20 beyond
  the pick**, right in line with the benchmark.

So the model may still rank wings who get a chance well, but its love of
late second-round wings mostly hasn't turned into minutes. That could be
because those players never get a chance on two-way deals, or because the
model really is wrong about them. The data can't tell yet.

### Hits and misses
Liked and played well early: **Herbert Jones** (#35, +64 vs slot),
**Jaime Jaquez Jr.** (#18, +52), **Jaylon Tyson** (#20, +46), **Isaiah
Livers** (#42, +39), Stephon Castle (#4, +30).
Liked and didn't: **Cody Williams** (#10, -50), Dalen Terry (#18, -16), and
the second-rounders above.

### Why it might have faded: the 3-point weight
The model's biggest weight is *against* college 3-point rate. In 2010-2020
that found wings who could do more than shoot. But the NBA has kept moving
toward wings who must shoot, and college wings take more threes than they
used to (drafted wings: 29% of their shots in 2010-14, 37% in 2021-24). A rule that says "fewer threes is better" may simply be
aging. This is a guess, not something we've tested.

## The 2026-27 board: wing flags (D67)

The board model is the same wing model **without the pick** (prospects
haven't been drafted). Each wing's **wing score** is where he'd rank among
the 2010-2020 drafted wings' scores (0-100). **FLAG** = 90 or more, the
top 10%, as in the original test.

Only wings in the **top 100 of step 10's prospect score** are shown,
because flags on players nobody will draft aren't useful. The season is
about a month old (10-13 games), so these numbers will move.

Flagged (board rank, prospect score, wing score):

| rank | player | team | class | prospect | wing | why the model likes him |
|---|---|---|---|---|---|---|
| 19 | Brandon Benjamin | Boston College | So | 91 | 98 | defends (DBPM 7.1), almost no threes |
| 38 | Shelton Henderson | Miami FL | So | 81 | 98 | passes (1.87 A/TO), defends |
| 27 | Tae Simmons | San Diego St. | So | 88 | 96 | almost no threes, defends |
| 13 | Saliou Niang | LSU | Fr | 94 | 95 | defends (6.3), 85% FT |
| 10 | Jordan Scott | Michigan St. | So | 94 | 94 | defends (7.2), passes |

Just under the line: Nasir Meyer (85), Iyran Francis Jr. (84), Pryce
Sandfort (82), Davis Fogle (81). Lowest-rated highly ranked wings:
Colben Landrew (#12 on the board, wing score 37) and Tyran Stokes (#15, 34).

**How to read these:** the wing model didn't pass on new players, so a
flag is a "look closer", not a call. Watch out for wings it likes for
taking almost no threes (Benjamin 0%, Simmons 3%): that's exactly the
part of the model that may be aging.

## What this means for the project
- Nothing pre-draft has yet beaten the draft order on new players. The
  wing model was the best candidate and it's now "unconfirmed."
- The early-NBA score (step 9/15) is still the one thing that holds up on
  new players (+0.53).
- The fairest re-test comes as the 2021-2022 classes finish year 6
  (after 2026-27 and 2027-28): then the model can be graded on what it was
  trained for. Re-run `scripts\wing_check.py` each summer.

## Files
- `src/nba_draft/wing_check.py`: the check, benchmark, luck range and board scoring
- `src/nba_draft/wing_check_report.py`: the text report
- `scripts/wing_check.py`: runs it all
- `scripts/prospect_board.py`: adds `wing_score` / `wing_flag` to the board CSV
- `tests/test_wing_check.py`: offline tests with made-up players
