# Step 10: Pre-draft prospect score and best-player-available board

**Goal (Quentin, 2026-12-19):** find the best player coming out of college
*before* the draft, so a team could pick the best player available. So
this step only uses what is known before the draft: no NBA numbers, and
not the draft pick itself (a prospect doesn't have one yet).

Run it (laptop, from the repo root, virtual environment active, after steps 2-5 and 8):

```powershell
python scripts\prospect_board.py            # download what's missing, then build
python scripts\prospect_board.py --offline  # use saved files only
```

It prints a report (saved to `data\prospect_report.txt`) and writes every
current college regular with his score to `data\prospect_board.csv`.

## What it does, step by step

1. **Gets recent college seasons (D56).** The GitHub copy of Torvik's data
   from step 8 stops at 2022-23. Seasons 2024 to 2027 (2027 = the 2026-27
   season, still being played) come straight from barttorvik.com's CSV
   export, one small file per season, saved in `data\raw\college_live\`.
   The current season is downloaded again on every run because it changes
   every night. The export has no header row, so the column order is
   written out in `src/nba_draft/torvik_live.py`; if Torvik ever moves his
   columns, simple checks (season matches, FT% between 0 and 1, true
   shooting looks like a percentage) stop the run with a message.
2. **Adds them to `college_player_seasons`.** Same columns and units as step
   8. Where both sources have a season, step 8's copy wins, so step 8's
   results don't change.
3. **Fits the prospect model (D57).** Training set: the 531 college picks
   of 2010-2020, each with his final college season and how his NBA career
   went in years 3-6. The model is a *ridge regression*: a weighted sum of
   17 college numbers (class, recruiting score, height, conference, minutes,
   usage, BPM and its offense/defense halves, true shooting, FT%, 3-point
   rate, assist/turnover, steals, blocks, rebounding). "Ridge" pulls every
   weight toward zero so one lucky number can't dominate. Every number is
   turned into a z-score first (how many standard deviations above or below
   average), so the weights can be compared.
4. **Tests it honestly.** Fit on the 2010-15 drafts, score the 2016-20
   drafts it has never seen, then the other way round. Compare three ways
   of ordering each class: our score, the real draft order (what 30 NBA
   front offices decided), and a blend of the two.
5. **Checks it on 2021-2026 draftees** (never in the training set): does
   their college score line up with their NBA minutes so far?
6. **Builds the board (D58):** every college regular this season (played
   40%+ of his team's minutes, 5+ games), scored 0-100 (where his predicted
   outcome would rank among the 2010-2020 picks), with the three past picks
   whose final college season looked most alike.

## What we found with the 2010-2020 picks

What the model leans on (per standard deviation):

| number | weight | in plain words |
|---|---|---|
| class year | **-0.11** | by far the biggest: younger is better |
| BPM | +0.04 | good all-round college production |
| defensive BPM | +0.04 | |
| height | +0.03 | |
| offensive BPM | +0.02 | |
| everything else | under 0.025 | |

The honest test:

| | trained 2010-15, tested 2016-20 | trained 2016-20, tested 2010-15 |
|---|---|---|
| our score alone | +0.36 | +0.42 |
| real draft order | **+0.60** | **+0.64** |
| blend of the two | +0.53 | +0.59 |
| our score, after removing the pick's effect | -0.03 | +0.07 |

(Spearman correlation with NBA impact in years 3-6.) The top 5 college
players per class by our score ended up around the 66th-72nd percentile of
outcomes; the real top 5 picks ended up around the 81st-83rd.

**What this means:** a model built only on college box-score numbers
ranks prospects sensibly (young, productive, tall), but it **does not beat
NBA teams' own order, and it knows nothing they didn't**. Teams already
see these numbers, plus film, interviews and medicals. That matches steps
7 and 8: pre-draft numbers are priced into the pick. The ridge penalty
barely changes this (tried 5 to 400).

The bust benchmarks agree: Okafor scored 98 and Wiseman 100 on college
numbers, and Bennett 85. College stats alone would have taken all three
high. What flagged Bennett was his first two NBA seasons (step 9).

## So what is the board for?

- **A first sort of thousands of college players** into a short list,
  with comps, before anyone has a pick number. It's a stats-only scout,
  not a replacement for the draft order.
- **A baseline for the next steps.** Shot profile, age at draft, injuries
  and team context are each tested by one question: *does adding it make
  the honest test beat the real draft order, or make the "after removing
  the pick" number clearly positive?* If not, it isn't a pre-draft edge.

## Real results (laptop run, 2026-12-19)

**Downloads.** The current season (2027 = 2026-27) downloaded. 2024, 2025
and 2026 were refused with "HTTP 405 Not Allowed": barttorvik.com sits
behind a "human verification" check (Amazon's web firewall) that stops
scripts. It isn't a bug in our code, and we don't try to get around it.
Quentin saved the three seasons by hand, then ran `--offline`. In total that
loaded 95,904 college player-seasons, 2008-2027. To do it again:

1. Open `https://barttorvik.com/getadvstats.php?year=2024&csv=1` in your
   browser (it can show you the human check; the script can't pass it).
2. Save the page (Ctrl+S) as `data\raw\college_live\torvik_2024.csv`.
   Do the same for 2025 and 2026.
3. Run `python scripts\prospect_board.py --offline`.

**The model and the honest test** came out exactly as in the cloud run
above (they only use 2010-2020).

**Players drafted 2021 onward (never seen by the model):** 224 college
picks. College score against NBA minutes per season so far: **+0.32**;
real pick **+0.55**; score after removing the pick **+0.02**. Same story
as 2010-2020: it ranks players sensibly, but it has no edge over the teams.

Our top 8 college picks per recent class, by score (real pick in brackets):

| 2024 | 2025 | 2026 |
|---|---|---|
| Clingan 100 (#7) | Flagg 100 (#1) | Boozer 100 (#3) |
| Filipowski 98 (#32) | Maluach 98 (#10) | Wagler 100 (#5) |
| Sheppard 96 (#3) | Edgecombe 97 (#3) | **Allen Graves 100 (#19)** |
| Edey 95 (#9) | Knueppel 97 (#4) | Caleb Wilson 100 (#4) |
| Ryan Dunn 85 (#28) | Murray-Boyles 97 (#9) | Mara 98 (#12) |
| Mogbo 84 (#31) | Queen 94 (#13) | Flemings 98 (#8) |
| Furphy 84 (#35) | **Asa Newell 94 (#23)** | Burries 98 (#10) |
| Castle 81 (#4) | Harper 92 (#2) | Steinbach 97 (#14) |

Mostly the same names the teams took early. The ones the stats liked much
more than the teams did (**bold**, plus 2024's Filipowski, Dunn, Mogbo and
Furphy) are the model's "steal" calls. Step 9's early-NBA numbers are the
check on them: Knueppel (step 9 early score 96) already backs up his
college score.

One fix came out of the first run. Before the 2024-2026 seasons were
saved, those draftees were matched to an *older* college season (for
example Kalkbrenner and Karaban to 2023). The script now only scores a
draft class once its final college season is loaded.

**The board (2026-27 season, about a month in, 2,267 regulars).** The
top 10:

| | player | school | class | score | college BPM | comps (pick, outcome percentile) |
|---|---|---|---|---|---|---|
| 1 | Luigi Suigo | Villanova | Fr | 100 | +12.1 | Embiid, Towns, Onuaku |
| 2 | Quentin Coleman | Illinois | Fr | 100 | +13.6 | J. Adams, Oladipo, Haliburton |
| 3 | Ethan Brown | Illinois | Fr | 99 | +12.0 | Haliburton, Diebler, Bridges |
| 4 | Adonis Ratliff | USC | Fr | 98 | +10.5 | Jaren Jackson Jr., Isaac, Okeke |
| 5 | Malachi Moreno | Kentucky | So | 98 | +12.1 | Okongwu, Carter Jr., Towns |
| 6 | Joe Philon III | UCLA | Fr | 98 | +10.1 | Noel, Okeke, Cauley-Stein |
| 7 | Caleb Holt | Arizona | Fr | 98 | +9.9 | J. Adams, Caldwell-Pope, X. Henry |
| 8 | Michael Ruzic | LSU | Fr | 97 | +10.0 | J. Hayes, Fernando, Carter Jr. |
| 9 | Toni Bryant | Missouri | Fr | 96 | +10.3 | J. Hayes, Jackson Jr., D.J. Wilson |
| 10 | Jordan Scott | Michigan St. | So | 95 | +11.8 | Okeke, Vassell, Tillman |

How to read it:
- **Early-season numbers are noisy.** About ten games in, a few big
  nights move BPM a lot. The board will settle by February.
- **It leans to young bigs.** Being young and productive is what the model
  rewards most, and freshman bigs with blocks and rebounds post big BPMs.
  Step 11 found nothing in shot profile to correct for that.
- **Comps mix hits and misses** (Embiid next to Onuaku) on purpose: they
  show how wide the range of outcomes is for a college profile, which is
  the honest message of this whole step.
- **Players with no recruiting score** (Habhab, Gwath, Benjamin) are
  under-the-radar names the stats like. That's the kind of player a
  stats-only first sort is good for flagging.

## Files
- `src/nba_draft/torvik_live.py`: download and read barttorvik.com seasons
- `src/nba_draft/prospects.py`: model, honest test, board, recent draftees
- `src/nba_draft/prospects_report.py`: the printed report
- `scripts/prospect_board.py`: runs it all
- `tests/test_prospects.py`: offline tests on made-up data
