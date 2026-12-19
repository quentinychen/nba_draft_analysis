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
