# Step 2: Load the 2010-2020 draft classes

**Goal:** get every pick from the 2010 to 2020 drafts (11 drafts, about 660
picks) into the database, and check the data is complete and clean before
anything else is built on top of it.

## What was built, in order

1. **Settings in `src/nba_draft/config.py`**: the pause between downloads
   (3 s), how many tries per year (4), the expected picks per draft (60),
   and `RAW_DIR` (`data/raw/`) for CSV copies.
2. **Polite, restartable downloading in `src/nba_draft/fetch_draft.py`**:
   - `fetch_with_retries()` tries a download up to 4 times, waiting 5s, 10s,
     then 20s between tries.
   - `fetch_and_save_years()` (from step 1, now upgraded) pauses between
     years, skips years already in the database, saves a CSV copy, and keeps
     going if one year fails, listing failures at the end.
3. **Data checks in `src/nba_draft/checks.py`**: six checks plus a
   first-look summary (see below).
4. **`scripts/load_draft_classes.py`**: the one command you run. Downloads,
   saves, checks, prints the report and saves it to `data/draft_report.txt`.
5. **`scripts/check_draft_data.py`**: re-runs the checks and summary
   without downloading anything.
6. **`tests/test_load_and_checks.py`**: 10 offline tests using a fake
   60-pick draft and a fake clock (no internet, under a second).

## The data checks, and why each one matters

| Check | Why it matters later |
|---|---|
| Every year 2010-2020 is loaded | A missing year would quietly shrink every per-pick average. |
| Each draft has 60 picks | Fewer usually means a **forfeited pick** (a league punishment). Real, but worth confirming. |
| Pick numbers have no gaps; rounds are 1 or 2 | Per-pick baselines (step 5) compare each player to others at the same pick number. |
| Every pick has a player ID and a name | The ID is how salaries and stats get joined on. No ID means the player drops out of everything. |
| No player is listed at two picks | Someone counted twice would skew averages. |
| Every pick has a team | Needed for any "which teams draft well" question. |

Each prints **PASS** or **LOOK**. LOOK means "go and check", not "broken"
(decision D15).

## The first-look summary
- picks per year, split by round
- where picks came from (college vs international club, etc.), overall and by year
- the schools and clubs with the most picks
- the teams that made the most picks
- each year's No. 1 pick, to eyeball that names look right

## How to run it (Windows, PowerShell or the VS Code terminal)
From the repo folder:
```powershell
git pull                                   # get the step 2 code
.\.venv\Scripts\Activate.ps1               # prompt starts with (.venv)
pytest                                     # 12 tests should pass
python scripts\load_draft_classes.py       # about a minute
```
If some years fail (the site can be moody), run the same command again a
few minutes later: years already saved are skipped. Then look at the report
in the terminal, or open `data\draft_report.txt`, and `data\raw\draft_2015.csv`
in Excel if you're curious.

## Results
- Offline: 12 tests pass (2 from step 1, 10 new). A dry run with fake data
  loaded 660 picks, and a second run skipped every year as expected.
- **Real data (Quentin's laptop, 2026-12-18): 660 picks, all six checks PASS.**
  Every draft from 2010 to 2020 has exactly 60 picks (30 per round), so no
  forfeited picks in this window.
- Every No. 1 pick matches reality: Wall, Irving, Davis, Bennett, Wiggins,
  Towns, Simmons, Fultz, Ayton, Williamson, Edwards.

### What the first look shows
- **Where picks came from:** 535 college (81%), 118 international or other
  club (18%), 5 high school or prep school, 2 blank. The international
  share swings between 12% and 25% a year.
- **Schools:** Kentucky (41 picks) is far ahead of Duke (27) and Kansas (18).
- **Teams:** Philadelphia made 46 picks in 11 years, the most by a distance
  (the "Process" years of stockpiling picks), then Boston (35).

### Things to remember for later steps
- **Two picks have a blank source** (one in 2016, one in 2018). Not a problem
  now; the summary labels them "(blank)". Worth a look if we ever group by
  college.
- **Team abbreviations are as of the draft.** 2012's No. 1 pick shows "NOH"
  (New Orleans Hornets), the team that is now the Pelicans ("NOP"). Use
  `team_id`, which doesn't change, when joining or grouping by team.
- The team is who *made* the pick on draft night. Draft-night trades mean
  that's not always where the player started their rookie deal, which
  matters for step 3.

## What's next (step 3)
Rookie salaries and second contracts. nba_api has no salary data, so we
need a second source and a way to match its player names to NBA player IDs.
