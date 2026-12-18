-- =====================================================================
-- Database schema for the NBA draft value project
-- =====================================================================
-- A "schema" is the list of tables and the columns in each.
-- Every table uses CREATE TABLE IF NOT EXISTS so re-running is safe.
--
-- Step 1-2 (draft):     players, draft_picks
-- Step 3 (salaries):    player_salaries, salary_cap, rookie_contracts,
--                       second_contracts
-- Planned (commented out below, step 4): player_seasons
-- We add the planned tables in the step that first fills them, so the
-- database never has empty tables we haven't designed properly yet.
-- See docs/schema.md for the reasoning behind each table.
-- =====================================================================


-- One row per person. PERSON_ID is the NBA's own ID for a player, and
-- every nba_api endpoint uses it, so it's how we'll join everything together.
CREATE TABLE IF NOT EXISTS players (
    player_id    INTEGER PRIMARY KEY,   -- NBA PERSON_ID
    player_name  TEXT NOT NULL
);


-- One row per draft pick. A pick is identified by its year and overall
-- number (e.g. 2015 #1 = Karl-Anthony Towns).
CREATE TABLE IF NOT EXISTS draft_picks (
    draft_year         INTEGER NOT NULL,  -- e.g. 2015 (the June draft)
    overall_pick       INTEGER NOT NULL,  -- 1 to 60
    round_number       INTEGER NOT NULL,  -- 1 or 2
    round_pick         INTEGER NOT NULL,  -- pick within the round (1 to 30)
    player_id          INTEGER NOT NULL REFERENCES players(player_id),
    team_id            INTEGER,           -- team that made the pick
    team_abbreviation  TEXT,              -- e.g. 'MIN'
    organization       TEXT,              -- college or club, e.g. 'Kentucky'
    organization_type  TEXT,              -- e.g. 'College/University', 'Other Team/Club'
    PRIMARY KEY (draft_year, overall_pick)
);


-- =====================================================================
-- Step 3 tables: salaries and the "market verdict"
-- =====================================================================
-- player_salaries and salary_cap hold facts copied from the salary source.
-- rookie_contracts and second_contracts are WORKED OUT from those facts
-- by src/nba_draft/salaries.py, and are rebuilt from scratch on every run.
-- Seasons are written the NBA way, '2015-16', to match nba_api in step 4.


-- What each drafted player was paid, by season and team. A player traded or
-- waived mid-season has one row per team that paid him that season.
CREATE TABLE IF NOT EXISTS player_salaries (
    player_id          INTEGER NOT NULL REFERENCES players(player_id),
    season             TEXT    NOT NULL,   -- e.g. '2015-16'
    team_abbreviation  TEXT    NOT NULL,   -- as the salary source writes it, e.g. 'MIN'
    salary_usd         INTEGER NOT NULL,
    source             TEXT    NOT NULL,   -- 'salaries_history' or 'current_contracts'
    matched_by         TEXT    NOT NULL,   -- how the row was linked to our player (see docs/steps/03)
    PRIMARY KEY (player_id, season, team_abbreviation)
);


-- The league salary cap each season. Used to compare pay across years:
-- $10M was 17% of the cap in 2012-13 but only 7% in 2024-25.
CREATE TABLE IF NOT EXISTS salary_cap (
    season          TEXT PRIMARY KEY,      -- e.g. '2015-16'
    salary_cap_usd  INTEGER NOT NULL
);


-- The rookie deal: a player's first (up to) 4 paid NBA seasons.
-- One row per player per season, with pay summed across teams.
CREATE TABLE IF NOT EXISTS rookie_contracts (
    player_id    INTEGER NOT NULL REFERENCES players(player_id),
    season       TEXT    NOT NULL,
    season_number INTEGER NOT NULL,        -- 1 = first paid season, up to 4
    salary_usd   INTEGER NOT NULL,
    cap_share    REAL,                     -- salary / that season's cap, e.g. 0.081 = 8.1%
    PRIMARY KEY (player_id, season)
);


-- The "market verdict": one row per draft pick. What did the league pay
-- this player in the first season after his rookie deal?
CREATE TABLE IF NOT EXISTS second_contracts (
    player_id             INTEGER PRIMARY KEY REFERENCES players(player_id),
    verdict               TEXT NOT NULL,   -- never_paid, out_of_league, minimum, rotation,
                                           -- starter, max, or too_early (see docs/steps/03)
    rookie_first_season   TEXT,            -- first paid season
    rookie_last_season    TEXT,            -- last season counted as the rookie deal
    rookie_seasons_found  INTEGER,         -- seasons with salary data, 0-4 (gaps = missing data or time out of the league)
    rookie_total_usd      INTEGER,         -- total pay across the rookie seasons
    next_season           TEXT,            -- first paid season after the rookie deal
    next_team             TEXT,            -- team paying him most that season
    next_salary_usd       INTEGER,
    next_cap_share        REAL,
    stayed_with_team      INTEGER          -- 1 = same team as his last rookie season, 0 = moved, NULL = no next deal
);


-- ---------------------------------------------------------------------
-- PLANNED (step 4): production, one row per player per season.
-- Box score totals first, then true shooting %, then advanced metrics.
-- ---------------------------------------------------------------------
-- CREATE TABLE IF NOT EXISTS player_seasons (
--     player_id  INTEGER NOT NULL REFERENCES players(player_id),
--     season     TEXT    NOT NULL,
--     team_id    INTEGER,
--     gp INTEGER, min REAL, pts INTEGER, reb INTEGER, ast INTEGER,
--     stl INTEGER, blk INTEGER, tov INTEGER, fga INTEGER, fta INTEGER,
--     ts_pct REAL,
--     PRIMARY KEY (player_id, season, team_id)
-- );
