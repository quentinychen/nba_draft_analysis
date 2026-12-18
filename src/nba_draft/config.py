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

# The single SQLite database file that holds everything we collect.
DB_PATH = DATA_DIR / "nba_draft.db"

# The SQL file that defines our tables.
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"

# The draft classes we study. 2010-2020 gives every player time to finish a
# rookie deal (4 years for first-rounders) and reach a second contract.
FIRST_DRAFT_YEAR = 2010
LAST_DRAFT_YEAR = 2020
