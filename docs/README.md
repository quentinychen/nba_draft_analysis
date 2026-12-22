# Docs index

The project's write-ups, grouped by what part of the story they tell.
Files keep their original names and numbers (scripts and older docs link
to them), so the step numbers are in the order the work was done, not
the order you'd read it.

**Reading order if you're new:** the [project README](../README.md)
(thesis and findings) → [step 5](steps/05-grades.md) (how a pick is
graded) → [analysis 1](analysis/01-early-signals.md) and
[step 15](steps/15-team-adjusted-minutes.md) (the result that works) →
[mispricing results](analysis/04-mispricing-results.md) (the pre-draft
tests that failed) → [the new data plan](analysis/06-new-data-plan.md).

## Reference
| doc | what's in it |
|---|---|
| [decision-log.md](decision-log.md) | every choice (D1, D2, ...) and why, newest at the bottom |
| [schema.md](schema.md) | what each database table holds |
| [figures/](figures) | the README's charts, drawn by `scripts/make_figures.py` |

## 1. Foundation: the data and the grades (steps 1-5)
Building the database: who was drafted, what they were paid, what they
produced, and how each pick compares with its slot.

| doc | what it did |
|---|---|
| [steps/01-setup.md](steps/01-setup.md) | Python, nba_api, SQLite; Windows setup notes |
| [steps/02-draft-data.md](steps/02-draft-data.md) | 660 picks, 2010-2020, with data checks |
| [steps/03-salaries.md](steps/03-salaries.md) | rookie deals and the market verdict (second contract) |
| [steps/04-production.md](steps/04-production.md) | 3,578 player-seasons of box score and advanced stats |
| [steps/05-grades.md](steps/05-grades.md) | per-pick baselines; production, market and value grades |

Step 6 (the Streamlit app) is still a placeholder page: see "Next" below.

## 2. Findings: what predicts a good player
### After the draft: the result that works
| doc | finding |
|---|---|
| [analysis/01-early-signals.md](analysis/01-early-signals.md) | PIE, minutes, TS%, plus-minus and FT% in the first 2 seasons predict seasons 3-6 better than the pick |
| [steps/09-watch-list.md](steps/09-watch-list.md) | the early score holds up on 2021-23 players it never saw (+0.53); steal watch and bust warnings |
| [steps/13-team-context.md](steps/13-team-context.md) | team record and coaching changes don't matter beyond the pick, but bad teams hand rookies minutes |
| [steps/15-team-adjusted-minutes.md](steps/15-team-adjusted-minutes.md) | adjusting minutes for team quality improves the early score (+0.58 / +0.70 beyond the pick) |

### Before the draft: mostly priced in (negative results)
| doc | finding |
|---|---|
| [analysis/02-data-pathways.md](analysis/02-data-pathways.md) | the first data plan (combine, college, defense); done except defense tracking |
| [steps/07-combine.md](steps/07-combine.md) | no body measurement predicts a career once the pick is known |
| [steps/08-college.md](steps/08-college.md) | only assist-to-turnover beats the slot in both halves |
| [steps/10-prospect-board.md](steps/10-prospect-board.md) | a college-only prospect score agrees with the draft order but doesn't beat it |
| [steps/11-shot-profile.md](steps/11-shot-profile.md) | shot profile is priced in; wing FT% is a tie-breaker |
| [steps/12-age-at-draft.md](steps/12-age-at-draft.md) | younger is better but priced in |
| [steps/14-games-missed.md](steps/14-games-missed.md) | missing college games doesn't predict busts |
| [analysis/03-mispricing-plan.md](analysis/03-mispricing-plan.md) | the plan to find who beats his slot (steps A-G) |
| [analysis/04-mispricing-results.md](analysis/04-mispricing-results.md) | steps A-E: only wings 6-6 to 6-8 pass |
| [analysis/05-wing-check.md](analysis/05-wing-check.md) | the wing model isn't confirmed on 2021-24 wings; 5 board wings marked "look closer" |

## 3. Next: new data, from wherever players come from
| doc | status |
|---|---|
| [analysis/06-new-data-plan.md](analysis/06-new-data-plan.md) | **current plan**: NBA defensive tracking, consensus boards, international leagues, G League; each tested the same way (D65, D69) |
| [analysis/07-where-picks-came-from.md](analysis/07-where-picks-came-from.md) | **step 0 done**: 113 international picks (half in 3 leagues) miss their slot more often than college picks; only defense tracking and consensus boards can pass the coverage gate |
| [steps/16-defense.md](steps/16-defense.md) | **step 16 (source 1), done**: NBA defense tracking and on/off don't improve the outcome or the early score; plus-minus already carries what on/off adds |
| [analysis/08-consensus-pilot.md](analysis/08-consensus-pilot.md) | **source 2 pilot (2020), done**: the real pick (+0.57) beat the experts' consensus (+0.52) and stat models (+0.39); nothing beyond the pick |
| Step 6: Streamlit app | not started; a placeholder page in `app/` |
