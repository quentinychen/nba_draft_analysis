"""Settings shared across the project.

Keeping paths in one place means no script has to guess where the database
lives, and we only have to change it here if we ever move it.
"""

from pathlib import Path

# The repo's top folder. This file is at src/nba_draft/config.py,
# so we go up three levels: config.py -> nba_draft -> src -> repo root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Where data files live. data/ is ignored by git (see .gitignore).
DATA_DIR = PROJECT_ROOT / "data"

# A copy of every download, exactly as the NBA sent it, one CSV per draft year.
# Handy for opening in Excel and for re-building the database without
# re-downloading. Also git-ignored (it's inside data/).
RAW_DIR = DATA_DIR / "raw"

# The single SQLite database file that holds everything we collect.
DB_PATH = DATA_DIR / "nba_draft.db"

# The SQL file that defines our tables.
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"

# The draft classes we study. 2010-2020 gives every player time to finish a
# rookie deal (4 years for first-rounders) and reach a second contract.
FIRST_DRAFT_YEAR = 2010
LAST_DRAFT_YEAR = 2020

# Every draft in our window should have 60 picks (30 per round). A team that
# breaks league rules can be stripped of a pick ("forfeited"), which leaves a
# draft with fewer. The data checks flag any year that isn't 60 so we can look
# it up rather than assume it's an error.
EXPECTED_PICKS_PER_DRAFT = 60

# Being polite to stats.nba.com: seconds to wait between downloads, and how
# many times to retry a download that fails before giving up on that year.
PAUSE_SECONDS = 3.0
MAX_ATTEMPTS = 4


# ---------------------------------------------------------------------------
# Step 3: salaries and the "market verdict"
# ---------------------------------------------------------------------------
# nba_api has no salary data, so salaries come from a published dataset on
# GitHub (see decision D18 in docs/decision-log.md). These are plain CSV
# files; raw.githubusercontent.com serves the file itself, not a web page.
SALARY_SOURCE_BASE = "https://raw.githubusercontent.com/gabriel1200/site_Data/master"
SALARY_SOURCE_FILES = {
    # one row per player, per season, per team they were paid by, 1991-2024
    "salaries_history": "nba_salaries_master.csv",
    # contracts on the books today: one row per player, a column per season
    "current_contracts": "salary.csv",
    # the league salary cap for every season (lets us compare 2012 and 2024 dollars)
    "salary_cap": "cap.csv",
}

# Where the downloaded salary CSVs are kept (inside data/, so not committed).
SALARY_RAW_DIR = RAW_DIR / "salaries"

# Small hand-made fixes that ARE committed to git, because they're our own
# work rather than downloaded data (see reference/README.md).
REFERENCE_DIR = PROJECT_ROOT / "reference"

# How many NBA seasons count as the "rookie deal". First-round rookie-scale
# contracts are 2 guaranteed years + 2 team options = 4 seasons.
ROOKIE_DEAL_SEASONS = 4

# A new contract has clearly started (even inside those 4 seasons) when a
# player's pay more than doubles from one season to the next AND is at least
# this share of the salary cap. The second condition stops a jump from a
# tiny partial-season salary up to a full minimum salary counting as a "new deal".
NEW_DEAL_JUMP_FACTOR = 2.0
NEW_DEAL_MIN_CAP_SHARE = 0.05

# How we label the first season of pay after the rookie deal, as a share of
# that season's salary cap. Shares, not dollars, because the cap more than
# doubled between 2011 ($58M) and 2025 ($155M). A max contract for a young
# player is 25% of the cap in the year it's SIGNED; extensions are signed a
# year early and the cap usually rises in between, so real max deals show up
# at 21-25% of the cap in their first season (John Wall 22%, Kyrie Irving 23%).
# The league minimum is roughly 1-2.5%.
#   below 5%      -> "minimum"   (minimum deals, two-way and partial contracts)
#   5% to 12%     -> "rotation"  (role-player money)
#   12% to 20%    -> "starter"
#   20% and above -> "max"       (max or near-max)
VERDICT_CAP_SHARE_TIERS = [(0.05, "minimum"), (0.12, "rotation"), (0.20, "starter")]
VERDICT_TOP_TIER = "max"
