-- =====================================================================
-- Database schema for the NBA draft value project
-- =====================================================================
-- A "schema" is the list of tables and the columns in each.
-- Every table uses CREATE TABLE IF NOT EXISTS so re-running is safe.
--
-- Step 1-2 (draft):     players, draft_picks
-- Step 3 (salaries):    player_salaries, salary_cap, rookie_contracts,
--                       second_contracts
-- Step 4 (production):  player_seasons, rookie_production, verdict_fixes
-- Step 5 (grades):      pick_baselines, rookie_grades
-- We add tables in the step that first fills them, so the database never
-- has empty tables we haven't designed properly yet.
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
                                           -- starter, max, data_gap, too_early (see docs/steps/03),
                                           -- or played_pay_unknown (set by step 4, see verdict_fixes)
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


-- =====================================================================
-- Step 4 tables: production
-- =====================================================================
-- player_seasons holds facts from stats.nba.com (regular season only).
-- rookie_production and verdict_fixes are WORKED OUT by
-- src/nba_draft/stats.py and rebuilt from scratch on every run.


-- One row per drafted player per season he played in. A player traded
-- mid-season has ONE row with his season totals across all his teams;
-- team_id / team_abbreviation is the last team he played for that season.
CREATE TABLE IF NOT EXISTS player_seasons (
    player_id          INTEGER NOT NULL REFERENCES players(player_id),
    season             TEXT    NOT NULL,   -- e.g. '2015-16', same format as the salary tables
    team_id            INTEGER,
    team_abbreviation  TEXT,
    age                REAL,
    -- Box score totals for the season
    gp INTEGER, min REAL,
    fgm INTEGER, fga INTEGER, fg3m INTEGER, fg3a INTEGER, ftm INTEGER, fta INTEGER,
    oreb INTEGER, dreb INTEGER, reb INTEGER, ast INTEGER, stl INTEGER, blk INTEGER,
    tov INTEGER, pf INTEGER, pts INTEGER,
    plus_minus INTEGER,                    -- team's points margin while he was on the floor
    -- Shooting efficiency, worked out by us from the totals above
    ts_pct  REAL,                          -- true shooting %: PTS / (2 x (FGA + 0.44 x FTA))
    efg_pct REAL,                          -- effective FG %: (FGM + 0.5 x FG3M) / FGA
    -- Advanced, calculated by the NBA
    usg_pct REAL,                          -- share of team plays he used while on the floor
    ast_pct REAL, reb_pct REAL, oreb_pct REAL, dreb_pct REAL,
    tov_pct REAL,                          -- turnovers per 100 plays he used
    off_rating REAL, def_rating REAL,      -- team points scored / allowed per 100 possessions with him on
    net_rating REAL,                       -- off_rating - def_rating
    pace REAL, poss INTEGER,
    pie REAL,                              -- Player Impact Estimate: his share of all game events (0.10 = 10%)
    nba_ts_pct REAL,                       -- the NBA's own TS%, kept to check ours against
    PRIMARY KEY (player_id, season)
);


-- Production over the rookie deal: one row per draft pick, every pick
-- included (zeros for a player who never played), so step 5 can compare
-- every pick with what that pick slot usually produces.
CREATE TABLE IF NOT EXISTS rookie_production (
    player_id        INTEGER PRIMARY KEY REFERENCES players(player_id),
    window_first     TEXT NOT NULL,        -- first season counted, e.g. '2015-16'
    window_last      TEXT NOT NULL,        -- last season counted
    window_source    TEXT NOT NULL,        -- 'salary' (the rookie deal from step 3)
                                           -- or 'draft' (4 seasons after the draft, when no salary data)
    seasons_played   INTEGER NOT NULL,     -- seasons in the window with at least 1 game
    gp INTEGER, min REAL, pts INTEGER, reb INTEGER, ast INTEGER, stl INTEGER, blk INTEGER,
    tov INTEGER, fga INTEGER, fta INTEGER, fg3m INTEGER, plus_minus INTEGER,
    mpg REAL,                              -- minutes per game
    pts_per36 REAL, reb_per36 REAL, ast_per36 REAL,  -- per 36 minutes, to compare bench and starters
    ts_pct REAL,                           -- true shooting % over the whole window
    usg_pct REAL, pie REAL, net_rating REAL  -- averages weighted by minutes played
);


