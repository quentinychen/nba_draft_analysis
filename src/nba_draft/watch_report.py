"""The printed report for step 9 (steal-and-bust watch)."""

from __future__ import annotations

import pandas as pd

from nba_draft.watch import BUST_BENCHMARKS, history_rates, out_of_sample_check

SHOW = ["player_name", "draft_year", "overall_pick", "seasons_counted", "early_min", "mpg", "pie",
        "ts_pct", "ft_pct", "plus_minus_100", "early_score", "zone"]


def build_watch_report(watch: pd.DataFrame, benchmarks: pd.DataFrame, seasons: pd.DataFrame,
                       history: pd.DataFrame, last_season_start: int) -> str:
    lines = []
    add = lines.append
    scored = watch[watch["early_score"].notna()]
    add(f"Watch list: {len(watch)} picks drafted {watch['draft_year'].min()}-{watch['draft_year'].max()}, "
        f"{len(scored)} with {500}+ minutes in their first two NBA seasons "
        f"(seasons up to {last_season_start}-{str(last_season_start + 1)[-2:]}).")
    add("Early score = where his first-two-season numbers would rank among the 438 qualified "
        "2010-2020 picks (0-100).")
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_colwidth", 80):
        add("")
        add("== 1. BUST BENCHMARKS: every top-3 pick 2010-2020, weakest careers first ==")
        add("   (col_ = last college season from step 8; ape_index, lane_agility from step 7; "
            "blank = not available)")
        add(benchmarks.round(2).to_string(index=False))
        add("")
        add("== 2. WHAT HISTORY SAYS: % who became stars / starters / washed out, "
            "by pick range and early score ==")
        add(history_rates(history).to_string(index=False))
        for label, mask in [
            ("BUST WARNINGS (lottery picks, score 25 or under)", scored["zone"] == "bust warning"),
            ("STEAL WATCH (pick 15+, score 70 or over)", scored["zone"] == "steal watch"),
            ("LIVING UP TO IT (lottery picks, score 70 or over)", scored["zone"] == "living up to it"),
        ]:
            add("")
            add(f"== {label} ==")
            part = scored[mask].sort_values("early_score", ascending=label.startswith("BUST"))
            cols = SHOW + ["closest_comps", "nearest_bust_benchmark", "history_star_pct",
                           "history_starter_pct"]
            add(part[cols].round(3).to_string(index=False) if len(part) else "(none)")
        add("")
        add("== EVERYONE, by draft class and pick ==")
        add(watch.sort_values(["draft_year", "overall_pick"])[SHOW + ["closest_comps"]]
            .round(3).to_string(index=False))
        table, rho, n = out_of_sample_check(watch, seasons, last_season_start)
        add("")
        add("== 3. CHECK ON PLAYERS THE METHOD NEVER SAW ==")
        add("For classes that have already played seasons 3+: does the early score go with "
            "minutes per season since?")
        if n >= 10:
            add(f"Spearman correlation: {rho:+.2f} across {n} players "
                f"(analysis 1 found +0.56 raw for 2010-2020).")
            by = table.assign(fifth=pd.qcut(table["early_score"], 5, labels=False, duplicates="drop"))
            add(by.groupby("fifth")[["early_score", "later_min_per_season"]].median().round(0)
                .rename(index=lambda i: f"score fifth {i + 1}").to_string())
        else:
            add(f"Only {n} players so far: too few to judge.")
    add("")
    add(f"Bust benchmarks: {', '.join(BUST_BENCHMARKS)}.")
    return "\n".join(lines)
