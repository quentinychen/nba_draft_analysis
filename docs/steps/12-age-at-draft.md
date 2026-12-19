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

## Real results (laptop run)

_To be filled in after the laptop run._

## A limit for the board
Current college players don't have NBA birthdates yet, so the board
(step 10) keeps class year. If age wins here, a source of prospect
birthdates is the next thing to find.

## Files
- `src/nba_draft/age.py`: download, age at draft, tests, report
- `scripts/age_at_draft.py`: runs it
- `tests/test_age.py`: offline tests with a fake downloader
