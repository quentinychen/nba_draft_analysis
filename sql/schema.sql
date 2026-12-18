-- =====================================================================
-- Database schema for the NBA draft value project
-- =====================================================================
-- A "schema" is the list of tables and the columns in each.
-- Every table uses CREATE TABLE IF NOT EXISTS so re-running is safe.
--
-- Built in step 1 (filled now):   players, draft_picks
-- Planned (commented out below):  rookie_contracts, second_contracts,
--                                 player_seasons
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


-- ---------------------------------------------------------------------
-- PLANNED (step 3): what each pick was paid on the rookie deal.
-- First-round salaries follow the league's rookie scale (set by pick number),
-- second-rounders negotiate freely, so we store actual salary by season.
-- ---------------------------------------------------------------------
-- CREATE TABLE IF NOT EXISTS rookie_contracts (
--     player_id   INTEGER NOT NULL REFERENCES players(player_id),
--     season      TEXT    NOT NULL,     -- e.g. '2015-16'
--     salary_usd  INTEGER,
--     PRIMARY KEY (player_id, season)
-- );

-- ---------------------------------------------------------------------
-- PLANNED (step 3): the "market verdict". Did the player get a second
-- contract or extension, and for how much?
-- ---------------------------------------------------------------------
-- CREATE TABLE IF NOT EXISTS second_contracts (
--     player_id        INTEGER PRIMARY KEY REFERENCES players(player_id),
--     signed_type      TEXT,            -- 'extension', 'free agent', 'none'
--     years            INTEGER,
--     total_value_usd  INTEGER,
--     first_season     TEXT
-- );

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
