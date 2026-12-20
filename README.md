# NBA Draft Value

Which NBA draft picks give the most production per dollar on their rookie
deal, and what makes those players good?

Each rookie (draft classes 2010-2020) gets graded against the players
taken around the same pick (picks within 2 slots, in every draft) on:

1. **Market verdict**: did the league pay them? (second contract or extension, and how big)
2. **Production**: minutes, true shooting % and PIE on the rookie deal.
3. **Value**: production per 1% of the salary cap the rookie deal cost.

How each grade is worked out, in plain words: [docs/steps/05-grades.md](docs/steps/05-grades.md).

## Roadmap

| Step | What | Status |
|------|------|--------|
| 1 | Repo setup: Python, nba_api, SQLite schema, smoke test | ✅ done |
| 2 | Draft data for 2010-2020, with data-quality checks | ✅ 660 picks loaded, all checks pass ([step 2](docs/steps/02-draft-data.md)) |
| 3 | Rookie salaries + second contract / extension | ✅ built, 601 of 660 picks have salary data ([step 3](docs/steps/03-salaries.md)) |
| 4 | Production stats (box score, TS%, advanced) | ✅ 3,578 player-seasons loaded, 5 of 6 checks pass (the 6th flags 2 real stash picks) ([step 4](docs/steps/04-production.md)) |
| 5 | Per-pick baselines and grades | ✅ every pick graded on production, market and value; all 5 checks pass ([step 5](docs/steps/05-grades.md)) |
| 6 | Streamlit app | placeholder page exists |
| 7 | Draft combine measurements (height, wingspan, vertical, agility) | ✅ 460 of 660 picks measured; no measurement predicts a career once the pick is known ([step 7](docs/steps/07-combine.md)) |
| 8 | College stats from BartTorvik | ✅ 531 of 535 college picks matched; only assist-to-turnover beats the draft slot ([step 8](docs/steps/08-college.md)) |
| 9 | Steal-and-bust watch: 2021-2025 picks scored on early signals, benchmarked on Bennett, Wiseman, Okafor | ✅ score holds up on new players (+0.53); 3 bust warnings, 19 on steal watch ([step 9](docs/steps/09-watch-list.md)) |
| 10 | Pre-draft prospect score and best-player-available board (college seasons through 2026-27 from barttorvik.com) | ✅ board for 2026-27 and scores for the 2024-26 classes; college numbers alone don't beat the real draft order (+0.32 vs +0.55 on new players) ([step 10](docs/steps/10-prospect-board.md)) |
| 11 | College shot profile (3-point, rim, mid-range rates; FT rate; FG% by zone) | ✅ priced into the pick; only wing FT% holds up, as a tie-breaker ([step 11](docs/steps/11-shot-profile.md)) |
| 12 | Exact age at the draft vs college class | ✅ younger is better but priced in; exact age a slightly better input than class; 'young for his class' helped in 2010-15 only ([step 12](docs/steps/12-age-at-draft.md)) |
| 13 | Team context: drafting team's record, coaching changes, early trades | ✅ team record and coaching changes don't matter beyond the pick; bad teams give rookies more minutes (-0.33), which inflates early scores; early trades are a symptom ([step 13](docs/steps/13-team-context.md)) |
| 14 | Injuries and games missed in college | ✅ missing college games doesn't predict busts; injured picks who slid were often bargains ([step 14](docs/steps/14-games-missed.md)) |
| 15 | Steal watch with rookie minutes adjusted for team quality | ✅ adjusted minutes beat raw (+0.51/+0.57 vs +0.43/+0.47 after the pick); 8 watch players change zone, e.g. Cody Williams to bust warning, Pelle Larsson to steal watch ([step 15](docs/steps/15-team-adjusted-minutes.md)) |
| A2 | Mispricing plan A-E: who beats his draft slot? | ✅ only wings pass: two-way passing wings who weren't 3-point specialists beat their slot (+0.25/+0.18) ([results](docs/analysis/04-mispricing-results.md)) |
| A3 | Wing check: the wing model on the 2021-24 wings, and wing flags on the 2026-27 board | ✅ not confirmed: +0.05/+0.08 beyond the pick on new wings vs +0.17/+0.21 on old ones; 5 board wings flagged as "look closer" ([wing check](docs/analysis/05-wing-check.md)) |
| A1 | Analysis: which early NBA numbers predict steals and busts | ✅ PIE, minutes, TS%, plus-minus and FT% in the first 2 seasons predict seasons 3-6 better than draft position ([analysis 1](docs/analysis/01-early-signals.md)) |

## Quick start

You need Python 3.10 or newer (we use 3.13). On Windows, see the setup notes in [docs/steps/01-setup.md](docs/steps/01-setup.md).

