# Consensus big boards: the 2020 pilot

**Plan:** [06-new-data-plan.md](06-new-data-plan.md), source 2. **Status:**
pilot done 2026-12-20 (exploratory: one draft). **Run it** (any computer,
seconds, one small download the first time):

```powershell
python scripts\consensus_pilot.py
```

## The question
The pick is one team's choice on one night. A consensus big board says
where the public experts ranked a player. If a player who **slid** past
his consensus rank (or was taken well ahead of it) beats or misses his
slot, the gap between pick and board adds something beyond the pick. It's
also the only new data that ranks every prospect, whatever route he took
to the draft.

## The data
No free, published set of consensus ranks for 2010-2020 turned up (see the
plan). For 2020 there's one public compilation: 142 prospects ranked by 18
sources, shared as a [GitHub gist](https://gist.github.com/benjaminrobinson/e9b4b259dfe5026174fcc961e3eb89c5)
(data credited to Jesse Fischer):
- **6 mock drafts** (Chad Ford, NBADraft.net, ESPN, John Hollinger, The
  Ringer, Tankathon);
- **5 analysts' big boards** (Ford, DeanOnDraft, DraftExpress, Hollinger,
  The Ringer);
- **7 stat models** (ESPN Stats & Info, Kevin Pelton, and others).

The script reads the table off the gist's page (the page shows the CSV as
a table) and saves `data\raw\consensus\consensus_2020.csv`. It's not
committed and not republished.

## How the ranks are built (D75)
- **Expert consensus** = the 11 mock drafts and boards; **model
  consensus** = the 7 stat models, kept separate because they're built
  from the same kind of public stats our own tests already used.
- A prospect a source didn't rank counts as one place past that source's
  last rank. The ranks are averaged and re-ranked 1, 2, 3...
- **Slide** = actual pick minus expert rank. +20 means he went 20 spots
  later than the experts had him.
- 59 of the 60 picks matched by name. Jay Scrubb (#55) was on no board.

## Results (real data, 2020 draft, years 3-6 = 2022-23 to 2025-26)

| ranking | with NBA impact, years 3-6 | beyond the pick | luck range (middle 90%) |
|---|---|---|---|
| **actual pick** | **+0.57** | | |
| expert consensus | +0.52 | +0.08 | -0.15 to +0.33 |
| stat-model consensus | +0.39 | -0.05 | -0.27 to +0.20 |
| slide (fell past experts) | | -0.13 | -0.35 to +0.10 |

**Fell furthest past the experts:** Paul Reed (#58, experts had him 37th;
beat his slot by 48 points), Nico Mannion (#48 vs 29th; -21), R.J. Hampton
(#24 vs 13th; -12), Isaiah Joe (#49 vs 38th; +45), Tyrell Terry (#31 vs
22nd; -38).

**Taken furthest ahead of the experts:** Vít Krejčí (#37 vs 95th; +17),
Immanuel Quickley (#25 vs 49th; +34), Nick Richards (#42 vs 61st; +34),
Saben Lee, CJ Elleby, Marko Simonović, Udoka Azubuike (mixed).

### What it means
- **The teams beat the public.** The real draft order (+0.57) predicted
  careers better than the experts' consensus (+0.52), and much better than
  the stat models (+0.39). That fits the thesis: public information is
  already in the pick, and the teams know a little more.
- **Nothing passes beyond the pick,** and with 60 players the luck ranges
  run from clearly negative to clearly positive, so this can't be a pass
  or a fail (D69). The leaning is that **players teams reached for did a
  bit better** (slide -0.13): when a team goes against the board, it
  usually knows something.
- **The stat models did worst.** That's the same lesson as steps 7-14,
  from people who build these models for a living.

### Is it worth collecting 2010-2019 by hand?
To pass the coverage gate we'd need about 5 more drafts (300+ players),
copied by hand from archived boards (no free dataset exists, and the
archive sites aren't reachable from the cloud). The pilot gives no sign of
a big edge: the board does slightly worse than the pick, and the
"against the board" leaning points toward the teams being right. My
recommendation is to **stop here** unless we want the extra years to make
"teams beat the board" a firm result rather than a one-draft hint.

**Decision (Quentin, 2026-12-20): stop here.** Consensus boards stay a pilot
result; no more years will be collected by hand.
