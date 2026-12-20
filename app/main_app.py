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
    load_chips,
    load_data,
    load_odds_history,
    load_past_seasons,
    load_team_values,
    load_teams,
    render_screenshot_button,
    load_hist_gw_scores,
)
from app.tabs.captaincy import render_captaincy_tab
from app.tabs.chips import render_chips_tab
from app.tabs.fun_stats import render_fun_stats_tab
from app.tabs.hall_of_fame import render_hall_of_fame_tab
from app.tabs.hindsight import render_hindsight_tab
from app.tabs.luck_index import render_luck_index_tab
from app.tabs.mom import render_mom_tab
from app.tabs.odds_history import render_odds_history_tab
from app.tabs.player_points import render_player_points_tab
from app.tabs.squad_spy import render_squad_spy_tab
from app.tabs.summary import render_summary_tab
from app.tabs.team_points import render_team_points_tab
from app.tabs.template_diff import render_template_diff_tab
from app.tabs.transfer_timing import render_transfer_timing_tab
from app.tabs.transfers import render_transfers_tab
from app.tabs.wow import render_wow_tab

st.set_page_config(
    page_title="FPL Minileague Dashboard",
    layout="wide",
    initial_sidebar_state="auto",
)
inject_global_css()

# Optional: highlight the active sidebar link in bright blue to match your tables
st.markdown(
    """
    <style>
    [data-testid="stSidebarNavLink"][aria-current="page"] {
    background-color: rgba(0, 255, 135, 0.12) !important;
    border-left: 3px solid #00ff87 !important;
    }
    [data-testid="stSidebarNavLink"][aria-current="page"] span {
        color: #00ff87 !important;
        font-weight: 700 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

db_path = get_db_path()
if not Path(db_path).exists():
    st.error(f"Database not found at `{db_path}`. Run `python main.py` first.")
    st.stop()

# Load shared datasets (cached)
df_main, df_gw, df_odds, df_transfers = load_data(db_path)
df_teams = load_teams(db_path)
team_values = load_team_values(db_path)
df_odds_hist = load_odds_history(db_path)
df_chips = load_chips(db_path)
df_past = load_past_seasons(db_path)
df_hist_gw, current_season_lbl = load_hist_gw_scores()

# --- Grouped Sidebar Navigation (no radio buttons, highlighted active link) ---
pages = {
    "Main": [
        st.Page(lambda: render_summary_tab(df_main, df_gw, df_odds), title="Summary", url_path="summary", default=True),
        st.Page(lambda: render_mom_tab(df_main), title="MoM", url_path="mom"),
        st.Page(lambda: render_wow_tab(df_main), title="WoW", url_path="wow"),
        st.Page(lambda: render_fun_stats_tab(df_main, df_transfers), title="Fun Stats", url_path="fun-stats"),
        st.Page(lambda: render_transfers_tab(df_transfers), title="Transfers", url_path="transfers"),
        st.Page(lambda: render_team_points_tab(df_main, df_teams), title="Team Points", url_path="team-points"),
        st.Page(lambda: render_player_points_tab(df_main), title="Player Points", url_path="player-points"),
    ],
    "Other": [
        st.Page(lambda: render_captaincy_tab(df_main), title="Captaincy", url_path="captaincy"),
        st.Page(lambda: render_chips_tab(df_main, df_chips), title="Chips & ROI", url_path="chips"),
        st.Page(lambda: render_template_diff_tab(df_main), title="Template vs Diff", url_path="template-diff"),
        st.Page(lambda: render_odds_history_tab(df_odds_hist), title="Odds History", url_path="odds-history"),
        st.Page(lambda: render_hindsight_tab(df_main), title="Hindsight XI", url_path="hindsight"),
        st.Page(lambda: render_luck_index_tab(df_main), title="xG/xA Luck Index", url_path="luck-index"),
        st.Page(lambda: render_hall_of_fame_tab(df_past, df_main, df_hist_gw, current_season_lbl), title="Hall of Fame", url_path="hall-of-fame"),
        st.Page(lambda: render_squad_spy_tab(df_main), title="Squad Spy (GW)", url_path="squad-spy"),
        st.Page(lambda: render_transfer_timing_tab(df_transfers, df_gw, team_values), title="Transfer Timing", url_path="transfer-timing"),
    ],
}

pg = st.navigation(pages)

st.sidebar.divider()
if st.sidebar.button("Refresh Data", width="stretch"):
    st.cache_data.clear()
    st.rerun()

# --- Header + Screenshot Button ---
title_col, btn_col = st.columns([5, 1.4])
with title_col:
    st.title(pg.title)
with btn_col:
    render_screenshot_button()

# --- Render Selected View ---
pg.run()