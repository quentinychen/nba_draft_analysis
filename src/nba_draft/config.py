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