```bash
# 1. Make a virtual environment (a private folder of packages for this project)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install the packages listed in requirements.txt
pip install -r requirements.txt

# 3. Run the offline tests (no internet needed)
pytest

# 4. Pull the 2015 draft from stats.nba.com into data/nba_draft.db (quick check)
python scripts/smoke_test_draft.py

# 5. Load every draft class 2010-2020 and run the data checks (about a minute)
python scripts/load_draft_classes.py

# 6. Re-run just the checks and summary later, without downloading
python scripts/check_draft_data.py

# 7. Step 3: salaries and the market verdict (a few seconds, works anywhere)
python scripts/load_salaries.py

# 8. Step 4: production stats from stats.nba.com (2-4 minutes, home computer only)
python scripts/load_stats.py

# 9. Step 5: baselines and grades (a few seconds, no downloads)
python scripts/grade_rookies.py

# 10. Look at it in a web page
streamlit run app/streamlit_app.py
```

## Folder layout

```
app/        Streamlit web app (step 6; a simple placeholder for now)
data/       The SQLite database, raw CSV downloads (data/raw/) and reports. Not committed to git.
docs/       Decision log, schema notes, and a write-up of each step
reference/  Small hand-made corrections that are committed (e.g. name spellings)
scripts/    Things you run by hand: the smoke test, the step 2-4 loaders, step 5 grading, checks
sql/        schema.sql: the database tables
src/nba_draft/  The project's Python code (config, database, draft, salary and stats loading, grades, data checks)
tests/      Automated tests, run with `pytest`
```

## Where to read more

- [docs/decision-log.md](docs/decision-log.md): every choice we made and why
- [docs/schema.md](docs/schema.md): what each database table holds
- [docs/steps/01-setup.md](docs/steps/01-setup.md): plain-language walkthrough of step 1
- [docs/steps/02-draft-data.md](docs/steps/02-draft-data.md): step 2, loading and checking the draft classes
- [docs/steps/03-salaries.md](docs/steps/03-salaries.md): step 3, salaries, rookie deals and the market verdict
- [docs/steps/04-production.md](docs/steps/04-production.md): step 4, production stats and the rookie-deal summary
- [docs/steps/05-grades.md](docs/steps/05-grades.md): step 5, how every pick is graded, and the first results
- [docs/steps/07-combine.md](docs/steps/07-combine.md): step 7, draft combine measurements and which ones matter
- [docs/steps/08-college.md](docs/steps/08-college.md): step 8, college stats from BartTorvik and which ones matter
- [docs/steps/09-watch-list.md](docs/steps/09-watch-list.md): step 9, the steal-and-bust watch for 2021-2025 picks
- [docs/steps/10-prospect-board.md](docs/steps/10-prospect-board.md): step 10, the pre-draft prospect score and board
- [docs/steps/11-shot-profile.md](docs/steps/11-shot-profile.md): step 11, college shot profile
- [docs/steps/12-age-at-draft.md](docs/steps/12-age-at-draft.md): step 12, age at the draft
- [docs/steps/13-team-context.md](docs/steps/13-team-context.md): step 13, team context
- [docs/steps/14-games-missed.md](docs/steps/14-games-missed.md): step 14, games missed in college
- [docs/steps/15-team-adjusted-minutes.md](docs/steps/15-team-adjusted-minutes.md): step 15, team-adjusted rookie minutes
- [docs/analysis/01-early-signals.md](docs/analysis/01-early-signals.md): which early NBA numbers predict steals and busts (run `python scripts/find_signals.py`)
- [docs/analysis/02-data-pathways.md](docs/analysis/02-data-pathways.md): which new data to add next (defense, combine, college) and in what order
- [docs/analysis/03-mispricing-plan.md](docs/analysis/03-mispricing-plan.md): plan to find where the draft is most likely to be wrong (approved)
- [docs/analysis/04-mispricing-results.md](docs/analysis/04-mispricing-results.md): plan steps A-E results: only wings (6-6 to 6-8) pass
- [docs/analysis/05-wing-check.md](docs/analysis/05-wing-check.md): the wing model on new wings (not confirmed) and wing flags on the 2026-27 board

## Data sources

- **Draft and stats:** stats.nba.com, through [nba_api](https://github.com/swar/nba_api).
- **Salaries and salary cap:** the published dataset at
  [gabriel1200/site_Data](https://github.com/gabriel1200/site_Data). We download
  it for personal analysis and don't republish it (see decision D18).
- **College stats:** [BartTorvik](https://barttorvik.com), through the published
  [toRvik-data](https://github.com/andreweatherman/toRvik-data) copy for 2008-2023 and barttorvik.com's own CSV export for 2024 onward
  (decisions D43, D49, D56).
  Personal, non-commercial use; not republished.
- **Draft combine:** stats.nba.com, through nba_api (step 7).
