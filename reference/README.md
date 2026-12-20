# reference/

Small, hand-made files that the code reads. Unlike `data/`, this folder **is**
committed to git, because these are our own corrections rather than
downloaded data, and they need to survive a fresh clone.

## name_aliases.csv

The salary source sometimes spells a player's name differently from the NBA,
and leaves the NBA player ID blank on those rows, so the code can't link them
automatically. Each line here says "this spelling is this player".

| source_name | player_id | why |
|---|---|---|
| Enes Kanter | 202683 | changed his name to Enes Freedom in 2021 |
| Moe Harkless | 203090 | nickname for Maurice Harkless |
| Dennis Schroeder | 203471 | NBA spells it Schröder |
| Timothe Luwawu | 1627789 | full surname is Luwawu-Cabarrot |
| Walter Tavares | 204002 | drafted as Edy Tavares |
| Joseph Young | 1626202 | drafted as Joe Young |

**To add one:** find the player's ID in the database
(`SELECT player_id, player_name FROM players WHERE player_name LIKE '%Kanter%'`,
or the NBA's own page for the player: the number in the URL), add a line,
and re-run `python scripts/load_salaries.py`. The salary report's
"drafted players with no salary rows" list is the place to spot candidates.

## college_aliases.csv

Step 8 matches each college pick to his BartTorvik row by name. When Torvik
writes the name differently (a full first name, an old surname), this file
says "this Torvik player is this NBA player".

| torvik_id | player_id | why |
|---|---|---|
| 47569 | 1628389 | Torvik: Edrice Adebayo (Bam is a nickname) |
| 46264 | 1629608 | Torvik: Dewan Huell (now Dewan Hernandez) |
| ... | | 9 in all |

**To add one:** the college report lists college picks with no match.
Find the player in Torvik's data (`SELECT * FROM college_player_seasons
WHERE player LIKE '%Bamba%'`), add a line, and re-run
`python scripts/load_college.py --offline`. Players who never played a
college game (Enes Kanter and Ricky Ledo were ruled ineligible) or played
junior college (Jay Scrubb) can't be matched and stay unmatched.

## club_countries.csv

New-data step 0 (`scripts/where_picks_came_from.py`) reads a pick's country
from the brackets in the NBA's club name, e.g. "KK Mega Leks (Serbia)". Seven
clubs come with no country; this file adds it.

| organization | country | why |
|---|---|---|
| KK Mega Vizura | Serbia | draft data left the country off (3 picks) |
| ... | | 7 in all |
