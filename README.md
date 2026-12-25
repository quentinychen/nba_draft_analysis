# NBA Draft Value

A personal project I built because I wanted to know which NBA draft picks
give the most production per dollar, what makes those players good, and
whether anyone could tell **before the draft**.

It covers every pick from the 2010-2020 drafts (660 players). Later classes, 2021 onward, are not part of the 660. I keep them
separate as a check on players the models never saw. Built with Python,
nba_api, SQLite and pandas.

**At a glance:** a 14-table SQLite database I can rebuild from scripts, 132
automated tests, and a [decision log](docs/decision-log.md) of 77 choices with
the reason for each ([details](#testing-schema-and-decisions)).

## What I found

**The public pre-draft numbers I tested told me very little that the pick
didn't already. A player's first two NBA seasons told me a lot more.** That
doesn't prove nobody can beat the draft, only that I couldn't with this data.

"H" is short for hypothesis, an idea I tested.

| idea | what happened |
|---|---|
| H1. Where a player is picked sets his value per dollar | **Supported.** Picks 11-30 give the most production per dollar |
| H2. Public pre-draft numbers predict who beats his draft slot | **Rejected.** College stats, combine, age, shot profile and games missed add about 0 beyond the pick, apart from a small lead in college assist-to-turnover ([finding 7](#small-leads)) |
| H3. The first two NBA seasons, adjusted for team quality, predict seasons 3-6 better than the pick | **Supported.** +0.58 (2010-15 drafts) / +0.70 (2016-20 drafts) beyond the pick. On 2021-23 players it never saw, I could only check a plain correlation: +0.53, close to the matching +0.56 for 2010-20 |
| H4. Some narrow pre-draft profile is mispriced | **Unresolved.** Wings 6-6 to 6-8 passed on 2010-20 but not on 2021-24 |

The +/- numbers are correlations: 0 means no link, 1 a perfect one.
"Beyond the pick" means after removing what draft position already predicts
([how a result counts as real](#how-a-result-counts-as-real)).

![Bar chart: median production per dollar by draft range. Picks 11-20 and 21-30 are highest at 320, picks 1-5 are at 246, picks 46-60 at 0.](docs/figures/value-by-pick.png)

![Bar chart: minutes per season since, by fifths of the early score, rising from 408 in the lowest fifth to 1,748 in the highest.](docs/figures/early-score-vs-later-minutes.png)

### Basketball terms used here
- **Player Impact Estimate (PIE):** the NBA's all-in-one box-score number,
  a player's share of everything counted while he's on the floor (points,
  rebounds, assists and so on). 0.10 is average.
- **Plus-minus:** his team's points margin while he's on the floor.
- **On/off:** how much better his team does with him on the floor than off
  it, in points per 100 possessions.
- **True shooting % (TS%):** scoring efficiency, counting 3-pointers and free
  throws.
- **Beat his slot:** did better than players drafted around the same pick
  usually do.

**Where I'm going next:** every pre-draft number I tested came from the
same public places teams read. The new direction asks whether
**other** data, the kind that can find good players wherever they come
from, adds anything beyond the pick: NBA defensive tracking, consensus
big boards, and international and G League stats. The plan:
[docs/analysis/06-new-data-plan.md](docs/analysis/06-new-data-plan.md).
First results: [where picks came from](docs/analysis/07-where-picks-came-from.md)
(phase 2, step 0), [NBA defense tracking](docs/steps/16-defense.md) (step 16: no
improvement; plus-minus already carries what on/off adds) and a
[2020 consensus-board pilot](docs/analysis/08-consensus-pilot.md) (the real
pick beat the experts' consensus: +0.57 vs +0.52, Spearman correlation with
NBA impact in seasons 3-6).

## Findings

### Strong, tested results
1. **Value per dollar** ([step 5](docs/steps/05-grades.md)). Picks 11-30
   give the most production per dollar. Top-5 picks produce the most but
   cost 3-4 times as much as a #20. Picks 31-45 are boom or bust, and hold
   the biggest bargains (Jokić, Brunson, Draymond Green).
2. **Two NBA seasons beat the draft slot** ([analysis 1](docs/analysis/01-early-signals.md),
   [step 15](docs/steps/15-team-adjusted-minutes.md)). An early score (PIE,
   team-adjusted minutes, true shooting, plus-minus, FT% in the first two
   seasons) predicts seasons 3-6 at +0.58 (2010-15 drafts) / +0.70 (2016-20
   drafts) after accounting for the pick. On the 2021-23 classes it had never
   seen, it correlates +0.53 with their minutes per season since
   ([step 9](docs/steps/09-watch-list.md)). That's a plain correlation, with
   the pick not removed, so compare it with +0.56 for 2010-20 and not with
   +0.58 / +0.70. It works for any player who
   reaches the NBA, from college, overseas or the G League.
3. **Team situation doesn't make a rookie** ([step 13](docs/steps/13-team-context.md)).
   Team record and coaching changes don't matter beyond the pick, but bad
   teams hand rookies extra minutes, so minutes are adjusted for it.

### Negative results (also findings)
4. **Pre-draft data is priced into the pick.** Combine measurements
   ([step 7](docs/steps/07-combine.md)), college stats ([step 8](docs/steps/08-college.md),
   [step 10](docs/steps/10-prospect-board.md)), shot profile ([step 11](docs/steps/11-shot-profile.md)),
   age ([step 12](docs/steps/12-age-at-draft.md)) and games missed
   ([step 14](docs/steps/14-games-missed.md)) add about nothing beyond
   the pick. A college-only prospect score ranks new players worse than
   the real draft order (+0.32 vs +0.55, correlation with NBA minutes so far
   for college players drafted from 2021 on).
5. **NBA defense tracking adds nothing** ([step 16](docs/steps/16-defense.md)):
   on/off, defended FG% and hustle stats from the first two seasons don't
   improve the early score, and second contracts follow PIE and minutes,
   not on/off.
6. **"Who beats his slot" models fail** ([mispricing results](docs/analysis/04-mispricing-results.md)):
   all picks, first round, second round, college improvement, guards and
   bigs.

### Small leads
7. **College assist-to-turnover** is the one pre-draft number that beats
   the slot in both halves (the Brunson profile). FT% is a tie-breaker.
8. **Wings 6-6 to 6-8:** a model liking passing, FT%, defense and few
   3-pointers passed on 2010-20 (+0.25 tested on 2016-20 / +0.18 tested on
   2010-15). On 2021-24 wings it reached only +0.05, or +0.08 without the
   pick as an input ([wing check](docs/analysis/05-wing-check.md)). Five wings
   playing college basketball in 2026-27, not drafted yet, are marked "look
   closer".
9. **Busts** Bennett, Okafor and Wiseman all had poor plus-minus in their
   first two NBA seasons. Bennett and Okafor also had weak college passing
   numbers, but so did top picks who turned out fine, so it's no more than a
   warning sign. Wiseman played only 3 college games, too few to judge.

### Known limits
- **Players who skipped college** (113 international picks, 17%, plus 5
  from the G League and 7 from high school) are invisible to every
  pre-draft test. Jokić, Giannis and Gobert came from there, but as a group
  international picks miss their slot more often than college picks
  ([phase 2, step 0](docs/analysis/07-where-picks-came-from.md)).
- **Defense:** the outcome score leans on PIE, which rewards rebounding
  bigs and misses perimeter defense. Step 16 tried on/off and tracking
  data as a fix; second contracts still follow PIE, so it stays.
- **Sample size:** 11 draft classes, so small groups (e.g. ~90 wings per
  half) can pass or fail by luck.

## How a result counts as real
I split the drafts into two halves, 2010-15 and 2016-20. A model is trained
on one half and scored on the other, in both directions. A single number,
such as FT%, has to hold up in each half separately. "Beyond the pick" is
the Spearman correlation (do two rankings agree?) with NBA impact in
seasons 3-6, after removing what the pick already predicts.

The main bar is **+0.10 or more in both halves**. A model can also pass if
the 10% of players it rates highest or lowest beat or miss their slot by 10+
percentile points in both halves (decision D65). Anything else is written up
as a "no" or a lead. See [docs/decision-log.md](docs/decision-log.md).

### Why the year ranges differ
Each check on newer players uses the classes that have played enough for it.
The last complete NBA season in the data is 2025-26.

| drafts | used for | why these years |
|---|---|---|
| 2010-2020 | building and testing everything | the 2020 class is the last to finish season 6, so seasons 3-6 are complete |
| 2021-2023 | early score vs minutes since (H3) | they have played at least one season beyond their first two |
| 2021-2024 | wing check (H4) | they have two finished seasons, enough for an early score but not for seasons 3-6 |
| 2021-2025 | steal watch | they have at least one finished season; 2025 scores are provisional |
| 2021-2026 | prospect board, recent draftees | it only needs college stats, so 2026 picks get a score before they have NBA results |

"2026-27" is a season, not a draft range: it's the current college season on
the prospect board.

## How each pick is graded
Each 2010-2020 pick is compared with the players taken within about 2 slots
of him, pooled across all 11 drafts. A #12 pick is compared with every #10
to #14 from 2010 to 2020, about 55 players. The comparison is on:
1. **Market verdict:** did the league pay him? (second contract or extension)
2. **Production:** minutes, true shooting % and PIE on the rookie deal.
3. **Value:** production per 1% of the salary cap the rookie deal cost.

Details: [docs/steps/05-grades.md](docs/steps/05-grades.md).

## Testing, schema and decisions
- **Database ([`sql/schema.sql`](sql/schema.sql)):** 14 related SQLite tables.
  Most link to `players` through the NBA's own player ID:
  - *Who:* `players`, `draft_picks`
  - *Pay:* `player_salaries`, `salary_cap`, `rookie_contracts`, `second_contracts`
  - *Production:* `player_seasons`, `rookie_production`, `verdict_fixes`
  - *Grades:* `pick_baselines`, `rookie_grades`
  - *Pre-draft:* `combine_measurements`, `college_player_seasons`, `college_matches`

  `draft_picks` holds only 2010-2020. Later classes stay in separate files so
  they can't leak into the models (D52). Every column is explained in
  [docs/schema.md](docs/schema.md).
- **Tests ([`tests/`](tests)):** 132 `pytest` tests in 20 files. They run offline
  on made-up data and check the calculations (true shooting, grades,
  percentiles), name matching across sources, download retries and restarts,
  and that the pass rule finds a planted signal.
- **Decision log ([docs/decision-log.md](docs/decision-log.md)):** 77 numbered
  entries, each with the reason and often the options I turned down. Good
  ones to start with: the pass rule (D65) and the choice of salary source (D18).

## How this project was built
I wanted to see if I could build something that figures out the best player
to draft, based on each player's specific skillset. I also used the project
to learn data analysis. I set the research questions, chose the data sources
and which ideas to test or drop, approved the pass rule before the
mispricing tests were run, ran the NBA data downloads on my own laptop, and
decided on the conclusions.

I used Claude Code as a coding partner. It wrote most of the code, especially
where my own learning fell short. It also fact-checked results against the
data and found and fixed bugs. The choices and the reasons for them are in
the [decision log](docs/decision-log.md).

## Read more
- **[docs/README.md](docs/README.md): index of every write-up**, grouped
  as foundation (steps 1-5), findings, and next.
- [docs/decision-log.md](docs/decision-log.md): every choice and why.
- [docs/schema.md](docs/schema.md): what each database table holds.

## Quick start

You need Python 3.10 or newer (I use 3.13). On Windows, see
[docs/steps/01-setup.md](docs/steps/01-setup.md). Commands below are for
PowerShell; on Mac or Linux use `/` instead of `\`.

```powershell
# 0. Get the code
git clone https://github.com/quentinychen/nba_draft_analysis.git
cd nba_draft_analysis

# 1. A virtual environment (a private folder of packages for this project)
py -3.13 -m venv .venv
.venv\Scripts\activate

# 2. Install the packages
pip install -r requirements.txt

# 3. Run the offline tests (no internet needed)
pytest
```

There's no database to set up by hand. The first loader
(`load_draft_classes.py`) creates `data/nba_draft.db` and its tables from
`sql/schema.sql`.

### Rebuilding everything, in order
"Laptop" means it downloads from stats.nba.com, which only answers a home
computer. Everything else runs anywhere once the data is there.

| order | command | what it does | where |
|---|---|---|---|
| 1 | `python scripts\load_draft_classes.py` | 2010-2020 drafts + checks | laptop |
| 2 | `python scripts\load_salaries.py` | salaries and market verdict | anywhere |
| 3 | `python scripts\load_stats.py` | NBA season stats | laptop |
| 4 | `python scripts\grade_rookies.py` | baselines and grades | anywhere |
| 5 | `python scripts\find_signals.py` | analysis 1: early signals | anywhere |
| 6 | `python scripts\load_combine.py` | step 7: combine | laptop |
| 7 | `python scripts\load_college.py` | step 8: college stats | anywhere |
| 8 | `python scripts\team_context.py` | step 13: team records, coaches | laptop |
| 9 | `python scripts\watch_list.py` | steps 9 and 15: steal watch, 2021-25 picks | laptop |
| 10 | `python scripts\prospect_board.py` | step 10: prospect board (needs hand-saved files, see below) | laptop |
| 11 | `python scripts\shot_profile.py`, `age_at_draft.py`, `availability.py` | steps 11, 12, 14 | age: laptop; others anywhere |
| 12 | `python scripts\mispricing.py` | mispricing steps A-E | anywhere |
| 13 | `python scripts\wing_check.py` | wing check and board flags | anywhere |
| 14 | `python scripts\where_picks_came_from.py` | phase 2, step 0: where picks came from | anywhere |
| 15 | `python scripts\defense.py` | step 16: NBA defense tracking and on/off | laptop |
| 16 | `python scripts\consensus_pilot.py` | consensus big boards, 2020 pilot | anywhere |

**Hand-saved files for row 10:** barttorvik.com blocks scripts, so its 2024,
2025 and 2026 seasons are saved from a browser as
`data/raw/college_live/torvik_2024.csv` (then `_2025`, `_2026`). The exact
steps are in [step 10](docs/steps/10-prospect-board.md#real-results-laptop-run-2026-12-19).

Each script's top comment says what it needs and its options (most have
`--offline` to rebuild from saved downloads).

## Folder layout

```
app/        Streamlit web app (step 6, planned; today it only lists the draft picks)
data/       The SQLite database, raw downloads (data/raw/) and reports. Not committed.
docs/       Docs index, decision log, schema, step write-ups (steps/), analyses (analysis/) and charts (figures/)
reference/  Small hand-made corrections that are committed (e.g. name spellings)
scripts/    Things you run by hand (loaders, analyses, checks)
sql/        schema.sql: the database tables
src/nba_draft/  The project's Python code
tests/      Automated tests, run with `pytest`
```

## Data sources

- **Draft, stats, combine, standings:** stats.nba.com, through
  [nba_api](https://github.com/swar/nba_api).
- **Salaries and salary cap:** the published dataset at
  [gabriel1200/site_Data](https://github.com/gabriel1200/site_Data). I
  download it for personal analysis and don't republish it (D18).
- **College stats:** [BartTorvik](https://barttorvik.com), through the
  published [toRvik-data](https://github.com/andreweatherman/toRvik-data)
  copy for 2008-2023 and barttorvik.com's CSV export for 2024 onward (D43,
  D49, D56). Personal, non-commercial use; not republished.
