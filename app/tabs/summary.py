from typing import Tuple

import pandas as pd
import streamlit as st

from app.common import style_dark_table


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
    base["pts_to_next"] = (
        (base["points"].shift(1) - base["points"]).fillna(0).astype(int)
    )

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


def render_summary_tab(
    df_main: pd.DataFrame, df_gw: pd.DataFrame, df_odds: pd.DataFrame
) -> None:
    st.caption("GW / Month / Total Points")
    left_col, right_col = st.columns([4.4, 1.1], gap="large")

    with right_col:
        multi_mode = st.toggle("Multi-select", value=False, key="summary_multi_mode")
        sel_mode = "multi" if multi_mode else "single"

        all_months = sorted(df_main["month_"].dropna().unique().tolist(), reverse=True)
        default_month = (
            ([all_months[0]] if multi_mode else all_months[0]) if all_months else None
        )

        st.markdown("**Month**")
        with st.container(height=180, border=True):
            raw_months = st.pills(
                "Month",
                options=all_months,
                default=default_month,
                selection_mode=sel_mode,
                label_visibility="collapsed",
                key=f"summary_month_slicer_{sel_mode}",
            )

        selected_months = (
            raw_months
            if isinstance(raw_months, list)
            else ([raw_months] if raw_months is not None else [])
        )
        month_filter = selected_months if selected_months else all_months

        available_gws = sorted(
            df_main.loc[df_main["month_"].isin(month_filter), "event"]
            .dropna()
            .astype(int)
            .unique()
            .tolist(),
            reverse=True,
        )
        default_gw = (
            ([available_gws[0]] if multi_mode else available_gws[0])
            if available_gws
            else None
        )

        st.markdown("**Game Week**")
        with st.container(height=180, border=True):
            raw_gws = st.pills(
                "Game Week",
                options=available_gws,
                default=default_gw,
                selection_mode=sel_mode,
                label_visibility="collapsed",
                key=f"summary_gw_slicer_{sel_mode}_{'_'.join(month_filter)}",
            )

        selected_gws = (
            raw_gws
            if isinstance(raw_gws, list)
            else ([raw_gws] if raw_gws is not None else [])
        )

        st.divider()
        if st.button("Refresh Data", key="refresh_summary", width="stretch"):
            st.cache_data.clear()
            st.rerun()
            
    with left_col:
        # --- Top KPI Callouts ---
        k1, k2, k3, k4 = st.columns(4)

        if not df_gw_table.empty:
            gw_top = df_gw_table.iloc[0]
            gw_gap = int(gw_top["GW Points"] - df_gw_table.iloc[1]["GW Points"]) if len(df_gw_table) > 1 else 0
            k1.metric(
                "GW Leader",
                f"{gw_top[gw_label]} ({int(gw_top['GW Points'])})",
                f"+{gw_gap} ahead of 2nd",
            )

        if not df_month_table.empty:
            m_bot = df_month_table.iloc[-1]
            m_safe_gap = int(df_month_table.iloc[-2]["Points this Month"] - m_bot["Points this Month"]) if len(df_month_table) > 1 else 0
            k2.metric(
                "Month Forfeit Watch",
                f"{m_bot[month_label]} ({int(m_bot['Points this Month'])})",
                f"-{m_safe_gap} pts from safety",
                delta_color="inverse",
            )

        if not df_total_table.empty:
            t_top = df_total_table.iloc[0]
            t_gap = int(t_top["Total Points"] - df_total_table.iloc[1]["Total Points"]) if len(df_total_table) > 1 else 0
            k3.metric(
                "League Leader",
                f"{t_top['Total']} ({int(t_top['Total Points']):,})",
                f"+{t_gap} pts clear",
            )

            fav_row = df_total_table.iloc[0]
            k4.metric(
                "Title Odds Leader",
                f"{fav_row['Total']} ({fav_row['Win Odds']})",
                f"Bottom: {df_total_table.iloc[-1]['Total']} ({df_total_table.iloc[-1]['Lose Odds']})",
                delta_color="off",
            )

        st.divider()
        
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
            style_dark_table(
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
            "Month (All)" if not selected_months else ", ".join(sorted(selected_months))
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
            style_dark_table(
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
            style_dark_table(
                df_total_table,
                label_col="Total",
                signed_cols=["vs 1st", "vs Avg", "vs Best", "Pts to Next"],
                red_if_neg_cols=["Transfer Cost", "vs Avg", "vs Best"],
            ),
            hide_index=True,
            width="stretch",
        )
