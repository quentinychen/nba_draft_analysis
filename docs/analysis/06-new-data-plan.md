# Plan 6: new data that could find good players wherever they come from

**Status:** approved 2026-12-20. Step 0 is done
([07-where-picks-came-from.md](07-where-picks-came-from.md)): NBL and G League
can't be tested on 2010-2020, and EuroLeague/EuroCup alone would be
exploratory. Step 1 (NBA defense, [step 16](../steps/16-defense.md)) is done: no
improvement to the outcome or the early score. Step 2's 2020 pilot
([08-consensus-pilot.md](08-consensus-pilot.md)) is done: the pick beat the
public consensus, with nothing beyond the pick.

## The thesis this plan starts from
After fifteen steps and three analyses, the project can defend one clear
statement:

> **The NBA draft is an efficient market for public pre-draft information.
> Its mistakes become visible only after players play: the first two NBA
> seasons correct the pick.**

The evidence, in short (details in the [README](../../README.md) and the
docs index, [docs/README.md](../README.md)):

| hypothesis | verdict |
|---|---|
| H1. Pick position sets value per dollar | **supported**: picks 11-30 give the most per dollar ([step 5](../steps/05-grades.md)) |
| H2. Public pre-draft numbers (college, combine, age, shot profile, games missed) predict who beats his slot | **rejected**: about 0 beyond the pick, in both halves ([steps 7-14](../README.md), [mispricing A-E](04-mispricing-results.md)) |
| H3. The first two NBA seasons, adjusted for team quality, predict the career better than the pick | **supported**: +0.58 / +0.70 beyond the pick, and +0.53 on 2021-23 players it never saw ([step 15](../steps/15-team-adjusted-minutes.md), [step 9](../steps/09-watch-list.md)) |
| H4. Some narrow profile is mispriced before the draft | **unresolved**: wings 6-6 to 6-8 passed on 2010-20 but not on 2021-24 ([wing check](05-wing-check.md)) |

**The open question for this plan:** everything we tested before the draft
came from the same public places that NBA teams also read (college box
scores, the combine). Is there **other** data, from places our tests never
looked, that adds something **beyond the pick**? Three gaps stand out:

