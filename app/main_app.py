from pathlib import Path
import sys

# Ensure project root is on sys.path when launched via `streamlit run app/main_app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from app.common import (
    get_db_path,
    inject_global_css,
    load_data,
    load_team_values,
    load_teams,
    render_screenshot_button,
)
from app.tabs.summary import render_summary_tab
from app.tabs.transfers import render_transfers_tab
from app.tabs.team_points import render_team_points_tab
from app.tabs.player_points import render_player_points_tab
from app.tabs.fun_stats import render_fun_stats_tab
from app.tabs.transfer_timing import render_transfer_timing_tab
from app.tabs.mom import render_mom_tab
from app.tabs.wow import render_wow_tab

st.set_page_config(
    page_title="FPL Minileague Dashboard",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_global_css()

db_path = get_db_path()
if not Path(db_path).exists():
    st.error(f"Database not found at `{db_path}`. Run `python main.py` first.")
    st.stop()

df_main, df_gw, df_odds, df_transfers = load_data(db_path)
df_teams = load_teams(db_path)
team_values = load_team_values(db_path)

title_col, btn_col = st.columns([5, 1.3])
with title_col:
    st.title("Millwall's Lost Sons")
with btn_col:
    render_screenshot_button()

(
    tab_summary,
    tab_transfers,
    tab_team_points,
    tab_player_points,
    tab_fun_stats,
    tab_transfer_timing,
    tab_mom,
    tab_wow,
) = st.tabs(
    [
        "Summary",
        "Transfers",
        "Team Points",
        "Player Points",
        "Fun Stats",
        "Transfer Timing",
        "MoM",
        "WoW",
    ]
)

with tab_wow:
    render_wow_tab(df_main)

with tab_mom:
    render_mom_tab(df_main)

with tab_transfer_timing:
    render_transfer_timing_tab(df_transfers, df_gw, team_values)

with tab_summary:
    render_summary_tab(df_main, df_gw, df_odds)

with tab_transfers:
    render_transfers_tab(df_transfers)

with tab_team_points:
    render_team_points_tab(df_main, df_teams)

with tab_player_points:
    render_player_points_tab(df_main)

with tab_fun_stats:
    render_fun_stats_tab(df_main, df_transfers)