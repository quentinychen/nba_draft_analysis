"""Offline tests for the consensus-board pilot. Made-up rankings."""

import pandas as pd
import pytest

from nba_draft.consensus import consensus_rank, match_board, name_key, parse_gist_table, rows_to_table

ROWS = [["", "", "Mock", "Mock", "Analyst", "Model"],
        ["name", "url", "@a", "@b", "@c", "@m"],
        ["Star Guard", "/x", "1", "1", "2", "3"],
        ["Big Man", "/y", "2", "3", "1", "1"],
        ["Sleeper Wing", "/z", "", "2", "3", ""]]


def test_rows_become_one_column_per_source():
    t = rows_to_table(ROWS)
    assert list(t.columns) == ["prospect", "Mock:@a", "Mock:@b", "Analyst:@c", "Model:@m"]
    assert pd.isna(t.loc[2, "Mock:@a"]) and t.loc[1, "Model:@m"] == 1


def test_unranked_counts_as_one_past_the_sources_last_rank():
    t = rows_to_table(ROWS)
    r = consensus_rank(t, ("Mock", "Analyst"))
    # Star (1,1,2)=1.33, Big (2,3,1)=2.0, Sleeper (3 filled,2,3)=2.67
    assert list(r) == [1.0, 2.0, 3.0]
    assert list(consensus_rank(t, ("Model",))) == [2.0, 1.0, 3.0]   # Sleeper unranked -> 4


def test_names_match_across_accents_and_suffixes():
    assert name_key("Vít Krejčí") == name_key("Vit Krejci")
    assert name_key("Kenyon Martin Jr.") == "kenyon martin"


def test_match_board_and_slide():
    picks = pd.DataFrame({"player_id": [1, 2, 3, 4], "overall_pick": [1, 2, 10, 30],
                          "player_name": ["Big Man", "Star Guard", "Sleeper Wing", "Nobody"]})
    m = match_board(picks, rows_to_table(ROWS)).set_index("player_id")
    assert m.loc[1, "slide"] == 1 - 2 and m.loc[3, "slide"] == 10 - 3
    assert not m.loc[4, "on_board"] and m.loc[4, "expert_rank"] == 4


def test_parse_gist_table_reads_the_rendered_csv():
    cells = "".join(f"<tr><td class=\"blob-num\"></td>{''.join(f'<td>{c}</td>' for c in r)}</tr>"
                    for r in ROWS)
    page = f'<html><table class="js-csv-data csv-data">{cells}</table></html>'
    t = parse_gist_table(page)
    assert t.loc[0, "prospect"] == "Star Guard" and t.loc[1, "Analyst:@c"] == 1
    with pytest.raises(ValueError):
        parse_gist_table("<html></html>")
