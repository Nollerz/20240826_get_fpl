import pandas as pd
import streamlit as st

from app.common import style_dark_table


def render_transfers_tab(df_transfers: pd.DataFrame) -> None:
    st.caption("Immediate Gameweek Impact of Transfers (Player In vs Player Out)")

    if df_transfers.empty:
        st.info("No transfer records found in `out_transfers`.")
        return

    left_col, right_col = st.columns([4.4, 1.1], gap="large")

    with right_col:
        multi_mode = st.toggle("Multi-select", value=False, key="transfers_multi_mode")
        sel_mode = "multi" if multi_mode else "single"

        all_managers = sorted(df_transfers["manager"].dropna().unique().tolist())
        all_gws = sorted(
            df_transfers["event"].dropna().astype(int).unique().tolist(), reverse=True
        )

        st.markdown("**Manager**")
        with st.container(height=180, border=True):
            raw_managers = st.pills(
                "Manager",
                options=all_managers,
                default=None,
                selection_mode=sel_mode,
                label_visibility="collapsed",
                key=f"transfers_manager_slicer_{sel_mode}",
            )

        st.markdown("**Game Week**")
        with st.container(height=180, border=True):
            raw_gws = st.pills(
                "Game Week",
                options=all_gws,
                default=None,
                selection_mode=sel_mode,
                label_visibility="collapsed",
                key=f"transfers_gw_slicer_{sel_mode}",
            )

    selected_managers = (
        raw_managers
        if isinstance(raw_managers, list)
        else ([raw_managers] if raw_managers is not None else [])
    )
    selected_gws = (
        raw_gws
        if isinstance(raw_gws, list)
        else ([raw_gws] if raw_gws is not None else [])
    )

    mgr_filter = selected_managers if selected_managers else all_managers
    gw_filter = selected_gws if selected_gws else all_gws
    
    filtered = df_transfers[
        df_transfers["manager"].isin(mgr_filter)
        & df_transfers["event"].astype(int).isin(gw_filter)
    ].copy()

    with left_col:
        if filtered.empty:
            st.warning("No transfers match the selected filters.")
            return

        # 1. KPI Strip
        total_transfers = len(filtered)
        total_net = int(filtered["net_gain"].sum())
        best_row = filtered.loc[filtered["net_gain"].idxmax()]
        worst_row = filtered.loc[filtered["net_gain"].idxmin()]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Transfers Made", f"{total_transfers:,}")
        k2.metric("League Net Gain", f"{total_net:+,} pts")
        k3.metric(
            "Best Transfer",
            f"{best_row['in_web_name']} ({int(best_row['net_gain']):+d})",
            f"{best_row['manager']} • GW {int(best_row['event'])} (out: {best_row['out_web_name']})",
            delta_color="normal",
        )
        k4.metric(
            "Worst Transfer",
            f"{worst_row['in_web_name']} ({int(worst_row['net_gain']):+d})",
            f"{worst_row['manager']} • GW {int(worst_row['event'])} (out: {worst_row['out_web_name']})",
            delta_color="inverse",
        )

        # 2. Manager Transfer Leaderboard
        st.subheader("Manager Transfer Leaderboard")
        mgr_summary = (
            filtered.groupby("manager", as_index=False)
            .agg(
                transfers=("event", "count"),
                pts_in=("in_points", "sum"),
                pts_out=("out_points", "sum"),
                net_gain=("net_gain", "sum"),
            )
            .sort_values("net_gain", ascending=False)
            .reset_index(drop=True)
        )
        mgr_summary["avg_gain"] = (
            mgr_summary["net_gain"] / mgr_summary["transfers"]
        ).round(1)

        mgr_summary = mgr_summary.rename(
            columns={
                "manager": "Manager",
                "transfers": "Transfers",
                "pts_in": "Pts In",
                "pts_out": "Pts Out",
                "net_gain": "Net Gain",
                "avg_gain": "Avg Gain / Transfer",
            }
        )

        st.dataframe(
            style_dark_table(
                mgr_summary,
                label_col="Manager",
                signed_cols=["Net Gain", "Avg Gain / Transfer"],
                red_if_neg_cols=["Net Gain", "Avg Gain / Transfer"],
                float_cols=["Avg Gain / Transfer"],
            ),
            hide_index=True,
            width="stretch",
        )

        # 3. Full Transfer Log
        st.subheader("Transfer Log")
        log_cols = [
            "event",
            "manager",
            "time_",
            "in_web_name",
            "in_points",
            "out_web_name",
            "out_points",
            "net_gain",
        ]
        log_df = (
            filtered[log_cols]
            .sort_values(["event", "time_"], ascending=[False, False])
            .rename(
                columns={
                    "event": "GW",
                    "manager": "Manager",
                    "time_": "Timestamp",
                    "in_web_name": "Player In",
                    "in_points": "Pts In",
                    "out_web_name": "Player Out",
                    "out_points": "Pts Out",
                    "net_gain": "Net Gain",
                }
            )
        )

        st.dataframe(
            style_dark_table(
                log_df,
                label_col="Manager",
                signed_cols=["Net Gain"],
                red_if_neg_cols=["Net Gain"],
            ),
            hide_index=True,
            width="stretch",
        )
