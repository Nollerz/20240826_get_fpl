import pandas as pd
import streamlit as st

from app.common import style_dark_table

CHIP_LABELS = {
    "wildcard": "Wildcard",
    "bboost": "Bench Boost",
    "3xc": "Triple Captain",
    "freehit": "Free Hit",
}


def render_chips_tab(df_main: pd.DataFrame, df_chips: pd.DataFrame) -> None:
    st.caption("Chip Status Matrix & Points Return on Investment (ROI)")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    managers = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    # 1. Visual Status Grid (which GW each chip was played, or Available)
    st.subheader("Chip Usage Grid")
    grid_rows = []
    roi_rows = []

    gw_league_avg = (
        df_main.groupby(["event", "manager"])["total_points_net_transfer"]
        .sum()
        .groupby("event")
        .mean()
    )

    for mgr in managers:
        mgr_chips = df_chips[df_chips["manager"] == mgr] if not df_chips.empty else pd.DataFrame()
        row = {"Manager": mgr}

        for chip_key, chip_name in CHIP_LABELS.items():
            played = mgr_chips[mgr_chips["name"] == chip_key].sort_values("event") if not mgr_chips.empty else pd.DataFrame()
            if played.empty:
                row[chip_name] = "Available"
            else:
                gws = ", ".join(f"GW{int(e)}" for e in played["event"].tolist())
                row[chip_name] = f"Played ({gws})"

                for _, ch in played.iterrows():
                    ev = int(ch["event"])
                    gw_df = df_main[(df_main["manager"] == mgr) & (df_main["event"] == ev)]
                    gw_total = int(gw_df["total_points_net_transfer"].sum())
                    avg_ev = float(gw_league_avg.get(ev, 0))

                    if chip_key == "bboost":
                        roi_val = int(gw_df[gw_df["is_bench"] == 1]["sum_total_points"].sum())
                        note = "Points scored by 4 bench players"
                    elif chip_key == "3xc":
                        cap_df = gw_df[
                            ((gw_df["is_captain"] == 1) & (gw_df["is_bench_captain"] == 0))
                            | ((gw_df["is_vice_captain"] == 1) & (gw_df["is_bench_captain"] == 1))
                        ]
                        roi_val = int(cap_df["sum_total_points"].sum()) if not cap_df.empty else 0
                        cap_name = cap_df["web_name"].iloc[0] if not cap_df.empty else "-"
                        note = f"Extra 1x points from {cap_name}"
                    elif chip_key == "freehit":
                        roi_val = int(round(gw_total - avg_ev))
                        note = f"GW score ({gw_total}) vs league avg ({avg_ev:.0f})"
                    else:
                        # Wildcard: avg GW pts after WC vs before WC
                        mgr_gws = df_main[df_main["manager"] == mgr].groupby("event")["total_points_net_transfer"].sum()
                        before = mgr_gws[mgr_gws.index < ev].mean()
                        after = mgr_gws[mgr_gws.index >= ev].mean()
                        roi_val = int(round((after - before) if pd.notna(before) and pd.notna(after) else 0))
                        note = f"Avg GW pts shift ({before:.1f} -> {after:.1f})" if pd.notna(before) and pd.notna(after) else "Played in GW1"

                    roi_rows.append(
                        {
                            "Manager": mgr,
                            "Chip": chip_name,
                            "GW": ev,
                            "GW Score": gw_total,
                            "Chip ROI": roi_val,
                            "Breakdown": note,
                        }
                    )

        grid_rows.append(row)

    grid_df = pd.DataFrame(grid_rows)

    def _style_status(val):
        if isinstance(val, str):
            if val.startswith("Played"):
                return "color: #f87171; font-weight: 600;"
            if val == "Available":
                return "color: #4ade80; font-weight: 600;"
        return "color: #ffffff;"

    st.dataframe(
        grid_df.style.set_properties(subset=["Manager"], **{"color": "#60a5fa", "font-weight": "600"})
        .map(_style_status, subset=list(CHIP_LABELS.values())),
        hide_index=True,
        width="stretch",
    )

    st.subheader("Played Chips ROI Breakdown")
    if not roi_rows:
        st.info("No chips have been played yet this season.")
        return

    roi_df = pd.DataFrame(roi_rows).sort_values(["Chip", "Chip ROI"], ascending=[True, False])
    st.dataframe(
        style_dark_table(
            roi_df,
            label_col="Manager",
            signed_cols=["Chip ROI"],
            red_if_neg_cols=["Chip ROI"],
        ),
        hide_index=True,
        width="stretch",
    )
