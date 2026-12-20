from pathlib import Path
import sqlite3
from typing import Dict, Tuple

import pandas as pd
import streamlit as st
import yaml

# --- Page Setup ---
st.set_page_config(
    page_title="FPL Minileague Summary",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Force st.pills to stack vertically like Excel slicers
st.markdown(
    """
    <style>
    div[data-testid="stButtonGroup"] > div {
        flex-direction: column !important;
        align-items: stretch !important;
        flex-wrap: nowrap !important;
        gap: 6px !important;
    }
    div[data-testid="stButtonGroup"] button {
        width: 100% !important;
        justify-content: flex-start !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Map API team keys (config.yaml) and odds_tunable names -> Display names
TEAM_DISPLAY_MAP: Dict[str, str] = {
    "pad": "Paddy",
    "mol": "Molly",
    "sean": "Sean",
    "dec": "Dec",
    "der": "Derek",
    "corm": "Nolan",
}

ODDS_DISPLAY_MAP: Dict[str, str] = {
    "pad": "Paddy",
    "molly": "Molly",
    "sean": "Sean",
    "dec": "Dec",
    "der": "Derek",
    "nolan": "Nolan",
}


def get_db_path(config_path: str = "config.yaml") -> str:
    cfg_file = Path(config_path)
    if cfg_file.exists():
        with open(cfg_file, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return cfg.get("database", {}).get("path", "outputs/fpl.db")
    return "outputs/fpl.db"


@st.cache_data(ttl=300)
def load_data(db_path: str) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with sqlite3.connect(db_path) as conn:
        df_main = pd.read_sql_query("select * from out_main", conn)
        df_gw = pd.read_sql_query("select * from out_gw_stats", conn)

        tables = {
            r[0]
            for r in conn.execute(
                "select name from sqlite_master where type='table'"
            ).fetchall()
        }
        if "odds_tunable" in tables:
            df_odds = pd.read_sql_query(
                """
                select
                    manager
                    ,bookies_odds
                    ,bookies_odds_last_place
                    ,run_timestamp
                from
                    odds_tunable
                where 1=1
                    and run_timestamp = (select max(run_timestamp) from odds_tunable)
                """,
                conn,
            )
        else:
            df_odds = pd.DataFrame(
                columns=["manager", "bookies_odds", "bookies_odds_last_place", "run_timestamp"]
            )

    df_main["manager"] = df_main["team"].map(TEAM_DISPLAY_MAP).fillna(df_main["team"])
    if not df_odds.empty:
        df_odds["manager"] = (
            df_odds["manager"].str.lower().map(ODDS_DISPLAY_MAP).fillna(df_odds["manager"])
        )

    return df_main, df_gw, df_odds


def aggregate_period(
    df: pd.DataFrame,
    df_gw: pd.DataFrame,
    include_to_play: bool = False,
) -> Tuple[pd.DataFrame, int, int]:
    """Aggregate manager metrics for a filtered slice (GW or Month)."""
    if df.empty:
        return pd.DataFrame(), 0, 0

    events_in_slice = df["event"].dropna().astype(int).unique()
    gw_slice = df_gw[df_gw["id"].dropna().astype(int).isin(events_in_slice)]
    avg_benchmark = int(gw_slice["average_entry_score"].fillna(0).sum())
    best_benchmark = int(gw_slice["highest_score"].fillna(0).sum())

    work = df.copy()
    work["pts_benched"] = work["sum_total_points"].where(
        (work["is_bench"] == 1) & (work["is_chip_benchboost"] == 0), 0
    )
    work["to_play"] = ((work["is_bench"] == 0) & (work["finished_"] == 0)).astype(int)

    agg = (
        work.groupby("manager", as_index=False)
        .agg(
            points=("total_points_net_transfer", "sum"),
            transfer_cost=("event_transfers_cost", "sum"),
            pts_benched=("pts_benched", "sum"),
            to_play=("to_play", "sum"),
        )
        .sort_values("points", ascending=False)
        .reset_index(drop=True)
    )

    min_pts = agg["points"].min()
    agg["points_safe"] = agg["points"] - min_pts
    agg["vs_avg"] = agg["points"] - avg_benchmark
    agg["vs_best"] = agg["points"] - best_benchmark

    cols = [
        "manager",
        "points",
        "transfer_cost",
        "points_safe",
        "vs_avg",
        "vs_best",
        "pts_benched",
    ]
    if include_to_play:
        cols.append("to_play")

    return agg[cols], avg_benchmark, best_benchmark


def build_total_table(
    df_main: pd.DataFrame,
    df_gw: pd.DataFrame,
    df_odds: pd.DataFrame,
) -> Tuple[pd.DataFrame, int, int]:
    """Build full-season Total Points table with vs 1st, Pts to Next, and Odds."""
    base, avg_benchmark, best_benchmark = aggregate_period(
        df_main, df_gw, include_to_play=False
    )
    if base.empty:
        return base, 0, 0

    leader_pts = base["points"].max()
    base["vs_1st"] = leader_pts - base["points"]
    base["pts_to_next"] = (base["points"].shift(1) - base["points"]).fillna(0).astype(int)

    if not df_odds.empty:
        base = base.merge(
            df_odds[["manager", "bookies_odds", "bookies_odds_last_place"]],
            on="manager",
            how="left",
        )
    else:
        base["bookies_odds"] = "-"
        base["bookies_odds_last_place"] = "-"

    base["bookies_odds"] = base["bookies_odds"].fillna("-")
    base["bookies_odds_last_place"] = base["bookies_odds_last_place"].fillna("-")

    return (
        base[
            [
                "manager",
                "points",
                "transfer_cost",
                "vs_1st",
                "vs_avg",
                "vs_best",
                "pts_benched",
                "pts_to_next",
                "bookies_odds",
                "bookies_odds_last_place",
            ]
        ],
        avg_benchmark,
        best_benchmark,
    )


def style_summary_table(
    df: pd.DataFrame,
    label_col: str,
    signed_cols: list,
    red_if_neg_cols: list,
) -> "pd.io.formats.style.Styler":
    """Dark-mode styling: + green, - red, else white, with bright blue manager names."""
    fmt = {}
    for col in df.columns:
        if col in signed_cols:
            fmt[col] = lambda v: f"{v:+,.0f}" if pd.notna(v) and v != 0 else "0"
        elif pd.api.types.is_numeric_dtype(df[col]):
            fmt[col] = "{:,.0f}"

    def _color_signed(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return "color: #4ade80; font-weight: 600;"
            if val < 0:
                return "color: #f87171; font-weight: 600;"
        return "color: #ffffff;"

    def _color_neg_only(val):
        if isinstance(val, (int, float)) and val < 0:
            return "color: #f87171; font-weight: 600;"
        return "color: #ffffff;"

    signed_present = [c for c in signed_cols if c in df.columns]
    neg_only_present = [
        c for c in red_if_neg_cols if c in df.columns and c not in signed_present
    ]
    other_cols = [
        c
        for c in df.columns
        if c not in ([label_col] + signed_present + neg_only_present)
    ]

    styler = (
        df.style.format(fmt)
        .set_properties(
            subset=[label_col],
            **{"color": "#60a5fa", "font-weight": "600"},
        )
        .set_properties(subset=other_cols, **{"color": "#ffffff"})
        .map(_color_signed, subset=signed_present)
        .map(_color_neg_only, subset=neg_only_present)
    )
    return styler


# --- Main UI ---
db_path = get_db_path()
if not Path(db_path).exists():
    st.error(f"Database not found at `{db_path}`. Run `python main.py` first.")
    st.stop()

df_main, df_gw, df_odds = load_data(db_path)

st.title("Summary")
st.caption("GW / Month / Total Points")

left_col, right_col = st.columns([4.4, 1.1], gap="large")

# --- Right Column: Cascading Vertical Slicers ---
with right_col:
    all_months = sorted(df_main["month_"].dropna().unique().tolist(), reverse=True)

    st.markdown("**Month**")
    with st.container(height=220, border=True):
        selected_months = st.pills(
            "Month",
            options=all_months,
            default=[all_months[0]] if all_months else None,
            selection_mode="multi",
            label_visibility="collapsed",
            key="month_slicer",
        )

    month_filter = selected_months if selected_months else all_months

    # Filter available Game Weeks based on selected Month(s)
    available_gws = sorted(
        df_main.loc[df_main["month_"].isin(month_filter), "event"]
        .dropna()
        .astype(int)
        .unique()
        .tolist(),
        reverse=True,
    )

    st.markdown("**Game Week**")
    with st.container(height=240, border=True):
        selected_gws = st.pills(
            "Game Week",
            options=available_gws,
            default=[available_gws[0]] if available_gws else None,
            selection_mode="multi",
            label_visibility="collapsed",
            key=f"gw_slicer_{'_'.join(month_filter)}",
        )

    st.divider()
    if st.button("Refresh Data", width="stretch"):
        st.cache_data.clear()
        st.rerun()

# --- Left Column: Three Stacked Tables ---
with left_col:
    # 1. GW Points
    gw_filter = selected_gws if selected_gws else available_gws
    gw_label = (
        "GW (All)"
        if not selected_gws
        else f"GW ({', '.join(str(g) for g in sorted(selected_gws))})"
    )
    df_gw_table, gw_avg, gw_best = aggregate_period(
        df_main[df_main["event"].isin(gw_filter)], df_gw, include_to_play=True
    )
    df_gw_table = df_gw_table.rename(
        columns={
            "manager": gw_label,
            "points": "GW Points",
            "transfer_cost": "Transfer Cost",
            "points_safe": "Points Safe",
            "vs_avg": "vs Avg",
            "vs_best": "vs Best",
            "pts_benched": "Pts Benched",
            "to_play": "To Play",
        }
    )

    st.subheader("GW Points")
    st.caption(f"FPL Benchmarks — Avg: **{gw_avg:,}** | Best: **{gw_best:,}**")
    st.dataframe(
        style_summary_table(
            df_gw_table,
            label_col=gw_label,
            signed_cols=["Points Safe", "vs Avg", "vs Best"],
            red_if_neg_cols=["Transfer Cost", "vs Avg", "vs Best"],
        ),
        hide_index=True,
        width="stretch",
    )

    # 2. Month Points
    month_label = (
        "Month (All)"
        if not selected_months
        else ", ".join(sorted(selected_months))
    )
    df_month_table, m_avg, m_best = aggregate_period(
        df_main[df_main["month_"].isin(month_filter)], df_gw, include_to_play=False
    )
    df_month_table = df_month_table.rename(
        columns={
            "manager": month_label,
            "points": "Points this Month",
            "transfer_cost": "Transfer Cost",
            "points_safe": "Points Safe",
            "vs_avg": "vs Avg",
            "vs_best": "vs Best",
            "pts_benched": "Pts Benched",
        }
    )

    st.subheader("Month Points")
    st.caption(f"FPL Benchmarks — Avg: **{m_avg:,}** | Best: **{m_best:,}**")
    st.dataframe(
        style_summary_table(
            df_month_table,
            label_col=month_label,
            signed_cols=["Points Safe", "vs Avg", "vs Best"],
            red_if_neg_cols=["Transfer Cost", "vs Avg", "vs Best"],
        ),
        hide_index=True,
        width="stretch",
    )

    # 3. Total Points
    df_total_table, t_avg, t_best = build_total_table(df_main, df_gw, df_odds)
    df_total_table = df_total_table.rename(
        columns={
            "manager": "Total",
            "points": "Total Points",
            "transfer_cost": "Transfer Cost",
            "vs_1st": "vs 1st",
            "vs_avg": "vs Avg",
            "vs_best": "vs Best",
            "pts_benched": "Pts Benched",
            "pts_to_next": "Pts to Next",
            "bookies_odds": "Win Odds",
            "bookies_odds_last_place": "Lose Odds",
        }
    )

    st.subheader("Total Points")
    st.caption(f"FPL Benchmarks — Avg: **{t_avg:,}** | Best: **{t_best:,}**")
    st.dataframe(
        style_summary_table(
            df_total_table,
            label_col="Total",
            signed_cols=["vs 1st", "vs Avg", "vs Best", "Pts to Next"],
            red_if_neg_cols=["Transfer Cost", "vs Avg", "vs Best"],
        ),
        hide_index=True,
        width="stretch",
    )