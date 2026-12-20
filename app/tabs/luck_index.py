import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import LINE_COLORS, style_dark_table


def render_luck_index_tab(df_main: pd.DataFrame) -> None:
    st.caption("Fraud Watch — Actual Goals & Assists vs Expected Goal Involvements (xGI)")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    active = df_main[(df_main["is_bench"] == 0) | (df_main["is_chip_benchboost"] == 1)].copy()
    active["actual_gi"] = active["sum_goals_scored"].fillna(0) + active["sum_assists"].fillna(0)
    active["exp_gi"] = active["sum_expected_goals"].fillna(0) + active["sum_expected_assists"].fillna(0)

    agg = (
        active.groupby("manager", as_index=False)
        .agg(
            goals=("sum_goals_scored", "sum"),
            xg=("sum_expected_goals", "sum"),
            assists=("sum_assists", "sum"),
            xa=("sum_expected_assists", "sum"),
            actual_gi=("actual_gi", "sum"),
            exp_gi=("exp_gi", "sum"),
        )
    )
    agg["goals_luck"] = (agg["goals"] - agg["xg"]).round(2)
    agg["assists_luck"] = (agg["assists"] - agg["xa"]).round(2)
    agg["total_luck"] = (agg["actual_gi"] - agg["exp_gi"]).round(2)
    agg = agg.sort_values("total_luck", ascending=False).reset_index(drop=True)

    jammiest = agg.iloc[0]
    unluckiest = agg.iloc[-1]

    k1, k2 = st.columns(2)
    k1.metric("Jammiest Manager (Biggest Overperformer)", jammiest["manager"], f"{jammiest['total_luck']:+.1f} G+A above xGI")
    k2.metric("Unluckiest Finisher", unluckiest["manager"], f"{unluckiest['total_luck']:+.1f} G+A vs xGI", delta_color="inverse")

    c1, c2 = st.columns(2, gap="medium")

    # 1. Scatter plot Actual G+A vs xGI
    with c1:
        min_v = float(min(agg["exp_gi"].min(), agg["actual_gi"].min())) - 5
        max_v = float(max(agg["exp_gi"].max(), agg["actual_gi"].max())) + 5
        fig_sc = go.Figure()
        fig_sc.add_trace(
            go.Scatter(
                x=[min_v, max_v],
                y=[min_v, max_v],
                mode="lines",
                name="Expected (y = x)",
                line=dict(color="#6b7280", dash="dash"),
                showlegend=False,
            )
        )
        for i, row in agg.iterrows():
            color = LINE_COLORS[i % len(LINE_COLORS)]
            fig_sc.add_trace(
                go.Scatter(
                    x=[row["exp_gi"]],
                    y=[row["actual_gi"]],
                    mode="markers+text",
                    name=row["manager"],
                    text=[row["manager"]],
                    textposition="top center",
                    marker=dict(size=14, color=color),
                    hovertemplate=f"<b>{row['manager']}</b><br>xGI: %{{x:.1f}}<br>Actual G+A: %{{y:.0f}}<br>Luck: {row['total_luck']:+.1f}<extra></extra>",
                )
            )
        fig_sc.update_layout(
            title=dict(text="Actual G+A vs Expected G+A (Above Line = Lucky)", font=dict(size=14, color="#ffffff")),
            paper_bgcolor="#161922",
            plot_bgcolor="#161922",
            font=dict(color="#d1d5db"),
            height=370,
            margin=dict(l=40, r=20, t=50, b=40),
            showlegend=False,
            xaxis=dict(title="Expected Goal Involvements (xGI)", gridcolor="#232733"),
            yaxis=dict(title="Actual Goals + Assists", gridcolor="#232733"),
        )
        st.plotly_chart(fig_sc, width="stretch")

    # 2. Cumulative Luck Trend by GW
    with c2:
        gw_luck = (
            active.groupby(["event", "manager"], as_index=False)[["actual_gi", "exp_gi"]]
            .sum()
            .sort_values("event")
        )
        gw_luck["gw_diff"] = gw_luck["actual_gi"] - gw_luck["exp_gi"]
        gw_luck["cum_luck"] = gw_luck.groupby("manager")["gw_diff"].cumsum()

        fig_ln = go.Figure()
        for i, mgr in enumerate(agg["manager"].tolist()):
            sub = gw_luck[gw_luck["manager"] == mgr]
            color = LINE_COLORS[i % len(LINE_COLORS)]
            fig_ln.add_trace(
                go.Scatter(
                    x=[f"GW{int(e)}" for e in sub["event"]],
                    y=sub["cum_luck"].round(2),
                    mode="lines+markers",
                    name=mgr,
                    line=dict(color=color, width=2.3),
                    marker=dict(size=6, color=color),
                )
            )
        fig_ln.update_layout(
            title=dict(text="Cumulative Luck Trend (Actual G+A minus xGI)", font=dict(size=14, color="#ffffff")),
            paper_bgcolor="#161922",
            plot_bgcolor="#161922",
            font=dict(color="#d1d5db"),
            height=370,
            margin=dict(l=40, r=20, t=50, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
            xaxis=dict(showgrid=False),
            yaxis=dict(title="Cumulative Luck (G+A)", gridcolor="#232733", zeroline=True, zerolinecolor="#6b7280"),
        )
        st.plotly_chart(fig_ln, width="stretch")

    st.subheader("Fraud Watch Table")
    disp = agg[
        ["manager", "goals", "xg", "goals_luck", "assists", "xa", "assists_luck", "total_luck"]
    ].rename(
        columns={
            "manager": "Manager",
            "goals": "Goals",
            "xg": "xG",
            "goals_luck": "G vs xG",
            "assists": "Assists",
            "xa": "xA",
            "assists_luck": "A vs xA",
            "total_luck": "Total Luck (G+A vs xGI)",
        }
    )
    st.dataframe(
        style_dark_table(
            disp,
            label_col="Manager",
            signed_cols=["G vs xG", "A vs xA", "Total Luck (G+A vs xGI)"],
            red_if_neg_cols=["G vs xG", "A vs xA", "Total Luck (G+A vs xGI)"],
            float_cols=["xG", "G vs xG", "xA", "A vs xA", "Total Luck (G+A vs xGI)"],
        ),
        hide_index=True,
        width="stretch",
    )
