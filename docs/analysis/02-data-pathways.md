# Analysis 2: which new data to add next, and in what order

**Status (2026-12-20):** done except NBA defensive tracking (option A),
which carries on as source 1 of the [new data plan](06-new-data-plan.md).
Combine became step 7 and college became step 8.

**Question (Quentin, 2026-12-19):** what else is there to do? Can we get
defensive stats and other stats that aren't in the box score? He found a
list of sources (NBA tracking endpoints in nba_api, CollegeBasketballData,
BartTorvik, a Kaggle college dataset) and asked for each one to be
evaluated before anything is built.

This is a plan, not code. Nothing here has been downloaded yet.

## Why we want more data
[Analysis 1](01-early-signals.md) found two holes:

1. **Defense is invisible.** Role players like Harrison Barnes, KCP and
   Avery Bradley got big minutes and big contracts, but steals, blocks and
   defensive rating didn't separate them from players who washed out.
   Draymond Green's early numbers missed him completely.
2. **We can only judge a player after 2 NBA seasons.** To say anything
   about a prospect like Bennett Stirtz *before* he plays, we need numbers
   from before the draft: body measurements and college stats.

## How to read the coverage column
Our drafts are 2010-2020. Analysis 1 judges each player on his **first 2
NBA seasons**, which for these drafts run from 2010-11 to about 2022-23.
A source that starts in 2016-17 only covers the early seasons of the
2016-2020 drafts: 5 of our 11 classes, about 200 of the 438 players.
Fewer players means less trustworthy correlations.

## The options

### A. NBA defensive and on/off data (nba_api, same source as step 4)
Free, no key, same terms as the stats we already pull from stats.nba.com
(fine for a personal, non-commercial project; don't republish the raw
files). It must run on the laptop, like step 4.

| endpoint | what it adds | seasons | covers our drafts' early seasons | calls |
|---|---|---|---|---|
| `TeamPlayerOnOffSummary` | how the team's defense and net rating change when he sits. Better than "defensive rating", which is mostly the team | all of ours (to confirm with one test call) | all 11 drafts | 1 per team per season: ~480, about 30 min at our 3-second pause |
| `LeagueDashPtDefend` | opponents' FG% when he's the closest defender, versus their normal FG%. Also the rim-protection version (shots within 6 feet) | from 2013-14 (camera tracking started then) | 2013-2020 drafts (8 of 11) | 1 per season per shot type: ~30 |
| `LeagueHustleStatsPlayer` | deflections, contested shots, charges drawn, loose balls, box outs | from 2016-17 for the regular season (2015-16 was playoffs only); box outs from 2017-18 | 2016-2020 drafts (5 of 11) | 1 per season: ~10 |
| `LeagueSeasonMatchups` | who he guarded, possession by possession | from 2017-18 | 2017-2020 drafts only | thousands: one per player or team-season |
| `LeagueDashLineups` | 5-man lineup ratings | all seasons | | many calls, and lineups are hard to credit to one player |

**Verdict:** worth doing. On/off covers every draft and is the best shot
at catching a Draymond. Defended FG% and hustle stats cover fewer drafts
but are the most direct "defense the box score misses". Skip matchups and
lineups for now: too few of our drafts, too many calls, and hard to turn
into one number per player.

**Honest expectation:** defensive tracking numbers are noisy from one
season to the next. They may only add a little. But "they didn't help"
would also be a real finding.

### B. Draft combine measurements (nba_api `DraftCombinePlayerAnthro`)
Height with and without shoes, wingspan, standing reach, weight, hand
size. The drills version (`DraftCombineStats`) adds vertical jump, lane
agility and sprint.

- **Seasons:** every combine since 2000-01, so all 11 of our drafts.
- **Calls:** 1 per draft year: 11 for measurements, 11 for drills.
- **Terms:** same as step 4.
- **Catch:** not every player attends. Many international picks (Jokić,
  Giannis) and some top picks skip it or skip the drills. Their rows will
  be blank, and the blanks aren't random.
- **Joins:** carries the NBA player ID, so it matches our tables directly.

**Verdict:** the cheapest useful step on the whole list: an evening's
work. It helps both questions. For prospects it's real pre-draft data.
For the NBA analysis it gives size, so we can tell wings from bigs
(wingspan is the classic defensive-wing signal).

