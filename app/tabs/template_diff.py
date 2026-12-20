import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import style_dark_table


def render_template_diff_tab(df_main: pd.DataFrame) -> None:
    st.caption("Template vs Maverick Ownership & Mini-League Squad Overlap Heatmap")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    work = df_main.copy()
    work["own_pct"] = pd.to_numeric(work["selected_by_percent"], errors="coerce").fillna(0.0)
    latest_gw = int(work["event"].max())

    scope = st.radio(
        "Scope",
        options=[f"Latest GW (GW{latest_gw})", "Full Season Average"],
        horizontal=True,
        key="td_scope",
    )
    use_latest = scope.startswith("Latest")

    sliced = work[work["event"] == latest_gw] if use_latest else work
    starters = sliced[sliced["is_bench"] == 0]

    # 1. Template Score (avg ownership % of starting XI)
    own_df = (
        starters.groupby("manager", as_index=False)
        .agg(
            avg_ownership=("own_pct", "mean"),
            diffs_under_10=("own_pct", lambda s: int((s < 10.0).sum())),
            template_over_30=("own_pct", lambda s: int((s >= 30.0).sum())),
        )
        .sort_values("avg_ownership", ascending=False)
        .reset_index(drop=True)
    )
    own_df["avg_ownership"] = own_df["avg_ownership"].round(1)
    if not use_latest:
        n_gws = int(work["event"].nunique()) or 1
        own_df["diffs_under_10"] = (own_df["diffs_under_10"] / n_gws).round(1)
        own_df["template_over_30"] = (own_df["template_over_30"] / n_gws).round(1)

    managers = own_df["manager"].tolist()

    # 2. Squad Similarity Matrix (% shared players in 15-man squad)
    gws_to_eval = [latest_gw] if use_latest else sorted(work["event"].dropna().astype(int).unique().tolist())
    sim_accum = pd.DataFrame(0.0, index=managers, columns=managers)

    for gw in gws_to_eval:
        gw_slice = work[work["event"] == gw]
        squads = {
            m: set(gw_slice[gw_slice["manager"] == m]["pl_player_id"].dropna().astype(int))
            for m in managers
        }
        for m1 in managers:
            for m2 in managers:
                s1, s2 = squads[m1], squads[m2]
                denom = max(len(s1), len(s2), 1)
                sim_accum.at[m1, m2] += (len(s1 & s2) / denom) * 100.0

    sim_matrix = (sim_accum / max(len(gws_to_eval), 1)).round(1)

    c1, c2 = st.columns([1.0, 1.2], gap="medium")

    with c1:
        fig_bar = go.Figure(
            go.Bar(
                x=own_df["manager"],
                y=own_df["avg_ownership"],
                text=[f"{v:.1f}%" for v in own_df["avg_ownership"]],
                textposition="outside",
                marker_color="#60a5fa",
            )
        )
        fig_bar.update_layout(
            title=dict(text="Avg Global Ownership % of Starting XI", font=dict(size=14, color="#ffffff")),
            paper_bgcolor="#161922",
            plot_bgcolor="#161922",
            font=dict(color="#d1d5db"),
            height=370,
            margin=dict(l=40, r=20, t=50, b=30),
            yaxis=dict(title="Avg Ownership (%)", gridcolor="#232733", range=[0, max(own_df["avg_ownership"].max() * 1.2, 10)]),
        )
        st.plotly_chart(fig_bar, width="stretch")

    with c2:
        z_vals = sim_matrix.values
        text_vals = [[f"{v:.0f}%" for v in row] for row in z_vals]
        fig_hm = go.Figure(
            go.Heatmap(
                z=z_vals,
                x=managers,
                y=managers,
                text=text_vals,
                texttemplate="%{text}",
                textfont=dict(color="#ffffff", size=12),
                colorscale=[[0, "#161922"], [0.5, "#1d4ed8"], [1, "#22c55e"]],
                zmin=0,
                zmax=100,
                showscale=False,
            )
        )
        fig_hm.update_layout(
            title=dict(text="Squad Overlap % (15-Man Squad Copycat Detector)", font=dict(size=14, color="#ffffff")),
            paper_bgcolor="#161922",
            plot_bgcolor="#161922",
            font=dict(color="#d1d5db"),
            height=370,
            margin=dict(l=40, r=20, t=50, b=30),
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig_hm, width="stretch")

    st.subheader("Template vs Differential Summary")
    lbl_diff = "Differentials (<10%)" if use_latest else "Avg Diffs / GW (<10%)"
    lbl_tmpl = "Template (>=30%)" if use_latest else "Avg Template / GW (>=30%)"
    disp = own_df.rename(
        columns={
            "manager": "Manager",
            "avg_ownership": "Avg XI Ownership (%)",
            "diffs_under_10": lbl_diff,
            "template_over_30": lbl_tmpl,
        }
    )
    st.dataframe(
        style_dark_table(
            disp,
            label_col="Manager",
            signed_cols=[],
            red_if_neg_cols=[],
            float_cols=["Avg XI Ownership (%)"] + ([] if use_latest else [lbl_diff, lbl_tmpl]),
        ),
        hide_index=True,
        width="stretch",
    )
