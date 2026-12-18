# Step 1: Project setup

**Goal:** get the basic plumbing working before collecting real data:
Python packages installed, a database with tables, and proof that we can
pull draft data from the NBA and store it.

## What was built, in order

1. **`requirements.txt`**: the list of packages (nba_api, pandas,
   streamlit, pytest). `pip install -r requirements.txt` installs them all.
2. **`.gitignore`**: tells git which files never to commit (the database,
   virtual environment, cache files).
3. **`src/nba_draft/config.py`**: one place for file paths and settings,
   like where the database lives and which draft years we study.
4. **`sql/schema.sql`**: the database tables. Two live (`players`,
   `draft_picks`), three planned. See [schema.md](../schema.md).
5. **`src/nba_draft/db.py`**: two small functions: `connect()` opens the
   database file, `init_db()` creates the tables.
6. **`src/nba_draft/fetch_draft.py`**: downloads a draft class through
   nba_api's `DraftHistory` endpoint, renames the columns to match our
   schema, and saves it. Saving uses "INSERT OR REPLACE" so re-running
   never creates duplicates.
7. **`scripts/smoke_test_draft.py`**: runs the whole chain for one year
   (2015 by default) and prints the top 10 picks read back from the database.
8. **`tests/test_db.py`**: two offline tests using a fake 2-pick draft.
9. **`app/streamlit_app.py`**: a tiny web page that lists saved picks
   by year. A placeholder for step 6.

## How data flows

```
stats.nba.com --(nba_api)--> pandas DataFrame --(clean_draft_frame)--> SQLite tables
                                                                         |
                                                       Streamlit page <--+
```

## Results
- Offline tests: 2 passed.
- Smoke test against stats.nba.com: see the PR description for status.

## Things to know
- stats.nba.com throttles or blocks rapid requests and some cloud servers.
  If a call hangs, wait and retry; we pause 1 second between years.
- nba_api has **no salary data**. Step 3 needs another source for rookie
  scale salaries and second contracts.

## What's next (step 2)
Use `fetch_and_save_years()` to load every draft class 2010-2020 and check
the data: 60 picks a year, no missing players, forfeited picks handled.
