# Step 7: Draft combine measurements

**Goal:** add what teams measure before the draft (height, wingspan,
reach, weight, vertical, agility, sprint), then answer Quentin's question:
**which of these are consistent signs of a better career, and from there,
of production?** This is the first piece of pre-draft data, so it's the
first step toward judging a prospect like Bennett Stirtz before he plays.
(College stats from BartTorvik come next, D43.)

## Where the data comes from
stats.nba.com's draft combine pages, through nba_api's
`DraftCombineStats` endpoint. One download per combine gives every
attendee's measurements *and* athletic drills. Same source and terms as
step 4. Free, no key, but **it only answers home computers**, so this runs
on the laptop.

We download 2009 to 2026 (18 downloads, about a minute):
- 2010-2020 are the combines for our drafts.
- 2009 catches anyone measured a year early.
- 2021-2026 aren't used yet, but they're cheap, and they mean current
  prospects are already in the database when we want them.

## What gets measured (all in `combine_measurements`)
| column | what it is | why it might matter |
|---|---|---|
| height_wo_shoes | height, barefoot, inches | position; size |
| wingspan | fingertip to fingertip | longer arms contest more shots: the classic "defensive wing" number |
| standing_reach | how high he reaches flat-footed | for bigs, how close to the rim he is without jumping |
| weight, body_fat_pct | | strength, conditioning |
| hand_length, hand_width | | ball control, rebounding |
| standing_vertical, max_vertical | jump with no step / running start | explosiveness |
| lane_agility_time | timed shuffle around the lane; lower is better | lateral quickness: staying in front of a driver |
| three_quarter_sprint | baseline to the far free-throw line; lower is better | straight-line speed |
| bench_press | reps of 185 lb | strength |

We also work out two combined numbers:
- **ape index** = wingspan minus height. +4 inches means arms 4 inches
  longer than he is tall.
- **max touch** = standing reach + max vertical: how high he actually gets.

The shooting drills are left in the raw files for now.

## Things to know before reading the results
- **Not everyone attends.** Many top picks skip the drills (or the whole
  combine), and most international players aren't there at all: Jokić and
  Giannis have no combine numbers. Those blanks aren't random, so results
  describe "players who attended", not every pick.
- **A combine is matched to a player by his NBA ID**, which the combine
  data carries, so no name matching is needed (unlike college stats).
- **Some players attend twice** (go back to school, come back next year).
  We use the latest combine held no later than his draft (D45).
- **Every pick who attended counts**, including players who never played
  an NBA minute. A pre-draft number should help predict exactly those busts.
- **Small groups are noisy.** We tested the whole pipeline on *made-up
  random numbers* first. Pure noise produced correlations of up to 0.30
  inside the size groups (about 120-220 players each) and up to 0.12 in
  each half of the drafts. So a correlation needs to be bigger than that,
  and **consistent across both halves**, before we believe it (D46).

## How to run it (Windows, PowerShell or the VS Code terminal)
From the repo folder:
```powershell
git checkout main
git pull                                  # get the step 7 code
.\.venv\Scripts\Activate.ps1              # prompt starts with (.venv)
pytest                                    # 70 tests should pass
python scripts\grade_rookies.py           # if you haven't since step 5 (a few seconds)
python scripts\load_combine.py            # about a minute: 18 downloads, 3 s apart
```
If a download fails, run the same command again: years already saved are
skipped. `--offline` rebuilds from the saved files without downloading.
The report is printed and saved to `data\combine_report.txt`.

## What the report shows
1. **Data checks:** every 2010-2020 combine has 40+ players; 80%+ of
   matched picks measured in their draft year (this also confirms we read
   the NBA's season labels right); over half of first-rounders attended;
   no impossible measurements.
2. **Spot check:** a few players we know (Gobert's wingspan should be
   huge; Jokić and Giannis should be blank).
3. **Each measurement vs later career** (seasons 3-6 after the draft):
   minutes, impact minutes and second-contract size, raw and
   pick-adjusted, the same method as [analysis 1](../analysis/01-early-signals.md).
4. **Which are consistent:** each half of the drafts separately, flagged
   `consistent` when the sign matches and it's 0.10+ in both halves.
5. **By size group** (guards under 6'4", wings 6'4"-6'8", bigs 6'8"+):
   whether, say, wingspan matters for wings but not guards.

## Results
Not run on real data yet. Once Quentin runs it, the results and what they
mean go here, and the consistent measurements get combined with analysis
1's early production numbers.