### C. College stats

| source | what it is | seasons | terms | effort |
|---|---|---|---|---|
| [CollegeBasketballData.com](https://collegebasketballdata.com) (`cbbd` Python package) | player season stats, team ratings, play-by-play; lineups from 2023-24 | player season stats 2004-05 to 2024-25 (their data guide), so every one of our drafts | **clear and friendly**: personal and even commercial analysis allowed; you may not republish the raw data as a dataset; attribution appreciated. Free API key, 1,000 calls a month | medium-high |
| BartTorvik (barttorvik.com) | the best free college player numbers: per-player BPM, defensive BPM, usage, rates, adjusted for opponent strength | player data from about 2008 | **no published terms found.** Quentin chose to use it (D43) | medium-high |
| Kaggle "College Basketball Dataset" (Andrew Sundberg, `cbb.csv`) | **team-level only** (one row per team per season: adjusted offense/defense, wins, tournament result), not players | about 2013-2023 | check the license on the Kaggle page | low, but it only gives team strength |

**The hard part for any college source** is joining college players to
NBA players. College data has no NBA player ID, so we match by name +
school + draft year, with a hand-fix file like `reference/name_aliases.csv`
from step 3. Expect a couple of evenings for that.

**The gap no college source fills:** international players. Jokić,
Giannis, Gobert and Schröder were all drafted from overseas, and none of
these sources has their pre-draft stats. A pre-draft model would have to
handle them separately or leave them out. That matters, because several
of the biggest steals in our data are international picks.

**Verdict (decided by Quentin, 2026-12-19): use BartTorvik for college
player stats.** It has the best free per-player college numbers,
including defensive BPM, which is the closest thing to a college
defensive number. Its player data starts around 2008, so it covers every
one of our drafts. It publishes no terms of use, so we keep it to what this
project already does with every source: personal, non-commercial use,
download each season once and politely (pauses between requests), keep the
raw files in `data/` (not committed), and credit barttorvik.com in the
README. barttorvik.com isn't on the cloud network's allowed list, so the
download runs on the laptop like step 4. CollegeBasketballData stays the
backup if Torvik's files change or disappear. Use Sundberg's team data
only if we want strength of schedule, and only if its license allows.

One correction to the list Quentin found: the Sundberg dataset is team
data, not player data, so it can't give a player's college numbers on
its own.

### D. A published copy of the NBA defensive tracking (gabriel1200/site_Data)
The GitHub dataset we already use for salaries (D18) also has defended FG%
and rim defense from 2013-14, with NBA player IDs. It's a shortcut for
part of A, but it's a hobbyist's copy of NBA.com data. Pulling from
nba_api ourselves is the primary source and only about 30 calls, so we'd
use this only as a cross-check.

### E. Step 6: the Streamlit app
No new data. A small website on the laptop where you pick a draft class
or a player and see his grades, his early signal score, and how he
compares with his pick slot. It turns steps 1-5 and analysis 1 into
something you can show people. Medium effort. Each new data source above
then becomes a new column or chart in the app, rather than a new report
to read.

## Recommended order

| order | what | why this order | rough effort |
|---|---|---|---|
| 1 | **B. Combine measurements** | cheapest; all 11 drafts; helps both questions; gives size so wings and bigs can be compared fairly | 1 evening, 22 calls |
| 2 | **A. On/off + defended FG% + hustle** | goes straight at the defense hole found in analysis 1; re-run analysis 1 with them added | 2-3 evenings, ~520 calls (~40 min on the laptop) |
| 3 | **E. Streamlit app** | everything so far in one place, before the biggest data job | 2-3 evenings |
| 4 | **C. College stats from BartTorvik** (CollegeBasketballData as backup) | needed for judging prospects before the draft; the most work (name matching) | 3-4 evenings |
| later | Matchups, lineups, Sundberg team strength | add only if steps 1-4 leave a clear gap | |

Steps 1 and 2 are swappable: if the defense question is what you're most
curious about, start with 2.

## Each source should still pass the checks from earlier steps
Before trusting any new source: does it carry the NBA player ID (or how
do we match it)? How many of our 660 picks does it cover? Do a few
players we know look right (Draymond's deflections, Gobert's rim
defense)? Each loader would come with a data-quality report like steps
2-5.
