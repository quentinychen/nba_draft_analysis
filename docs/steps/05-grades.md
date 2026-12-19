# Step 5: Per-pick baselines and grades

**Goal:** work out what a given pick usually produces on his rookie deal,
then grade every 2010-2020 pick against it on three things:

1. **Production:** did he produce more than players taken around him?
2. **Market:** did the league pay him more next than players taken around him?
3. **Value:** how much production did his team get per dollar of his rookie deal?

Nothing is downloaded in this step. It only reads the tables steps 3 and 4
built, so it runs in a few seconds anywhere.

## How a player is graded, in plain words

### 1. Who he's compared with (D32)
Everyone drafted within about 2 slots of him, in all 11 drafts. A #12 pick
is compared with every #10, #11, #12, #13 and #14 from 2010 to 2020: about
55 players, minus himself. Near the top and bottom the band slides inward
instead of shrinking: #1 and #2 are compared with picks 1-5, #60 with 56-60.

Why not just the other #12 picks? There are only 11 of them, so one star or
one bust would swing everything.

### 2. A production score, 0-100 (D33, D34)
Three numbers from step 4, all over the seasons of his rookie deal:

| part | weight | what it asks | why |
|---|---|---|---|
| minutes per season | 40% | did he play? | coaches only play guys who help; a pick who never plays gives nothing |
| PIE | 40% | how good was he when on the floor? | the NBA's all-in-one number, built from the whole box score |
| true shooting % | 20% | did he score efficiently? | weighted less: it barely differs between high and low picks |

- **Per season, not total minutes:** second-round deals are often 2-3
  seasons, first-round deals 4. Totals would punish the shorter deal.
- **PIE and TS% need 500+ minutes.** Under that they count as 0: on the
  rookie deal he didn't produce, whatever the reason.
- Each part is turned into "the share of all 660 picks he's above" (0 to 1)
  so the three can be added, then weighted. Best at everything → 100.
  Never played → 0.

This score is the same scale for every pick: a 70 is a 70 at #1 or #50.

### 3. Grades: the share of his band he beat (D35)
For production, market and value alike: **what % of the players drafted
around him did he do better than?** Ties count half (so two players who
never played don't "beat" each other).

| % of band beaten | grade |
|---|---|
| 80 or more | A |
| 60-80 | B |
| 40-60 | C |
| 20-40 | D |
| under 20 | F |

**Market** uses step 3's verdict as a ladder:
out of the league / never paid < minimum < rotation < starter < max.
A rotation deal at #45 grades very well; the same deal at #3 grades poorly.
The 8 players whose next deal we can't judge yet (6 `played_pay_unknown`,
2 `too_early`) get no market grade.

One quirk to know: a #1 pick who gets a max ties with most of his band, so
his market grade is about a B. At the very top the best you can do on the
market is meet expectations.

### 4. Production per dollar (D36)
- **Production** = impact minutes = minutes x PIE / 0.10. A league-average
  player (PIE .10) earns 1 per minute, a PIE .15 player 1.5. (0 under 500
  minutes.)
- **Cost** = his rookie pay as a % of the salary cap, added up over the
  same seasons. Cap share, not dollars, because the cap more than doubled
  between 2011 and 2024. Nobody counts as costing less than 1% of the cap
  a season (about a minimum salary), so a two-way contract can't make a
  few hundred minutes look like the deal of the decade.
- **Value** = impact minutes per 1% of cap. Graded against the band like
  the others. Never-paid players have no cost, so no value grade.

