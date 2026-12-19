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


# ---------------------------------------------------------------------------
# Step 4: production stats
# ---------------------------------------------------------------------------
# Regular-season stats come from stats.nba.com's "LeagueDashPlayerStats"
# endpoint: ONE download gives every player's season line, so a season costs
# 2 downloads (box score + advanced) instead of one per player (D26).
#
# 2010-11 is the first season a 2010 pick could play. 2025-26 is the last
# finished season. It covers every rookie deal (the 2020 class's ends in
# 2023-24) plus the two seasons after it that the verdict looks at.
STATS_FIRST_SEASON_START = 2010   # the 2010-11 season
STATS_LAST_SEASON_START = 2025    # the 2025-26 season

# The two stat tables we download per season (names are nba_api's).
#   base     = box-score totals: games, minutes, points, rebounds ...
#   advanced = NBA-calculated rates: usage %, true shooting %, net rating, PIE ...
STATS_MEASURES = {
    "base": {"measure_type_detailed_defense": "Base", "per_mode_detailed": "Totals"},
    # Advanced numbers are rates, so per-game vs totals doesn't change them.
    "advanced": {"measure_type_detailed_defense": "Advanced", "per_mode_detailed": "PerGame"},
}

# Where the raw stat downloads are kept, one CSV per season and measure.
STATS_RAW_DIR = RAW_DIR / "stats"


# ---------------------------------------------------------------------------
# Step 5: per-pick baselines and grades (see docs/steps/05-grades.md)
# ---------------------------------------------------------------------------
# Who a player is compared with: everyone drafted in a band of this many pick
# slots centred on his own, across all 11 drafts (D32). 5 slots x 11 drafts =
# about 55 players. At the edges the band slides inward instead of shrinking:
# pick 1 is compared with picks 1-5, pick 60 with picks 56-60.
COMPARISON_SLOTS = 5

# Rate stats (PIE, TS%) only count once a player has this many minutes on his
# rookie deal; below it, a hot or cold couple of weeks says nothing (D34).
MIN_MINUTES_FOR_RATES = 500

# How the production score is built from three parts (D33). Each part is
# first turned into a 0-1 percentile, then they're blended with these weights.
#   minutes per season -> did he play? (coaches only play guys who help)
#   PIE                -> how good was he when he played?
#   TS%                -> how efficiently did he score?
PRODUCTION_WEIGHTS = {"min_per_season": 0.4, "pie": 0.4, "ts_pct": 0.2}

# The market verdict as a ladder, worst (0) to best (4) (D35). Verdicts not
# listed here ('played_pay_unknown', 'too_early', 'data_gap') get no market grade.
MARKET_LADDER = {"out_of_league": 0, "never_paid": 0, "minimum": 1,
                 "rotation": 2, "starter": 3, "max": 4}

# PIE of a league-average player. "Impact minutes" (D36) = minutes x PIE / this,
# so an average player earns 1 per minute, a PIE .15 player 1.5.
AVERAGE_PIE = 0.10

# For production per dollar, nobody counts as costing less than this share of
# the cap (in %) per season of his deal: about a minimum salary. Two-way and
# 10-day contracts pay so little that a few hundred minutes on one would
# otherwise look like the best bargain in the league (D36).
MIN_COST_CAP_PCT_PER_SEASON = 1.0

# Letter grades from "beat X% of his comparison group" (0-100).
GRADE_CUTOFFS = [(80, "A"), (60, "B"), (40, "C"), (20, "D")]   # below 20 -> "F"

# How far apart (in percentile points) the production and market grades must
# be before we flag the market as having paid him more or less than he produced.
MARKET_GAP_FLAG = 40
# ...and only when the flag means something on its own terms (D37):
#   "paid less than he produced" needs a production score of at least this
#   (out of 100), so a pick-60 who played 150 minutes a season isn't called
#   a market miss just because most pick-60s never play;
#   "paid more than he produced" needs at least a rotation-level deal, since
#   a minimum contract is never really overpaying anyone.
FLAG_MIN_PRODUCTION_SCORE = 50
FLAG_MIN_MARKET_RUNG = 2


# ---------------------------------------------------------------------------
# Analysis 1: early signals of steals and busts (docs/analysis/01-early-signals.md)
# ---------------------------------------------------------------------------
# "Early" = the first this-many NBA seasons a player actually played in
# (so a stashed pick like Jokić is judged on his first two NBA seasons, not
# two seasons he spent in Serbia) (D38).
EARLY_SEASONS = 2

# A player needs this many minutes across those early seasons before his
# early rates mean anything. Same 500 as the step 5 rule (D34).
EARLY_MIN_MINUTES = 500