-- Step 3 verdicts that step 4's stats settled. The salary source has no
-- 2024-25 season, so some players were 'data_gap'. Games played tell us
-- whether they were still in the league. Kept as its own table so every
-- change to a step 3 verdict is visible and can be undone.
CREATE TABLE IF NOT EXISTS verdict_fixes (
    player_id       INTEGER PRIMARY KEY REFERENCES players(player_id),
    verdict_before  TEXT NOT NULL,         -- always 'data_gap'
    verdict_after   TEXT NOT NULL,         -- 'out_of_league' or 'played_pay_unknown'
    evidence        TEXT NOT NULL          -- e.g. '0 games in 2024-25 and 2025-26'
);


-- =====================================================================
-- Step 5 (grades): pick_baselines, rookie_grades
-- Both are worked out from the step 3 and 4 tables, and rebuilt from
-- scratch each run by scripts/grade_rookies.py. See docs/steps/05-grades.md.
-- =====================================================================

-- What a pick slot usually produces: one row per pick number (1-60), using
-- every player drafted in the comparison band around it (e.g. #12 -> 10-14)
-- across all drafts.
CREATE TABLE IF NOT EXISTS pick_baselines (
    overall_pick          INTEGER PRIMARY KEY,
    band_first            INTEGER NOT NULL,  -- comparison band, e.g. 10
    band_last             INTEGER NOT NULL,  -- e.g. 14
    players               INTEGER NOT NULL,  -- players in the band
    pct_qualified         REAL,     -- share with 500+ rookie-deal minutes
    median_min_per_season REAL,     -- minutes per rookie-deal season
    median_pie            REAL,     -- among players with 500+ minutes
    median_ts_pct         REAL,     -- among players with 500+ minutes
    median_production     REAL,     -- production score, 0-100
    pct_second_deal       REAL,     -- share whose next deal was rotation, starter or max
    pct_out               REAL,     -- share out of the league or never paid
    median_rookie_cap_pct REAL,     -- rookie-deal pay, in % of the cap, added up over the seasons
    median_value_per_cap  REAL      -- impact minutes per 1% of cap
);

-- Every pick, graded against the players drafted around him.
-- *_pct columns: % of his comparison group he did better than (ties count
-- half), 0-100. *_grade: A (80+), B (60+), C (40+), D (20+), F.
CREATE TABLE IF NOT EXISTS rookie_grades (
    player_id           INTEGER PRIMARY KEY REFERENCES players(player_id),
    draft_year          INTEGER NOT NULL,
    overall_pick        INTEGER NOT NULL,
    band_first          INTEGER NOT NULL,
    band_last           INTEGER NOT NULL,
    seasons_in_deal     INTEGER NOT NULL, -- seasons counted (step 4's window)
    min_per_season      REAL,             -- rookie-deal minutes / seasons_in_deal
    pie_used            REAL,             -- PIE if 500+ minutes, else blank
    ts_used             REAL,             -- TS% if 500+ minutes, else blank
    production_score    REAL,             -- 0-100, comparable across ALL picks
    production_pct      REAL,             -- vs his comparison group
    production_grade    TEXT,
    market_verdict      TEXT,             -- step 3's verdict (after step 4's fixes)
    market_rung         INTEGER,          -- 0 out/never paid ... 4 max; blank if unknown
    market_pct          REAL,
    market_grade        TEXT,             -- blank for played_pay_unknown / too_early / data_gap
    impact_minutes      REAL,             -- minutes x PIE / 0.10 (0 under 500 minutes)
    rookie_cap_pct      REAL,             -- rookie pay, % of cap added up over the deal; blank if never paid
    cost_cap_pct        REAL,             -- rookie_cap_pct, but at least 1% per season (about a minimum salary)
    value_per_cap       REAL,             -- impact_minutes / cost_cap_pct: production per 1% of cap
    value_pct           REAL,
    value_grade         TEXT,
    market_vs_production TEXT             -- 'paid_less_than_produced', 'paid_more_than_produced',
                                          -- 'agrees', or blank if no market grade
);


-- =====================================================================
-- Step 7 (combine): combine_measurements
-- Facts from stats.nba.com's draft combine pages, one row per player per
-- combine he attended. EVERY attendee is kept, drafted by us or not, so
-- later we can look up current prospects. No foreign key to players for
-- that reason. Rebuilt from data/raw/combine/ by scripts/load_combine.py.
-- See docs/steps/07-combine.md.
-- =====================================================================
CREATE TABLE IF NOT EXISTS combine_measurements (
    player_id             INTEGER NOT NULL,  -- NBA PERSON_ID, same as players.player_id
    combine_year          INTEGER NOT NULL,  -- year the combine was held (May/June), e.g. 2014
    player_name           TEXT,
    position              TEXT,              -- as listed at the combine, e.g. 'SF-SG'
    height_wo_shoes       REAL,              -- inches, barefoot
    height_w_shoes        REAL,              -- inches
    weight                REAL,              -- pounds
    wingspan              REAL,              -- inches, fingertip to fingertip
    standing_reach        REAL,              -- inches, standing flat-footed, one arm up
    body_fat_pct          REAL,
    hand_length           REAL,              -- inches
    hand_width            REAL,              -- inches
    standing_vertical     REAL,              -- inches, no step
    max_vertical          REAL,              -- inches, running start
    lane_agility_time     REAL,              -- seconds, lower is better
    three_quarter_sprint  REAL,              -- seconds, lower is better
    bench_press           REAL,              -- reps of 185 lb
    PRIMARY KEY (player_id, combine_year)
);


-- =====================================================================
-- Step 8 (college): college_player_seasons, college_matches
-- From BartTorvik (via the toRvik-data copy on GitHub, D49). Rebuilt from
-- data/raw/college/ by scripts/load_college.py. See docs/steps/08-college.md.
-- =====================================================================

-- Every Division I player-season Torvik has, 2008-2023 from the GitHub copy
-- plus 2024 onward from barttorvik.com (step 10, D56) (not only our
-- picks, so prospects can be looked up later). Rates are per 100
-- possessions or percentages, as Torvik gives them.
CREATE TABLE IF NOT EXISTS college_player_seasons (
    torvik_id     INTEGER NOT NULL,   -- Torvik's own player ID (not the NBA's)
    season        INTEGER NOT NULL,   -- year the season ENDED: 2015 = 2014-15
    player        TEXT,
    team          TEXT,
    conf          TEXT,               -- e.g. 'ACC', 'SEC', 'WCC'
    pos           TEXT,               -- Torvik's role label, e.g. 'Wing F', 'Scoring PG'
    exp           TEXT,               -- class: Fr, So, Jr, Sr
    inches        REAL,               -- listed height
    g             REAL,               -- games
    min_pct       REAL,               -- % of team minutes he played
    mpg           REAL,
    usg           REAL,               -- usage %: share of team plays he finished
    ortg REAL, drtg REAL,             -- points produced / allowed per 100 possessions
    adj_oe REAL, adj_de REAL,         -- the same, adjusted for opponent strength
    bpm REAL, obpm REAL, dbpm REAL,   -- box plus-minus: points per 100 above average (total, offense, defense)
    porpag REAL, dporpag REAL,        -- Torvik's points over replacement per game (offense, defense)
    ts REAL, efg REAL,                -- true shooting %, effective FG %
    ft_pct REAL, ftm REAL, fta REAL,
    three_m REAL, three_a REAL, three_pct REAL,
    two_a REAL, rim_a REAL, rim_pct REAL,
    oreb REAL, dreb REAL,             -- offensive / defensive rebound %
    ast REAL, tov REAL,               -- assist rate, turnover rate
    stl REAL, blk REAL,               -- steal %, block %
    ftr REAL,                         -- free throws per field-goal attempt (x100)
    pfr REAL,                         -- fouls per 40 minutes
    rec REAL,                         -- recruiting ranking score (higher = better recruit)
    torvik_pick REAL,                 -- NBA draft pick, as Torvik records it
    PRIMARY KEY (torvik_id, season)
);

-- Which Torvik player each of our college picks is. One row per matched pick.
CREATE TABLE IF NOT EXISTS college_matches (
    player_id         INTEGER PRIMARY KEY REFERENCES players(player_id),
    torvik_id         INTEGER NOT NULL,
    final_season      INTEGER NOT NULL,   -- his last college season before the draft
    college_seasons   INTEGER NOT NULL,   -- how many college seasons Torvik has for him
    matched_by        TEXT NOT NULL       -- 'name' or 'alias' (reference/college_aliases.csv)
);
