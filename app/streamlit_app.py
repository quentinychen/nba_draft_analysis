"""A first, bare-bones Streamlit page: browse the draft picks we've saved.

This is a placeholder for step 6. It's here now so you can see the whole
pipeline end to end (NBA site -> SQLite -> web page). Run from the repo root:
    streamlit run app/streamlit_app.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nba_draft.config import DB_PATH  # noqa: E402
from nba_draft.db import connect  # noqa: E402

st.title("NBA Draft Value: draft picks")

if not DB_PATH.exists():
    st.info("No database yet. Run `python scripts/load_draft_classes.py` first.")
    st.stop()

conn = connect()
years = [r[0] for r in conn.execute("SELECT DISTINCT draft_year FROM draft_picks ORDER BY 1")]
if not years:
    st.info("The database has no draft picks yet.")
    st.stop()

year = st.selectbox("Draft year", years, index=len(years) - 1)
df = pd.read_sql_query(
    """
    SELECT d.overall_pick AS pick, p.player_name AS player,
           d.team_abbreviation AS team, d.organization AS "from"
    FROM draft_picks d JOIN players p USING (player_id)
    WHERE d.draft_year = ? ORDER BY d.overall_pick
    """,
    conn,
    params=(year,),
)
st.dataframe(df, hide_index=True)
