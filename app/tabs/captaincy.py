import pandas as pd
import streamlit as st

from app.common import style_dark_table


def render_captaincy_tab(df_main: pd.DataFrame) -> None:
    st.caption("Captaincy Points, Hit Rate, Blanks & Perma-Captain Benchmark")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    # Identify the effective captain for each manager x GW (handles benched captain -> vice captain)
    cap_mask = (
        ((df_main["is_captain"] == 1) & (df_main["is_bench_captain"] == 0))
        | ((df_main["is_vice_captain"] == 1) & (df_main["is_bench_captain"] == 1))
    )
    caps = df_main[cap_mask].copy()

    if caps.empty:
        st.warning("Captaincy flags (`is_captain`) not found. Re-run `python main.py` to populate `df_picks` / `out_main`.")
        return

    caps["mult"] = caps["is_chip_triple_captain"].map(lambda x: 3 if x == 1 else 2)
    caps["cap_pts"] = caps["total_points_active"].fillna(0).astype(int)
    caps["base_pts"] = caps["sum_total_points"].fillna(0).astype(int)
    caps["is_return"] = (caps["base_pts"] >= 5).astype(int)
    caps["is_blank"] = (caps["base_pts"] <= 3).astype(int)

    # League's single most-captained player overall (Perma-Captain benchmark)
    perma_player_id = int(caps["pl_player_id"].value_counts().idxmax())
    perma_name = caps.loc[caps["pl_player_id"] == perma_player_id, "web_name"].iloc[0]

    perma_gw_pts = (
        df_main[df_main["pl_player_id"] == perma_player_id]
        .groupby("event")["sum_total_points"]
        .max()
    )
    perma_total_2x = int((perma_gw_pts * 2).sum())

    # Leaderboard
    board = (
        caps.groupby("manager", as_index=False)
        .agg(
            gws=("event", "nunique"),
            cap_pts=("cap_pts", "sum"),
            returns=("is_return", "sum"),
            blanks=("is_blank", "sum"),
            best_haul=("cap_pts", "max"),
            worst_call=("cap_pts", "min"),
            unique_caps=("pl_player_id", "nunique"),
        )
        .sort_values("cap_pts", ascending=False)
        .reset_index(drop=True)
    )
    board["avg_pts"] = (board["cap_pts"] / board["gws"]).round(1)
    board["hit_rate"] = ((board["returns"] / board["gws"]) * 100).round(1)
    board["vs_perma"] = board["cap_pts"] - perma_total_2x

    # KPI Strip
    best_cap_row = caps.loc[caps["cap_pts"].idxmax()]
    worst_cap_row = caps.loc[caps["cap_pts"].idxmin()]
    top_mgr = board.iloc[0]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Captaincy King", top_mgr["manager"], f"{int(top_mgr['cap_pts']):,} pts ({top_mgr['hit_rate']:.0f}% hit rate)")
    k2.metric(f"Perma-Captain ({perma_name})", f"{perma_total_2x:,} pts", "If captained every GW (2x)")
    k3.metric("Biggest Haul", f"{best_cap_row['web_name']} ({int(best_cap_row['cap_pts'])} pts)", f"{best_cap_row['manager']} • GW {int(best_cap_row['event'])}")
    k4.metric("Worst Armband", f"{worst_cap_row['web_name']} ({int(worst_cap_row['cap_pts'])} pts)", f"{worst_cap_row['manager']} • GW {int(worst_cap_row['event'])}", delta_color="inverse")

    st.subheader("Captaincy Leaderboard")
    disp = board[
        ["manager", "cap_pts", "avg_pts", "vs_perma", "hit_rate", "returns", "blanks", "best_haul", "worst_call", "unique_caps"]
    ].rename(
        columns={
            "manager": "Manager",
            "cap_pts": "Cap Pts",
            "avg_pts": "Avg / GW",
            "vs_perma": f"vs Perma-{perma_name}",
            "hit_rate": "Hit Rate (%)",
            "returns": "Returns (5+)",
            "blanks": "Blanks (<=3)",
            "best_haul": "Best GW",
            "worst_call": "Worst GW",
            "unique_caps": "Unique Caps",
        }
    )
    st.dataframe(
        style_dark_table(
            disp,
            label_col="Manager",
            signed_cols=[f"vs Perma-{perma_name}"],
            red_if_neg_cols=[f"vs Perma-{perma_name}"],
            float_cols=["Avg / GW", "Hit Rate (%)"],
        ),
        hide_index=True,
        width="stretch",
    )

    # GW-by-GW Captaincy Matrix
    st.subheader("GW-by-GW Captaincy Picks")
    caps["cell"] = caps.apply(
        lambda r: f"{r['web_name']} ({int(r['cap_pts'])}{' TC' if r['mult'] == 3 else ''})",
        axis=1,
    )
    piv = (
        caps.pivot_table(index="event", columns="manager", values="cell", aggfunc="first")
        .sort_index(ascending=False)
        .reset_index()
        .rename(columns={"event": "GW"})
    )
    st.dataframe(piv, hide_index=True, width="stretch")
