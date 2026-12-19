"""Step 8: load BartTorvik college stats and see which ones go with a better NBA career.

Run from the repo root, with the virtual environment active, AFTER steps 2 and 4:
    python scripts/load_college.py              # download what's missing, then build
    python scripts/load_college.py --refresh    # download every file again
    python scripts/load_college.py --offline    # just rebuild from saved downloads

What it does:
  1. Creates the step 8 tables if they don't exist yet.
  2. Downloads Torvik's player-season files for 2008-2023 (3 per season, 48
     in all, about 25 MB) from the toRvik-data copy on GitHub into
     data/raw/college/. Files already saved are skipped.
  3. Saves every Division I player-season into college_player_seasons, and
     matches our college picks to their Torvik rows (college_matches).
  4. Runs the data checks and the first analysis, printed and saved to
     data/college_report.txt.

The files come from GitHub, not stats.nba.com, so this works anywhere.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nba_draft.college import build_and_save, download_college, read_raw_college  # noqa: E402
from nba_draft.college_checks import build_college_report  # noqa: E402
from nba_draft.config import (  # noqa: E402
    COLLEGE_FIRST_SEASON, COLLEGE_LAST_SEASON, DATA_DIR, DB_PATH,
)
from nba_draft.db import connect, init_db  # noqa: E402

REPORT_PATH = DATA_DIR / "college_report.txt"


def main() -> int:
    p = argparse.ArgumentParser(description="Load BartTorvik college stats.")
    p.add_argument("--refresh", action="store_true", help="download every file again")
    p.add_argument("--offline", action="store_true", help="don't download; use saved files only")
    args = p.parse_args()

    if not DB_PATH.exists():
        sys.exit("No database yet. Run steps 2-4 first (see README).")
    conn = connect()
    init_db(conn)

    failed = []
    if not args.offline:
        seasons = list(range(COLLEGE_FIRST_SEASON, COLLEGE_LAST_SEASON + 1))
        print(f"Downloading Torvik player seasons {seasons[0]}-{seasons[-1]} ...\n")
        results = download_college(seasons, refresh=args.refresh)
        failed = [k for k, o in results.items() if o.startswith("FAILED")]
        if failed:
            print(f"\n{len(failed)} download(s) failed: {failed}. Run again to retry.")

    raw = read_raw_college()
    if not raw["advanced"]:
        sys.exit("No college files saved yet. Run without --offline first.")
    matches = build_and_save(conn, raw)
    print(f"\nSaved college seasons; matched {len(matches)} picks.\n")

    report, all_passed = build_college_report(conn)
    print(report)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\n(Report saved to {REPORT_PATH})")
    conn.close()
    return 1 if failed or not all_passed else 0


if __name__ == "__main__":
    sys.exit(main())
