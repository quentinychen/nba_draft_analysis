# Step 8: College stats from BartTorvik

**Goal:** add what a player did in college, then answer the same question
as step 7: **which college numbers are consistent signs of a better NBA
career, beyond where he was picked?** This is the second piece of
pre-draft data, and the one that should matter most for spotting a bust
or a steal before he plays an NBA game.

## Where the data comes from (D43, D49)
[BartTorvik](https://barttorvik.com) has the best free per-player college
numbers, including box plus-minus split into offense and defense, all
adjusted for opponent strength. Quentin chose it (D43).

We don't download from barttorvik.com itself. The author of the toRvik R
package keeps a copy of Torvik's player-season files on GitHub
([toRvik-data](https://github.com/andreweatherman/toRvik-data)): three
files per season (advanced, box, shooting) from 2008 to 2023. They're plain
files on GitHub, so the download works from anywhere, cloud included, and
puts no load on Torvik's own site.

- **Seasons are named by the year they end:** 2015 = 2014-15, the last
  college season of a 2015 draftee.
- **The copy stops at 2023.** Players drafted in 2024 or later (Bennett
  Stirtz included) aren't in it. Looking them up would mean reading
  barttorvik.com directly from the laptop, as a later step.
- Same rules as our other sources: personal, non-commercial, downloaded
  once, raw files kept out of git, sources credited in the README.

## What gets stored
- **`college_player_seasons`:** every Division I player-season Torvik has,
  2008-2023 (75,704 rows), not only our picks, so prospects can be looked
  up later.
- **`college_matches`:** which Torvik player each of our college picks is.

## How picks are matched to Torvik players (D50)
Torvik has its own player IDs, not the NBA's, so we match by **name**,
after removing accents, punctuation and Jr./II/III/IV ("Kelly Oubre Jr."
= "Kelly Oubre"), among Torvik players who played in the 5 seasons up to
the draft. When two Torvik players share a name, we take the one Torvik
lists with the same NBA pick as ours, then the one who played more.
Torvik writes 9 names differently (Edrice Adebayo, Mohamed Bamba, Dewan
Huell...). Those are in `reference/college_aliases.csv`.

## How to run it (Windows, PowerShell or the VS Code terminal)
```powershell
git checkout main
git pull
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt     # adds pyarrow, which reads the .parquet files
pytest                              # 76 tests should pass
python scripts\load_college.py      # about a minute: 48 files, ~25 MB
```
The report is printed and saved to `data\college_report.txt`.

## Results (real data, 2026-12-19)
Run in the cloud on a copy of the laptop's database. **All 4 checks pass:**
- 75,704 player-seasons, 4,548-5,043 a season.
- **531 of 535 college picks matched (99%).** The 4 unmatched never played
  Division I: Enes Kanter and Ricky Ledo were ruled ineligible, Jay Scrubb
  played junior college, and Tornike Shengelia's "Georgia" is the country
  (a club), not the university.
- 526 of 531 played their last college season the spring of their draft.
- Torvik's own record of each player's NBA pick agrees with ours for
  **all 531**, which is strong evidence every match is the right person.

### The finding: teams price in college production too, except passing
Pick-adjusted correlation of the **final college season** with NBA
impact in seasons 3-6 (the same method as analysis 1 and step 7):

| college number | raw | pick-adjusted | 2010-15 | 2016-20 | consistent? |
|---|---|---|---|---|---|
| assist rate / turnover rate | 0.07 | **0.12** | 0.13 | 0.11 | **yes, the only one** |
| assist rate | 0.07 | 0.10 | 0.12 | 0.07 | no |
| box plus-minus | 0.25 | 0.08 | 0.12 | 0.04 | no |
| defensive BPM | 0.21 | 0.08 | 0.12 | 0.03 | no |
| steal % | 0.14 | 0.08 | 0.10 | 0.05 | no |
| recruiting score | 0.21 | -0.01 | | | no |
| class (freshman to senior) | **-0.33** | 0.01 | | | no |
| true shooting % | 0.08 | 0.00 | | | no |

What it means:
- **Raw, college numbers matter a lot.** Freshmen do much better than
  seniors (-0.33), and BPM, recruiting rank and defensive BPM all go with
  a better career. **But all of it disappears once you know the pick:**
  teams already draft on age, BPM and pedigree. Same story as draft age in
  analysis 1 and the combine in step 7.
- **The one thing teams under-value is ball security in passing:** players
  who assisted a lot relative to their turnovers beat their draft slot in
  both halves of the drafts. That's the Brunson (2.16 in his last year at
  Villanova), Fultz and Bane profile, and it matches analysis 1, where
  early NBA assist % also beat the pick. It's a small effect (0.12), so it
  nudges rather than decides.
- **Hints, not findings** (inside one part of the draft only, so noisier):
  - **Second round: defensive BPM 0.17.** Draymond Green's last Michigan
    State season had a DBPM of 5.1, among the best of any pick in our data,
    and he went 35th. College defense may be under-rated late in drafts.
  - **Lottery: FT% 0.15.** Busts like Okafor (51% FT), Josh Jackson
    (57%), Fultz (65%) and Bennett (70%) shot poorly from the line. It's
    the classic "can his shot develop?" signal, and analysis 1 found FT% in
    the NBA too.

### Spot check
| player | pick | college BPM | DBPM | AST/TO | FT% | how it went |
|---|---|---|---|---|---|---|
| Anthony Bennett | 1 | 8.2 | 2.3 | 0.54 | .70 | bust |
| Jahlil Okafor | 3 | 9.5 | 2.3 | 0.52 | .51 | bust |
| Harrison Barnes | 7 | 6.0 | 1.7 | 0.51 | .72 | long career, max deal |
| Mikal Bridges | 10 | 12.0 | 3.6 | 0.97 | .85 | star role player |
| Jalen Brunson | 33 | 9.5 | 1.6 | 2.16 | .80 | star |
| Draymond Green | 35 | 11.0 | 5.1 | 1.23 | .72 | star |

## Where this leaves the project
Pre-draft numbers (body or college) mostly tell you what teams already
know. **What separates steals from busts shows up after the draft, in
the first two NBA seasons** (analysis 1: PIE, minutes, TS%, plus-minus,
FT%), plus a small passing edge you can see in college.

Possible next steps:
- **Build a "steal watch" view** that combines the pre-draft passing and
  FT% hints with the early NBA signals, for players in their first two
  seasons (e.g. the 2024-2025 classes).
- **Add the 2024-2026 college seasons** from barttorvik.com directly
  (laptop) so current prospects like Bennett Stirtz can be looked up.
- **NBA defensive tracking** (on/off, defended FG%, hustle) from the data
  plan, for the defense the box score still misses.
- **The Streamlit app** to put it all in one place.
