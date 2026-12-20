import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import LINE_COLORS, style_dark_table


def render_hall_of_fame_tab(df_past: pd.DataFrame) -> None:
    st.caption("Multi-Season Career Leaderboard & Historical Overall Rank Progression")

    if df_past.empty:
        st.info("No historical season data found in `df_past`.")
        return

    df = df_past.copy()
    df["total_points"] = pd.to_numeric(df["total_points"], errors="coerce")
    df["rank"] = pd.to_numeric(df["rank"], errors="coerce")
    df = df.dropna(subset=["season_name", "total_points", "rank"])

    if df.empty:
        st.info("No valid past season records found.")
        return

    career = (
        df.groupby("manager", as_index=False)
        .agg(
            seasons=("season_name", "nunique"),
            best_rank=("rank", "min"),
            worst_rank=("rank", "max"),
            avg_rank=("rank", "mean"),
            best_pts=("total_points", "max"),
            avg_pts=("total_points", "mean"),
            career_pts=("total_points", "sum"),
        )
        .sort_values("best_rank", ascending=True)
        .reset_index(drop=True)
    )
    career["avg_rank"] = career["avg_rank"].round(0)
    career["avg_pts"] = career["avg_pts"].round(1)

    # KPI Strip
    goat_or = career.iloc[0]
    highest_pts_row = df.loc[df["total_points"].idxmax()]
    veteran = career.sort_values("seasons", ascending=False).iloc[0]

    k1, k2, k3 = st.columns(3)
    k1.metric("Best-Ever Overall Rank", f"{goat_or['manager']}", f"#{int(goat_or['best_rank']):,}")
    k2.metric("Highest Single-Season Score", f"{highest_pts_row['manager']} ({int(highest_pts_row['total_points']):,})", f"Season {highest_pts_row['season_name']}")
    k3.metric("Most Experienced", veteran["manager"], f"{int(veteran['seasons'])} seasons played")

    # Career Leaderboard
    st.subheader("Career Leaderboard")
    disp = career.rename(
        columns={
            "manager": "Manager",
            "seasons": "Seasons",
            "best_rank": "Best OR",
            "worst_rank": "Worst OR",
            "avg_rank": "Avg OR",
            "best_pts": "Best Season Pts",
            "avg_pts": "Avg Season Pts",
            "career_pts": "Career Total Pts",
        }
    )
    st.dataframe(
        style_dark_table(
            disp,
            label_col="Manager",
            signed_cols=[],
            red_if_neg_cols=[],
            float_cols=["Avg Season Pts"],
        ),
        hide_index=True,
        width="stretch",
    )

    # Overall Rank History Chart (Inverted Log Scale)
    seasons_sorted = sorted(df["season_name"].unique().tolist())
    managers = career["manager"].tolist()

    fig = go.Figure()
    for i, mgr in enumerate(managers):
        sub = df[df["manager"] == mgr].sort_values("season_name")
        color = LINE_COLORS[i % len(LINE_COLORS)]
        fig.add_trace(
            go.Scatter(
                x=sub["season_name"],
                y=sub["rank"],
                mode="lines+markers",
                name=mgr,
                line=dict(color=color, width=2.5),
                marker=dict(size=8, color=color),
                hovertemplate=f"<b>{mgr}</b><br>%{{x}}: OR #%{{y:,}}<extra></extra>",
            )
        )
    fig.update_layout(
        title=dict(text="Historical Overall Rank by Season (Higher = Better)", font=dict(size=15, color="#ffffff")),
        paper_bgcolor="#26002b",
        plot_bgcolor="#26002b",
        font=dict(color="#d1d5db"),
        height=390,
        margin=dict(l=50, r=20, t=50, b=30),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        xaxis=dict(showgrid=False, categoryorder="array", categoryarray=seasons_sorted),
        yaxis=dict(type="log", autorange="reversed", title="Overall Rank (Log)", gridcolor="#232733"),
    )
    st.plotly_chart(fig, width="stretch")

    # Season-by-Season Points Matrix
    st.subheader("Season-by-Season Points")
    piv = (
        df.pivot_table(index="season_name", columns="manager", values="total_points", aggfunc="first")
        .reindex(index=reversed(seasons_sorted), columns=managers)
        .reset_index()
        .rename(columns={"season_name": "Season"})
    )
    st.dataframe(piv, hide_index=True, width="stretch")
