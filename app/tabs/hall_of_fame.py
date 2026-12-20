from typing import List, Tuple

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import LINE_COLORS, style_dark_table


def _longest_streak(events_df: pd.DataFrame, target_col: str) -> Tuple[str, int, str]:
    """Return (manager, max_streak, span_label) for consecutive True values in target_col."""
    best_mgr, best_len, best_span = "-", 0, ""

    for mgr, grp in events_df.groupby("manager"):
        grp = grp.sort_values(["season_sort", "event"]).reset_index(drop=True)
        cur_len = 0
        start_lbl = ""
        for _, row in grp.iterrows():
            if row[target_col]:
                lbl = f"{row['season']} GW{int(row['event'])}"
                if cur_len == 0:
                    start_lbl = lbl
                cur_len += 1
                if cur_len > best_len:
                    best_len = cur_len
                    best_mgr = mgr
                    best_span = f"{start_lbl} → {lbl}" if start_lbl != lbl else start_lbl
            else:
                cur_len = 0

    return best_mgr, best_len, best_span


def _render_record_cards(records: List[dict]) -> None:
    """Render a 3-column grid of FPL-styled Hall of Fame record cards."""
    st.markdown(
        """
        <style>
        .hof-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 12px;
            margin-bottom: 18px;
        }
        @media (max-width: 900px) {
            .hof-grid { grid-template-columns: repeat(2, 1fr); }
        }
        @media (max-width: 600px) {
            .hof-grid { grid-template-columns: 1fr; }
        }
        .hof-card {
            background-color: #26002b;
            border: 1px solid #4a1550;
            border-radius: 8px;
            padding: 14px 16px;
        }
        .hof-card.pos {
            background-image: linear-gradient(90deg, #00ff87, #04f5ff);
            background-size: 100% 3px;
            background-repeat: no-repeat;
        }
        .hof-card.neg {
            background-image: linear-gradient(90deg, #ff2882, #f97316);
            background-size: 100% 3px;
            background-repeat: no-repeat;
        }
        .hof-card.neutral {
            background-image: linear-gradient(90deg, #04f5ff, #a855f7);
            background-size: 100% 3px;
            background-repeat: no-repeat;
        }
        .hof-title {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #d8c8db;
            font-weight: 700;
            margin-bottom: 6px;
        }
        .hof-value {
            font-size: 1.45rem;
            font-weight: 800;
            color: #ffffff;
            line-height: 1.2;
        }
        .hof-sub {
            font-size: 0.80rem;
            color: #c4b5c8;
            margin-top: 4px;
        }
        .hof-accent-pos { color: #00ff87; font-weight: 700; }
        .hof-accent-neg { color: #ff2882; font-weight: 700; }
        .hof-accent-neu { color: #04f5ff; font-weight: 700; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    cards_html = []
    for rec in records:
        tone = rec.get("tone", "neutral")
        accent_cls = (
            "hof-accent-pos"
            if tone == "pos"
            else ("hof-accent-neg" if tone == "neg" else "hof-accent-neu")
        )
        cards_html.append(
            f'<div class="hof-card {tone}">'
            f'<div class="hof-title">{rec["title"]}</div>'
            f'<div class="hof-value">{rec["holder"]} '
            f'<span class="{accent_cls}">{rec["stat"]}</span></div>'
            f'<div class="hof-sub">{rec["detail"]}</div>'
            f'</div>'
        )

    st.markdown(f'<div class="hof-grid">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def _compute_gw_records(gw_pts: pd.DataFrame, df_main: pd.DataFrame) -> List[dict]:
    """Compute GW-level Hall of Fame records across all combined seasons."""
    if gw_pts.empty:
        return []

    gw_agg = (
        gw_pts.groupby(["season", "season_sort", "event"])
        .agg(
            gw_avg=("pts", "mean"),
            gw_max=("pts", "max"),
            gw_min=("pts", "min"),
            gw_sum=("pts", "sum"),
        )
        .reset_index()
    )

    second_scores = (
        gw_pts.sort_values(["season_sort", "event", "pts"], ascending=[True, True, False])
        .groupby(["season_sort", "event"], as_index=False)
        .nth(1)[["season_sort", "event", "pts"]]
        .rename(columns={"pts": "gw_second"})
    )
    gw_agg = gw_agg.merge(second_scores, on=["season_sort", "event"], how="left")
    gw_agg["win_margin"] = gw_agg["gw_max"] - gw_agg["gw_second"]
    gw_agg["spread"] = gw_agg["gw_max"] - gw_agg["gw_min"]

    gw_pts = gw_pts.merge(
        gw_agg[["season_sort", "event", "gw_avg", "gw_max", "gw_min"]],
        on=["season_sort", "event"],
        how="left",
    )
    gw_pts["var_from_avg"] = gw_pts["pts"] - gw_pts["gw_avg"]
    gw_pts["is_win"] = gw_pts["pts"] == gw_pts["gw_max"]
    gw_pts["is_last"] = gw_pts["pts"] == gw_pts["gw_min"]

    records = []

    # 1. Highest GW Score
    hi = gw_pts.loc[gw_pts["pts"].idxmax()]
    records.append({
        "title": "Highest GW Score",
        "holder": hi["manager"],
        "stat": f"{int(hi['pts'])} pts",
        "detail": f"{hi['season']} • GW{int(hi['event'])} (League avg: {hi['gw_avg']:.1f})",
        "tone": "pos",
    })

    # 2. Lowest GW Score
    lo = gw_pts.loc[gw_pts["pts"].idxmin()]
    records.append({
        "title": "Lowest GW Score",
        "holder": lo["manager"],
        "stat": f"{int(lo['pts'])} pts",
        "detail": f"{lo['season']} • GW{int(lo['event'])} (League avg: {lo['gw_avg']:.1f})",
        "tone": "neg",
    })

    # 3. Largest GW Victory Margin (1st vs 2nd)
    if gw_agg["win_margin"].notna().any():
        wm = gw_agg.loc[gw_agg["win_margin"].idxmax()]
        win_mgr = gw_pts[
            (gw_pts["season_sort"] == wm["season_sort"])
            & (gw_pts["event"] == wm["event"])
            & (gw_pts["is_win"])
        ]["manager"].iloc[0]
        records.append({
            "title": "Largest GW Win Margin",
            "holder": win_mgr,
            "stat": f"+{int(wm['win_margin'])} pts",
            "detail": f"{wm['season']} • GW{int(wm['event'])} ({int(wm['gw_max'])} vs 2nd on {int(wm['gw_second'])})",
            "tone": "pos",
        })

    # 4. Biggest GW Blowout (1st vs Last)
    sp = gw_agg.loc[gw_agg["spread"].idxmax()]
    sp_win = gw_pts[
        (gw_pts["season_sort"] == sp["season_sort"])
        & (gw_pts["event"] == sp["event"])
        & (gw_pts["is_win"])
    ]["manager"].iloc[0]
    sp_los = gw_pts[
        (gw_pts["season_sort"] == sp["season_sort"])
        & (gw_pts["event"] == sp["event"])
        & (gw_pts["is_last"])
    ]["manager"].iloc[0]
    records.append({
        "title": "Biggest GW Blowout (1st vs Last)",
        "holder": f"{sp['season']} GW{int(sp['event'])}",
        "stat": f"{int(sp['spread'])} pt gap",
        "detail": f"{sp_win} ({int(sp['gw_max'])}) vs {sp_los} ({int(sp['gw_min'])})",
        "tone": "neutral",
    })

    # 5. Largest Positive Variance from Average
    vp = gw_pts.loc[gw_pts["var_from_avg"].idxmax()]
    records.append({
        "title": "Biggest Haul vs League Avg",
        "holder": vp["manager"],
        "stat": f"+{vp['var_from_avg']:.1f}",
        "detail": f"{vp['season']} • GW{int(vp['event'])} ({int(vp['pts'])} pts vs {vp['gw_avg']:.1f} avg)",
        "tone": "pos",
    })

    # 6. Largest Negative Variance from Average
    vn = gw_pts.loc[gw_pts["var_from_avg"].idxmin()]
    records.append({
        "title": "Biggest Stinker vs League Avg",
        "holder": vn["manager"],
        "stat": f"{vn['var_from_avg']:.1f}",
        "detail": f"{vn['season']} • GW{int(vn['event'])} ({int(vn['pts'])} pts vs {vn['gw_avg']:.1f} avg)",
        "tone": "neg",
    })

    # 7. Longest GW Win Streak
    w_mgr, w_len, w_span = _longest_streak(gw_pts, "is_win")
    records.append({
        "title": "Longest GW Win Streak",
        "holder": w_mgr,
        "stat": f"{w_len} in a row",
        "detail": f"Unstoppable run ({w_span})",
        "tone": "pos",
    })

    # 8. Longest Wooden Spoon Streak
    l_mgr, l_len, l_span = _longest_streak(gw_pts, "is_last")
    records.append({
        "title": "Longest Last-Place Streak",
        "holder": l_mgr,
        "stat": f"{l_len} in a row",
        "detail": f"Basement dwell ({l_span})",
        "tone": "neg",
    })

    # 9. Biggest Bench Disaster (Current Season from out_main)
    if not df_main.empty:
        benched = df_main[(df_main["is_bench"] == 1) & (df_main["is_chip_benchboost"] == 0)]
        if not benched.empty:
            bench_gw = benched.groupby(["event", "manager"], as_index=False)["sum_total_points"].sum()
            bd = bench_gw.loc[bench_gw["sum_total_points"].idxmax()]
            records.append({
                "title": "Biggest Bench Disaster (This Season)",
                "holder": bd["manager"],
                "stat": f"{int(bd['sum_total_points'])} pts",
                "detail": f"Left rotting on the bench in GW{int(bd['event'])}",
                "tone": "neg",
            })

    # 10. Highest Scoring Collective League GW
    hi_lg = gw_agg.loc[gw_agg["gw_sum"].idxmax()]
    records.append({
        "title": "Highest Scoring League GW",
        "holder": f"{hi_lg['season']} GW{int(hi_lg['event'])}",
        "stat": f"{int(hi_lg['gw_sum'])} pts",
        "detail": f"League average of {hi_lg['gw_avg']:.1f} pts per manager",
        "tone": "pos",
    })

    # 11. Lowest Scoring Collective League GW
    lo_lg = gw_agg.loc[gw_agg["gw_sum"].idxmin()]
    records.append({
        "title": "Lowest Scoring League GW",
        "holder": f"{lo_lg['season']} GW{int(lo_lg['event'])}",
        "stat": f"{int(lo_lg['gw_sum'])} pts",
        "detail": f"Collective disaster ({lo_lg['gw_avg']:.1f} avg)",
        "tone": "neg",
    })

    # 12. Biggest Chaos Merchant (Highest Std Dev)
    std_s = gw_pts.groupby("manager")["pts"].std().dropna()
    if not std_s.empty:
        chaos_mgr = std_s.idxmax()
        records.append({
            "title": "Biggest Chaos Merchant",
            "holder": chaos_mgr,
            "stat": f"±{std_s[chaos_mgr]:.1f} std",
            "detail": f"Most unpredictable (Mr. Consistent: {std_s.idxmin()} ±{std_s.min():.1f})",
            "tone": "neutral",
        })

    return records


def render_hall_of_fame_tab(
    df_past: pd.DataFrame,
    df_main: pd.DataFrame,
    df_hist_gw: pd.DataFrame,
    current_season_lbl: str = "26/27",
) -> None:
    st.caption("All-Time Record Book (Historical + Live), Career Leaderboard & Historical Overall Rank")

    # Build current season GW totals
    live_gw = pd.DataFrame(columns=["season", "season_sort", "event", "manager", "pts"])
    if not df_main.empty:
        live_gw = (
            df_main.groupby(["event", "manager"], as_index=False)["total_points_net_transfer"]
            .sum()
            .rename(columns={"total_points_net_transfer": "pts"})
        )
        live_gw["season"] = current_season_lbl
        live_gw["season_sort"] = 9999
        live_gw["event"] = live_gw["event"].astype(int)
        live_gw = live_gw[["season", "season_sort", "event", "manager", "pts"]]

    has_hist = not df_hist_gw.empty
    if has_hist:
        scope = st.radio(
            "Record Book Scope",
            options=["All-Time (All Seasons)", f"Current Season ({current_season_lbl})"],
            horizontal=True,
            key="hof_scope",
        )
        gw_pool = (
            pd.concat([df_hist_gw, live_gw], ignore_index=True)
            if scope.startswith("All-Time")
            else live_gw
        )
    else:
        gw_pool = live_gw

    # --- 1. Gameweek Record Book ---
    n_seasons = gw_pool["season"].nunique() if not gw_pool.empty else 0
    st.subheader(f"Gameweek Record Book ({n_seasons} {'Season' if n_seasons == 1 else 'Seasons'})")
    records = _compute_gw_records(gw_pool, df_main)
    if records:
        _render_record_cards(records)
    else:
        st.info("No gameweek data available.")

    # --- 2. Top 10 Best & Worst GW Scores Tables ---
    if not gw_pool.empty:
        c_hi, c_lo = st.columns(2, gap="medium")
        with c_hi:
            st.subheader("Top 10 Highest GW Scores")
            top10 = (
                gw_pool.sort_values("pts", ascending=False)
                .head(10)[["manager", "season", "event", "pts"]]
                .rename(columns={"manager": "Manager", "season": "Season", "event": "GW", "pts": "Points"})
            )
            st.dataframe(
                style_dark_table(top10, label_col="Manager", signed_cols=[], red_if_neg_cols=[]),
                hide_index=True,
                width="stretch",
            )
        with c_lo:
            st.subheader("Bottom 10 Lowest GW Scores")
            bot10 = (
                gw_pool.sort_values("pts", ascending=True)
                .head(10)[["manager", "season", "event", "pts"]]
                .rename(columns={"manager": "Manager", "season": "Season", "event": "GW", "pts": "Points"})
            )
            st.dataframe(
                style_dark_table(bot10, label_col="Manager", signed_cols=[], red_if_neg_cols=[]),
                hide_index=True,
                width="stretch",
            )

    st.divider()

    # --- 3. Multi-Season Career Leaderboard (df_past) ---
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

    goat_or = career.iloc[0]
    highest_pts_row = df.loc[df["total_points"].idxmax()]
    veteran = career.sort_values("seasons", ascending=False).iloc[0]

    k1, k2, k3 = st.columns(3)
    k1.metric("Best-Ever Overall Rank", f"{goat_or['manager']}", f"#{int(goat_or['best_rank']):,}")
    k2.metric(
        "Highest Single-Season Score",
        f"{highest_pts_row['manager']} ({int(highest_pts_row['total_points']):,})",
        f"Season {highest_pts_row['season_name']}",
    )
    k3.metric("Most Experienced", veteran["manager"], f"{int(veteran['seasons'])} seasons played")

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
        font=dict(color="#d8c8db"),
        height=390,
        margin=dict(l=50, r=20, t=50, b=30),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        xaxis=dict(showgrid=False, categoryorder="array", categoryarray=seasons_sorted),
        yaxis=dict(type="log", autorange="reversed", title="Overall Rank (Log)", gridcolor="#3d0f44"),
    )
    st.plotly_chart(fig, width="stretch")

    st.subheader("Season-by-Season Points")
    piv = (
        df.pivot_table(index="season_name", columns="manager", values="total_points", aggfunc="first")
        .reindex(index=reversed(seasons_sorted), columns=managers)
        .reset_index()
        .rename(columns={"season_name": "Season"})
    )
    st.dataframe(piv, hide_index=True, width="stretch")