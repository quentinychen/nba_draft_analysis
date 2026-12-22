"""Draw the two charts in the README and save them in docs/figures/.

Run from the repo root:
    pip install matplotlib        # only needed for this script
    python scripts/make_figures.py

The numbers are typed in from tables already published in the docs, so the
charts can be redrawn without the database. They are group summaries, not
raw data: no player's salary or stats appear. If a table changes, change
the numbers here too:
  - value per dollar: docs/steps/05-grades.md, "Production per dollar by pick range"
  - early score:      docs/steps/09-watch-list.md, "does the score work on players it never saw?"
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw straight to a file, no window needed
import matplotlib.pyplot as plt  # noqa: E402

FIGURES_DIR = Path(__file__).resolve().parents[1] / "docs" / "figures"

BLUE, GREY = "#257de0", "#b8b8b8"
INK, MUTED = "#191919", "#666666"

# Median impact minutes per 1% of the salary cap, 2010-2020 picks.
VALUE_BY_PICKS = {"1-5": 246, "6-10": 299, "11-20": 320, "21-30": 320, "31-45": 260, "46-60": 0}

# Minutes per season since, for the 2021-2023 classes, by fifths of the early score.
MINUTES_BY_EARLY_SCORE = {"Lowest\nfifth": 408, "2nd": 861, "3rd": 996, "4th": 1485, "Highest\nfifth": 1748}


def bar_chart(data: dict, title: str, subtitle: str, x_label: str, path: Path,
              highlight: tuple = ()) -> None:
    """One simple bar chart. Bars in `highlight` are blue and the rest grey
    (all blue if nothing is highlighted). Each bar is labelled with its value,
    so there's no need for a y-axis."""
    labels, values = list(data), list(data.values())
    colors = [BLUE if not highlight or name in highlight else GREY for name in labels]

    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
    bars = ax.bar(labels, values, color=colors, width=0.6)
    ax.bar_label(bars, labels=[f"{v:,}" for v in values], padding=4, color=INK, fontsize=11)
    ax.set_xlabel(x_label, color=MUTED, labelpad=8)
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0, colors=INK)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GREY)
    fig.subplots_adjust(left=0.04, right=0.98, top=0.76, bottom=0.2)
    fig.text(0.04, 0.93, title, fontsize=14, fontweight="bold", color=INK)
    fig.text(0.04, 0.86, subtitle, fontsize=10, color=MUTED)
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    print(f"Saved {path.name}")


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    bar_chart(
        VALUE_BY_PICKS,
        "Picks 11-30 give the most production per dollar",
        "Median impact minutes (minutes weighted by PIE) per 1% of the salary cap, 2010-2020 drafts",
        "Draft pick", FIGURES_DIR / "value-by-pick.png", highlight=("11-20", "21-30"),
    )
    bar_chart(
        MINUTES_BY_EARLY_SCORE,
        "A strong first two seasons means more minutes later",
        "Minutes per season since, for 125 players from the 2021-2023 drafts the score had never seen",
        "Players grouped by early score (first two NBA seasons)",
        FIGURES_DIR / "early-score-vs-later-minutes.png",
    )


if __name__ == "__main__":
    main()