1. **Players who didn't go to college.** 118 of our 660 picks (18%) came
   from international clubs, and 5 from high school or prep. None of our
   pre-draft tests could see them, yet several of the biggest steals are in
   that group (Jokić #41, Giannis #15, Gobert #27).
2. **Defense.** Our outcome score leans on PIE, which rewards rebounding
   bigs and misses perimeter defense (step 5). A Draymond or a Mikal Bridges
   is under-rated by the very number we grade on.
3. **What experts thought.** The pick is one team's choice on one night. A
   consensus big board says where the public ranked a player. A player who
   slid far past his consensus rank is a natural place to look for a
   mistake, and boards rank **everyone**, college or not.

## How every new source will be tested (unchanged from D65)
The same honest test as steps A-E, so the results can be compared:

1. **Train on one half of the drafts, test on the other** (2010-15 to
   2016-20, then the other way round).
2. **Pass = +0.10 or more "beyond the pick" in both directions,** or the
   flag test (top or bottom 10% beat or miss their slot by 10+ percentile
   points in both halves).
3. **A last check on new players** (2021-2024 classes) against the
   team-adjusted early score, as in the wing check (D66).

Two additions for this plan (decision D69):

- **A coverage gate before any test.** First count how many 2010-2020
  picks the source actually covers. With about 60 players per half, chance
  alone moves a correlation by roughly ±0.13 (one standard error is about
  1 divided by the square root of the sample size), which is bigger than
  our +0.10 pass line. So a source that covers **fewer than about 100
  picks** with outcomes is written up as **"exploratory"**: we look, we
  report a luck range (as in the wing check), but we don't call it a pass.
- **Test pooled and alone.** International stats only exist for
  international players, so the main test is: does adding the new number
  to the existing model for all 660 picks raise "beyond the pick"? The
  group-only result is reported too, with its luck range.

## The candidate sources

How to read the "reachable" column: the cloud computer that does most of
the building can reach only a list of allowed sites (GitHub, PyPI and a
few others). stats.nba.com answers only from Quentin's laptop. Some sites
block scripts entirely, as barttorvik.com did in step 10.

### 1. NBA defensive tracking and on/off (nba_api)
- **What it adds:** how a player's team defends with him on vs off the
  floor (`TeamPlayerOnOffSummary`, every season), opponents' shooting when
  he's the closest defender (`LeagueDashPtDefend`, from 2013-14), and hustle
  stats such as deflections and contests (`LeagueHustleStatsPlayer`, from
  2016-17). Scoped in detail in [analysis 2](02-data-pathways.md#a-nba-defensive-and-onoff-data-nba_api-same-source-as-step-4).
- **Two uses:** (a) a **better outcome score** that sees defense, so every
  past test can be re-run on a fairer target; (b) a **defense piece in the
  early-NBA score** for the steal watch.
- **Pre-draft?** No. It applies to anyone once they play in the NBA, which
  is exactly the "no matter where he comes from" tool H3 says works.
- **Free / terms:** same source and terms as step 4 (personal,
  non-commercial; we don't republish the files).
- **Reachable:** laptop only (stats.nba.com), about 520 calls, about 40
  minutes at our 3-second pause.
- **Coverage:** every 2010-2020 pick who played; tracking from the 2013
  drafts, hustle from the 2016 drafts.
- **Effort:** medium (2-3 sessions).
- **How we test it:** (a) does the new outcome score agree with the
  market (second contracts, D24) better than the PIE-based one? (b) re-run
  the step 15 early-score test with a defense piece added; pass if it beats
  +0.58 / +0.70 beyond the pick in both halves. (c) re-run mispricing A-E on
  the new outcome.

### 2. Consensus big boards and mock drafts
- **What it adds:** where experts ranked each prospect before the draft.
  The number to test is **"slide" = pick minus consensus rank**. Did players
  teams passed on (big slides) beat their slot? This is the one source that
  covers college, international and G League players alike.
- **What exists (searched 2026-12-20):**
  - No free, published historical dataset of consensus ranks for 2010-2020
    turned up.
  - A 2020-only compilation of about 100 prospects across many mock drafts
    and analysts' boards, shared as a [GitHub gist](https://gist.github.com/benjaminrobinson/e9b4b259dfe5026174fcc961e3eb89c5)
    (data credited to Jesse Fischer). One year only: good for a pilot.
  - An academic paper built a dataset of NBA mock drafts from 2009 onward
    ([Improving the Aggregation and Evaluation of NBA Mock Drafts](https://arxiv.org/abs/2310.16813),
    Journal of Quantitative Analysis in Sports) but doesn't link the data.
    We could ask the authors for it.
  - Published boards and final mock drafts exist each year on sites such as
    NBADraft.net and ESPN. Their terms would need checking before any
    script touches them; copying one final ranking per year by hand (about
    11 pages per source) is the fallback, as with the Torvik 2024-26 files.
- **Free / terms:** depends on the source; check before collecting.
- **Reachable:** none of these sites are on the cloud's allowed list, so
  collection is by hand or on the laptop.
- **Coverage:** in principle every first-round pick and most second-rounders;
  boards usually rank 60-100 players.
- **Effort:** medium for a by-hand collection; small for the 2020 pilot.
- **How we test it:** the D65 test with "slide" (and consensus rank)
  added to the pick. A pass would mean teams' private information is worse
  than the public board's, which would contradict part of the thesis.
  "No" is the expected answer, and still worth knowing.

### 3. International league stats
Where did the 118 international picks play? The plan starts with a quick
count from our own `draft_picks.organization` column (step 0 below), because
the answer decides which leagues are worth the trouble.

| source | what it covers | free / terms | reachable | verdict |
|---|---|---|---|---|
| **EuroLeague and EuroCup official API** (`api-live.euroleague.net`, through the MIT-licensed [euroleague-api](https://pypi.org/project/euroleague-api/) Python package) | box scores, player season stats, shots and play-by-play for Europe's top two club competitions | free, no key; unofficial use with no published terms, like nba_api. Personal, non-commercial, not republished | not on the cloud's allowed list: laptop | **first international source to try**: official, free, has player IDs and season stats. Only covers prospects at Europe's biggest clubs (e.g. Dončić), so the coverage count matters |
| **NBL Australia** ([nblR](https://cran.r-project.org/web/packages/nblR/index.html), an R package on CRAN) | player box scores from 2015-16 | free; R, not Python, so we'd read its published data files or run R once | needs checking | **later**: the "Next Stars" route (LaMelo Ball, Josh Giddey) is mostly after 2019, so almost no 2010-2020 picks. Useful for the 2021+ check only |
| **G League** (stats.nba.com with the G League ID, through nba_api) | box and advanced stats, same format as step 4 | same terms as step 4 | laptop | **later**: before the draft it covers only G League Ignite (2021-2024 drafts: Jalen Green, Kuminga, Scoot Henderson). Most of its value is after the draft, for two-way players, where H3's early score already works |
| **FIBA youth events** (U16-U19 World Cups and European championships) | box scores for nearly every prospect, college or international, at age 16-19: the one common yardstick | the FIBA data API (GDAP) is only for federations and FIBA partners, so it's out. Per-game PDFs on reports.fiba.basketball are public but would need terms checking and PDF reading | laptop, by hand | **maybe, later**: big effort, but it's the only source that puts Americans and Europeans on the same court |
| Basketball-Reference international pages | many leagues | Sports Reference rules out automated collection (the reason we rejected it in step 3) | | **no** |
| RealGM, Eurobasket.com, Proballers | the widest international coverage | no terms we could rely on for automated use (Eurobasket.com is a paid service) | | **no**, except looking up a single player by hand |

- **The hard part:** turning a stat line from Serbia's league into
  something comparable with one from the NCAA. A first, honest version
  doesn't try: it ranks each player **within his own league and age**
  (percentile of per-minute production among players his age), and tests
  that percentile like any other number.
- **Effort:** large. Name matching (no shared player IDs), one loader per
  league, and the coverage gate will probably make it "exploratory".

### 4. College data we haven't used (CollegeBasketballData.com)
- **What it adds:** college play-by-play and lineups, which could give a
  college on/off number (defense again).
- **Free / terms:** clearest terms of any source (free key, 1,000 calls a
  month, personal and commercial analysis allowed, no republishing).
- **Why it's last:** college players are the group the draft prices best
  (H2). New college numbers are the least likely to add anything. Lineups
  start in 2023-24 only.

## Recommended order (D70)

| order | what | why this order | effort |
|---|---|---|---|
| 0 | **Coverage count** (no downloads): where the 118 international and 5 prep picks played, from our own database | tells us which leagues matter and whether any source can pass the coverage gate | under an hour |
| 1 | **NBA defensive tracking and on/off** (source 1) | improves the outcome every other test is graded on; strengthens H3, the result that works for players from anywhere; cheapest new data (same source, same terms) | 2-3 sessions, laptop |
| 2 | **Consensus boards: the 2020 pilot, then a by-hand collection** (source 2) | the only new data that covers every prospect, whatever his route; tests the thesis head on | pilot 1 session; full 2-3 |
| 3 | **EuroLeague / EuroCup** (source 3) | the official, free international source; first real look at the "Jokić gap" | 2-3 sessions, laptop |
| 4 | **G League and NBL** | mostly 2021+ players; a check, not a test | 1-2 sessions each |
| later | FIBA youth events; CollegeBasketballData | most effort or least expected gain | |

The Streamlit app (roadmap step 6) can wait until step 1 or 2 gives it
something new to show, or come first if Quentin would rather show the
current results.

## What each outcome would mean
- **Something passes:** a real edge beyond the pick, and a new piece of
  the pre-draft board.
- **Nothing passes:** the thesis gets stronger. The draft is efficient even
  with data from outside the college pipeline, and the place to win is
  the first two NBA seasons (keep, sign or trade for players the draft got
  wrong).
- **Coverage too small to test:** we say so, report what we saw as a lead,
  and keep the loader so the 2021+ classes can be added as they mature.

## Sources checked for this plan (2026-12-20)
- euroleague-api Python package: <https://pypi.org/project/euroleague-api/>, <https://github.com/aimon7/euroleague-api>
- 2020 consensus ranks gist: <https://gist.github.com/benjaminrobinson/e9b4b259dfe5026174fcc961e3eb89c5>
- Mock drafts paper: <https://arxiv.org/abs/2310.16813>
- nblR (NBL Australia) on CRAN: <https://cran.r-project.org/web/packages/nblR/index.html>
- FIBA GDAP terms (federations and partners only): <https://gdap-portal.fiba.basketball/terms-of-services>
- Sports Reference data use: <https://www.sports-reference.com/data_use.html>
