# Step 12: Age at the draft

**Question:** is a prospect's exact age a better pre-draft signal than his
college class? Step 10's model leans hardest on class year (freshmen do
best), but class is a rough stand-in for age: a 19-year-old sophomore and
a 21-year-old freshman both exist.

Run it on the laptop (stats.nba.com ignores cloud servers), after steps 2-5 and 8:

```powershell
python scripts\age_at_draft.py             # ~535 calls the first time, 15-20 minutes
python scripts\age_at_draft.py --offline   # report from saved birthdates only
```

Each birthdate is saved as it arrives (`data\raw\birthdates.csv`), so if
the run stops, just start it again.

For a few picks who never played in the NBA, stats.nba.com answers
without a player table (nba_api shows `KeyError: 'resultSet'`). That
happens every time for those players, so it's saved as "no birthdate"
instead of being retried.

## How it works
1. **Birthdates** for every 2010-2020 college pick from stats.nba.com
   (`CommonPlayerInfo`, one call per player).
2. **Age at the draft** = years from birthdate to June 25 of the draft
   year (D60). Drafts are held in the last week of June, so this is
   within a few days.
3. **"Young for his class"** = his age minus the average age of picks in
   the same class (freshman, sophomore...). Negative = younger than usual.
4. **Tests:** Spearman with NBA impact in years 3-6, raw and after
   removing the pick's effect, in each half of the drafts (D46). Then step
   10's honest test three ways: with class year (as built), with exact
   age instead, and with both.

## Stand-in results (before the real birthdates)
Until the laptop run, the cloud can only use the rough age from analysis 1
(age in his first NBA season, about half a year off, and missing for the
28 picks who never played, who are mostly second-rounders who washed out).
With that:

| | 2010-15 raw | after pick | 2016-20 raw | after pick |
|---|---|---|---|---|
| age at draft | -0.40 | -0.11 | -0.31 | -0.01 |
| young for his class | -0.06 | -0.13 | -0.00 | -0.05 |
| class year | -0.36 | +0.00 | -0.29 | +0.02 |

- **Younger is much better, but teams know it.** The raw correlation is
  strong (-0.3 to -0.4) and mostly disappears once the pick is removed.
- **Exact age is a slightly better input than class.** Swapping class for
  age in step 10's model lifts the honest test a little (+0.34 to +0.36
  and +0.39 to +0.42) and the "beyond the pick" number to +0.14 in one
  half. "Young for his class" points the right way in both halves but
  only passes 0.10 in one.

The real birthdates will settle whether age passes the consistency rule.

## Real results (laptop run, 2026-12-19)

Birthdates found for 507 of 531 college picks (the rest are mostly picks
who never played in the NBA). Average age at the draft: freshmen 19.6,
sophomores 20.7, juniors 21.7, seniors 22.7. Youngest: Talen Horton-Tucker
18.6, Devin Booker 18.7, Ike Anigbogu 18.7, Michael Kidd-Gilchrist 18.7,
Aaron Gordon 18.8.

| | 2010-15 raw | after pick | 2016-20 raw | after pick |
|---|---|---|---|---|
| exact age | -0.41 | -0.11 | -0.30 | +0.02 |
| young for his class | -0.25 | -0.20 | -0.09 | -0.01 |
| class year | -0.36 | +0.00 | -0.29 | +0.02 |

Step 10's honest test (players with a known age):

| model | tested 2016-20 | tested 2010-15 |
|---|---|---|
| class year (step 10) | +0.33, beyond pick -0.04 | +0.40, beyond pick +0.07 |
| exact age instead | +0.35, beyond pick -0.03 | +0.43, beyond pick +0.14 |
| both | +0.35, beyond pick -0.04 | +0.43, beyond pick +0.12 |

**What this means:**
- **Younger is much better, and teams know it.** Raw, age is one of the
  strongest pre-draft numbers we've seen (-0.30 to -0.41). After the pick
  it mostly disappears, and it doesn't pass the consistency rule.
- **"Young for his class" mattered in the 2010-15 drafts (-0.20) but not
  in 2016-20 (-0.01).** One reading: teams caught on. Through the
  mid-2010s, a 19-year-old sophomore looked like any other sophomore;
  since then front offices have leaned hard on age, so the edge is gone.
  This is a guess, not something this data can prove.
- **Exact age is a slightly better model input than class** (about +0.02
  to +0.03 in the honest test). That's small, and current prospects don't
  have NBA birthdates, so the board keeps class year. If a source of
  prospect birthdates turns up, swap it in.

## A limit for the board
Current college players don't have NBA birthdates yet, so the board
(step 10) keeps class year. If age wins here, a source of prospect
birthdates is the next thing to find.

## Files
- `src/nba_draft/age.py`: download, age at draft, tests, report
- `scripts/age_at_draft.py`: runs it
- `tests/test_age.py`: offline tests with a fake downloader
