# NBA Draft Value

Which NBA draft picks give the most production per dollar on their rookie
deal, and what makes those players good?

Each rookie (draft classes 2010-2020) gets graded on two things, compared
with what a player taken at that pick usually does:

1. **Market verdict**: did the league pay them? (second contract or extension, and how big)
2. **Production**: box score stats, then true shooting %, then advanced metrics.

## Roadmap

| Step | What | Status |
|------|------|--------|
| 1 | Repo setup: Python, nba_api, SQLite schema, smoke test | ✅ this PR |
| 2 | Draft data for 2010-2020 | next |
| 3 | Rookie salaries + second contract / extension | |
| 4 | Production stats (box score, TS%, advanced) | |
| 5 | Per-pick baselines and grades | |
| 6 | Streamlit app | placeholder page exists |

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

# 4. Pull the 2015 draft from stats.nba.com into data/nba_draft.db
python scripts/smoke_test_draft.py

# 5. Look at it in a web page
streamlit run app/streamlit_app.py
```

## Folder layout

```
app/        Streamlit web app (step 6; a simple placeholder for now)
data/       The SQLite database and any downloads. Not committed to git.
docs/       Decision log, schema notes, and a write-up of each step
scripts/    Things you run by hand, like the smoke test
sql/        schema.sql: the database tables
src/nba_draft/  The project's Python code (config, database, data fetching)
tests/      Automated tests, run with `pytest`
```

## Where to read more

- [docs/decision-log.md](docs/decision-log.md): every choice we made and why
- [docs/schema.md](docs/schema.md): what each database table holds
- [docs/steps/01-setup.md](docs/steps/01-setup.md): plain-language walkthrough of step 1