# "Later" = seasons 3 to 6 after the draft (year 1 = the season right after
# the draft). Every class 2010-2020 has all four of these seasons in the
# data, and they never overlap the early seasons for a player who played
# straight away (D39).
LATER_FIRST_YEAR = 3
LATER_LAST_YEAR = 6

# The early signal score (0-100): the average percentile of these five
# early numbers. Equal weights on purpose, nothing fitted, so it can't be
# tuned to the answers (D40).
EARLY_SCORE_PARTS = ["mpg", "pie", "ts_pct", "plus_minus_100", "ft_pct"]

# Outcome labels used in the summary tables (D41):
#   star    = later impact minutes in the top 10% of all 660 picks
#   starter = 5,400+ later minutes (about 1,350 a season for 4 seasons:
#             a real rotation player / starter)
#   washed out = under 1,000 later minutes in those 4 seasons
STAR_PERCENTILE = 0.90
STARTER_LATER_MINUTES = 5400
WASHED_OUT_LATER_MINUTES = 1000


# ---------------------------------------------------------------------------
# Step 7: draft combine measurements (docs/steps/07-combine.md)
# ---------------------------------------------------------------------------
# Combines to download, by the year they were held. We take more than our
# 2010-2020 drafts on purpose: 2009 catches players who measured a year
# early, and 2021-2026 lets us look up current prospects (e.g. 2026 picks)
# later. One download per combine, so this is 18 calls.
COMBINE_FIRST_YEAR = 2009
COMBINE_LAST_YEAR = 2026
COMBINE_RAW_DIR = RAW_DIR / "combine"

# Sanity ranges for the data checks (inches / pounds / seconds). A value
# outside these is almost certainly a typo in the source, e.g. wingspan in
# feet instead of inches.
COMBINE_SANE_RANGES = {
    "height_wo_shoes": (66, 92),
    "wingspan": (66, 100),
    "standing_reach": (85, 125),  # 85, not 90: 5'9"-5'11" guards reach 88-90 (D48)
    "weight": (140, 360),
    "max_vertical": (20, 50),
    "lane_agility_time": (9, 15),
    "three_quarter_sprint": (2.8, 4.0),
}


# ---------------------------------------------------------------------------
# Step 8: college stats from BartTorvik (docs/steps/08-college.md)
# ---------------------------------------------------------------------------
# A published copy of Torvik's player-season files, kept on GitHub by the
# author of the toRvik R package (D49). Plain files on GitHub, so this
# download works from the cloud too (unlike stats.nba.com).
# Seasons are named by the year they END: 2015 = the 2014-15 season, the
# last college season of a 2015 draftee.
COLLEGE_SOURCE_BASE = "https://raw.githubusercontent.com/andreweatherman/toRvik-data/main/player_season"
COLLEGE_FILES = ["advanced", "box", "shooting"]   # three files per season, joined on Torvik's player id
COLLEGE_FIRST_SEASON = 2008
COLLEGE_LAST_SEASON = 2023                        # the copy stops here (no 2024 files)
COLLEGE_RAW_DIR = RAW_DIR / "college"
COLLEGE_ALIASES_PATH = REFERENCE_DIR / "college_aliases.csv"

# Conferences counted as "major" (the power conferences plus the Big East).
# A 25-point game against the SEC isn't the same as one against the SWAC.
MAJOR_CONFERENCES = {"ACC", "B10", "B12", "BE", "P12", "SEC"}


# ---------------------------------------------------------------------------
# Step 10: recent college seasons and the prospect board (docs/steps/10-prospect-board.md)
# ---------------------------------------------------------------------------
# The toRvik-data copy stops at 2023, so 2024 onward comes straight from
# barttorvik.com's own CSV export (D56). One file per season, no header row.
# barttorvik.com isn't reachable from every network: run this on the laptop
# if the cloud is blocked.
TORVIK_LIVE_URL = "https://barttorvik.com/getadvstats.php?year={season}&csv=1"
TORVIK_LIVE_FIRST_SEASON = 2024
TORVIK_LIVE_LAST_SEASON = 2027      # 2027 = the 2026-27 season, still being played
TORVIK_LIVE_RAW_DIR = RAW_DIR / "college_live"

# Prospect model (D57): which final-college-season numbers it uses, and how
# hard it pulls the weights toward zero (ridge penalty; bigger = more cautious).
PROSPECT_FEATURES = [
    "class_year", "rec", "inches", "major_conf", "min_pct", "usg", "bpm", "obpm", "dbpm",
    "ts", "ft_pct", "three_rate", "ast_tov", "stl", "blk", "oreb", "dreb",
]
PROSPECT_RIDGE_PENALTY = 25.0
# Who goes on the board: regulars only (D58).
BOARD_MIN_MINUTES_PCT = 40.0      # played 40%+ of his team's minutes
BOARD_MIN_GAMES = 5               # the current season is only a month old in December
BOARD_SIZE = 40
