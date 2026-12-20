import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import LINE_COLORS, style_dark_table


def _build_prob_chart(
    df: pd.DataFrame,
    managers: list,
    y_col: str,
    title: str,
) -> go.Figure:
    fig = go.Figure()
    for i, mgr in enumerate(managers):
        sub = df[df["manager"] == mgr].sort_values("run_timestamp")
        color = LINE_COLORS[i % len(LINE_COLORS)]
        fig.add_trace(
            go.Scatter(
                x=sub["run_label"],
                y=sub[y_col],
                mode="lines+markers",
                name=mgr,
                line=dict(color=color, width=2.5),
                marker=dict(size=7, color=color),
                hovertemplate=f"<b>{mgr}</b><br>%{{x}}: %{{y:.1f}}%<extra></extra>",
            )
        )
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#ffffff")),
        paper_bgcolor="#26002b",
        plot_bgcolor="#26002b",
        font=dict(color="#d1d5db"),
        height=360,
        margin=dict(l=40, r=20, t=50, b=30),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        xaxis=dict(showgrid=False),
        yaxis=dict(title="Probability (%)", range=[0, 102], gridcolor="#232733"),
    )
    return fig


def render_odds_history_tab(df_odds_hist: pd.DataFrame) -> None:
    st.caption("Title & Forfeit Probability Movement Across Simulation Runs")

    if df_odds_hist.empty:
        st.info("No Monte Carlo history found in `odds_tunable`. Run `python main.py --odds-only` first.")
        return

    df = df_odds_hist.copy()
    df["run_label"] = df["run_timestamp"].astype(str).str.slice(0, 16)
    runs = sorted(df["run_timestamp"].dropna().unique().tolist())

    latest_ts = runs[-1]
    latest_df = df[df["run_timestamp"] == latest_ts].sort_values("win_prob_pct", ascending=False)
    managers = latest_df["manager"].tolist()

    # KPI Strip: Favourite, Forfeit Favourite, Biggest Mover (if >= 2 runs)
    fav = latest_df.iloc[0]
    spoon = latest_df.sort_values("last_place_prob_pct", ascending=False).iloc[0]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Title Favourite", f"{fav['manager']} ({fav['bookies_odds']})", f"{fav['win_prob_pct']:.1f}% Win Prob")
    k2.metric("Forfeit Favourite", f"{spoon['manager']} ({spoon['bookies_odds_last_place']})", f"{spoon['last_place_prob_pct']:.1f}% Last Place", delta_color="inverse")

    if len(runs) >= 2:
        prev_ts = runs[-2]
        prev_df = df[df["run_timestamp"] == prev_ts][["manager", "win_prob_pct", "last_place_prob_pct"]]
        comp = latest_df.merge(prev_df, on="manager", suffixes=("", "_prev"))
        comp["win_delta"] = comp["win_prob_pct"] - comp["win_prob_pct_prev"]
        comp["last_delta"] = comp["last_place_prob_pct"] - comp["last_place_prob_pct_prev"]

        top_riser = comp.loc[comp["win_delta"].idxmax()]
        top_faller = comp.loc[comp["win_delta"].idxmin()]
        k3.metric("Biggest Title Riser", top_riser["manager"], f"{top_riser['win_delta']:+.1f}% vs prev run")
        k4.metric("Biggest Title Faller", top_faller["manager"], f"{top_faller['win_delta']:+.1f}% vs prev run")
    else:
        k3.metric("Runs Logged", f"{len(runs)}", "Run again next GW to track deltas")
        k4.metric("Remaining GWs", f"{int(latest_df['remaining_gws'].iloc[0])}")

    # Dual charts
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.plotly_chart(_build_prob_chart(df, managers, "win_prob_pct", "Title Win Probability (%)"), width="stretch")
    with c2:
        st.plotly_chart(_build_prob_chart(df, managers, "last_place_prob_pct", "Last Place / Forfeit Probability (%)"), width="stretch")

    # Latest Snapshot Table
    st.subheader(f"Latest Odds Snapshot ({str(latest_ts)[:16]})")
    snap = latest_df[
        [
            "manager",
            "win_prob_pct",
            "bookies_odds",
            "decimal_odds",
            "last_place_prob_pct",
            "bookies_odds_last_place",
            "decimal_odds_last_place",
        ]
    ].rename(
        columns={
            "manager": "Manager",
            "win_prob_pct": "Win %",
            "bookies_odds": "Win Odds",
            "decimal_odds": "Win Dec",
            "last_place_prob_pct": "Last %",
            "bookies_odds_last_place": "Lose Odds",
            "decimal_odds_last_place": "Lose Dec",
        }
    )
    st.dataframe(
        style_dark_table(snap, label_col="Manager", signed_cols=[], red_if_neg_cols=[], float_cols=["Win %", "Win Dec", "Last %", "Lose Dec"]),
        hide_index=True,
        width="stretch",
    )