### 5. When the market and production disagree (D37)
If his production and market grades are 40+ points apart, he's flagged:
- `paid_less_than_produced`: production well above the market's verdict
  (and a production score of 50+, so it's real production);
- `paid_more_than_produced`: the market paid well above his production
  (and at least a rotation deal);
- otherwise `agrees`.

## What was built, in order

1. **Two new tables in `sql/schema.sql`** (details in [schema.md](../schema.md)):
   `pick_baselines` (what each pick slot usually produces) and
   `rookie_grades` (every pick's scores and grades).
2. **Settings in `config.py`**: band width, the 500-minute rule, the
   weights, the market ladder, the grade cutoffs and the flag rules. Every
   number in this doc lives there, so it can be changed in one place.
3. **`src/nba_draft/grades.py`**: gather → production score → market and
   value → grade against the band → baselines → save.
4. **`src/nba_draft/grade_checks.py`**: five checks and a first-look summary.
5. **`scripts/grade_rookies.py`**: the one command you run.
6. **`tests/test_grades.py`**: 17 offline tests with made-up players, one
   per rule above.

## How to run it (Windows, PowerShell or the VS Code terminal)
From the repo folder, after steps 2-4:
```powershell
git checkout main
git pull                                   # get the step 5 code
.\.venv\Scripts\Activate.ps1               # prompt starts with (.venv)
pytest                                     # 57 tests should pass
python scripts\grade_rookies.py            # a few seconds; no downloads
```
The report is printed and saved to `data\grades_report.txt`. Re-run any
time (for example after adding pay to `reference/salary_additions.csv` and
re-running step 3): it rebuilds both tables from scratch.

## Results (real data, 2026-12-19)
Run on a copy of the database from Quentin's laptop. **All 5 checks PASS.**
Production grades split almost exactly into fifths (A 20%, B 19%, C 20%,
D 21%, F 20%), which is what percentiles should do.

### What a pick slot usually produces (`pick_baselines`, a few slots)
| pick | 500+ min | min/season | PIE | production | next deal rotation+ | out of league | rookie cost (% cap) | value |
|---|---|---|---|---|---|---|---|---|
| 1 | 100% | 1,725 | .098 | 72.7 | 82% | 4% | 27.3 | 246 |
| 10 | 100% | 1,563 | .089 | 66.1 | 65% | 0% | 15.5 | 368 |
| 20 | 93% | 1,026 | .083 | 52.0 | 48% | 26% | 9.2 | 320 |
| 30 | 80% | 598 | .076 | 39.9 | 37% | 44% | 5.9 | 269 |
| 40 | 69% | 456 | .082 | 30.8 | 24% | 55% | 3.2 | 293 |
| 50 | 40% | 68 | .079 | 9.5 | 9% | 72% | 2.1 | 129 |
| 60 | 20% | 7 | .078 | 4.7 | 4% | 89% | 1.3 | 0 |

(Medians of the band. PIE is among players with 500+ minutes. Value =
impact minutes per 1% of cap.)

### Production per dollar by pick range
| picks | median production | median cost (% cap) | median value | average value | % of picks with value 400+ |
|---|---|---|---|---|---|
| 1-5 | 72.7 | 27.3 | 246 | 265 | 11 |
| 6-10 | 64.8 | 17.0 | 299 | 334 | 31 |
| 11-20 | 56.8 | 11.5 | 320 | 363 | 44 |
| 21-30 | 49.9 | 7.7 | 320 | 384 | 40 |
| 31-45 | 32.1 | 4.0 | 260 | 360 | 38 |
| 46-60 | 7.4 | 4.0 | 0 | 186 | 12 |

What it shows:
- **Picks 11-30 give the most production per dollar.** They produce a bit
  less than top-10 picks but cost a half to a third as much.
- **Top-5 picks give the most production, but the least per dollar** of
  the first round: their rookie scale is 3-4 times a #20's.
- **Early second round (31-45) is boom or bust.** The median is lower than
  the late first round, but the average is about as high, because the hits
  (Jokić, Brunson, Middleton, Draymond Green) are enormous bargains.
- **Picks 46-60 mostly give nothing**: the median value is 0 because most
  never reach 500 minutes.

### Best value on the rookie deal
Nikola Jokić (#41), Isaiah Thomas (#60), Landry Fields (#39), Jordan
Clarkson (#46), Chandler Parsons (#38), Malcolm Brogdon (#36), Rudy Gobert
(#27), Khris Middleton (#39), Jalen Brunson (#33). The best first-round
values are Gobert and Pascal Siakam (both #27) and Giannis Antetokounmpo (#15).
Best value among top-3 picks: Karl-Anthony Towns, Luka Dončić, Jayson Tatum.

### Top-10 picks who produced least against their slot
Jarrett Culver (2019 #6), Anthony Bennett (2013 #1), Dante Exum (2014 #5),
Frank Ntilikina (2017 #8), Kevin Knox II (2018 #9), Jan Veselý (2011 #6).

### Where the market and production disagree
20 players were paid less than they produced, 7 more than they produced,
625 agree (8 have no market grade).
- **Paid less** includes Willie Cauley-Stein, Ed Davis, Nerlens Noel,
  Jaxson Hayes, Terrence Jones, Saddiq Bey, Jordan Crawford. Many are
  rebounding big men.
- **Paid more** includes Harrison Barnes, Iman Shumpert, Kentavious
  Caldwell-Pope, Avery Bradley, Solomon Hill. Mostly wings known for
  defense and floor spacing.

That pattern is probably about **PIE more than the market**: PIE counts
rebounds and blocks fully and has almost nothing for on-ball defense or
spacing the floor. Teams paid the wings and not the bigs. It's worth
keeping in mind when reading PIE-based grades, and it's a good question for
the "what makes players good" part of the project.

## Known limits
- **PIE is box-score only.** It likes rebounders and shot-blockers and
  misses perimeter defense (see above).
- **Market grades for top picks top out around B** (D35).
- **Bands mix eras.** A #12 in 2011 and a #12 in 2020 are in the same
  group; the league's style changed in between.
- **Out of the league isn't always failure:** some (Joffrey Lauvergne)
  went back to Europe for good money. The salary data only covers the NBA.
- **8 players have no market grade** until their pay is known.
