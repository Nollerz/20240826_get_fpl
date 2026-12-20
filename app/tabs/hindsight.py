import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.common import style_dark_table


def _optimal_squad_score(gw_df: pd.DataFrame) -> tuple:
    """Compute optimal valid FPL XI + optimal captain from a manager's 15-man squad."""
    is_bb = int(gw_df["is_chip_benchboost"].max()) == 1
    is_tc = int(gw_df["is_chip_triple_captain"].max()) == 1
    cap_mult = 3 if is_tc else 2

    pts_series = gw_df["sum_total_points"].fillna(0).astype(int)
    if is_bb:
        base_xi = int(pts_series.sum())
        max_player_pts = int(pts_series.max()) if not pts_series.empty else 0
        opt_total = base_xi + max_player_pts * (cap_mult - 1)
        return opt_total, base_xi, max_player_pts * (cap_mult - 1)

    gks = gw_df[gw_df["element_type"] == 1].sort_values("sum_total_points", ascending=False)
    defs = gw_df[gw_df["element_type"] == 2].sort_values("sum_total_points", ascending=False)
    mids = gw_df[gw_df["element_type"] == 3].sort_values("sum_total_points", ascending=False)
    fwds = gw_df[gw_df["element_type"] == 4].sort_values("sum_total_points", ascending=False)

    # Mandatory minimums: 1 GK, 3 DEF, 2 MID, 1 FWD (7 players)
    picked = pd.concat([gks.head(1), defs.head(3), mids.head(2), fwds.head(1)])
    # Remaining 4 outfield slots from remaining DEF/MID/FWD (max 5 DEF, 5 MID, 3 FWD automatically respected by 15-man squad limits)
    rem_outfield = pd.concat([defs.iloc[3:], mids.iloc[2:], fwds.iloc[1:]]).sort_values(
        "sum_total_points", ascending=False
    )
    xi = pd.concat([picked, rem_outfield.head(4)])

    xi_pts = xi["sum_total_points"].fillna(0).astype(int)
    base_xi = int(xi_pts.sum())
    best_cap_extra = int(xi_pts.max()) * (cap_mult - 1) if not xi_pts.empty else 0
    return base_xi + best_cap_extra, base_xi, best_cap_extra


def render_hindsight_tab(df_main: pd.DataFrame) -> None:
    st.caption("Actual Points vs Optimal XI + Optimal Captain From Your Own 15-Man Squad")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    records = []
    for (ev, mgr), grp in df_main.groupby(["event", "manager"]):
        actual_total = int(grp["total_points_active"].fillna(0).sum())
        actual_active = grp[(grp["is_bench"] == 0) | (grp["is_chip_benchboost"] == 1)]
        actual_base_xi = int(actual_active["sum_total_points"].fillna(0).sum())
        actual_cap_extra = actual_total - actual_base_xi

        opt_total, opt_base_xi, opt_cap_extra = _optimal_squad_score(grp)
        bench_loss = max(0, opt_base_xi - actual_base_xi)
        cap_loss = max(0, opt_cap_extra - actual_cap_extra)
        total_loss = max(0, opt_total - actual_total)

        records.append(
            {
                "event": int(ev),
                "manager": mgr,
                "actual_pts": actual_total,
                "optimal_pts": opt_total,
                "bench_loss": -bench_loss,
                "cap_loss": -cap_loss,
                "total_loss": -total_loss,
            }
        )

    res = pd.DataFrame(records)
    summary = (
        res.groupby("manager", as_index=False)
        .agg(
            actual_pts=("actual_pts", "sum"),
            optimal_pts=("optimal_pts", "sum"),
            bench_loss=("bench_loss", "sum"),
            cap_loss=("cap_loss", "sum"),
            total_loss=("total_loss", "sum"),
        )
    )
    summary["efficiency_pct"] = ((summary["actual_pts"] / summary["optimal_pts"].replace(0, 1)) * 100).round(1)
    summary = summary.sort_values("efficiency_pct", ascending=False).reset_index(drop=True)

    # KPI Strip
    best_eff = summary.iloc[0]
    worst_eff = summary.iloc[-1]
    worst_gw = res.loc[res["total_loss"].idxmin()]

    k1, k2, k3 = st.columns(3)
    k1.metric("Sharpest Manager", best_eff["manager"], f"{best_eff['efficiency_pct']:.1f}% of optimal XI")
    k2.metric("Most Points Left Behind", worst_eff["manager"], f"{int(worst_eff['total_loss']):,} pts lost", delta_color="inverse")
    k3.metric("Biggest Single-GW Shocker", f"{worst_gw['manager']} (GW {int(worst_gw['event'])})", f"{int(worst_gw['total_loss']):,} pts left on bench/armband", delta_color="inverse")

    # Stacked Bar Chart of Points Lost (Bench vs Captaincy)
    fig = go.Figure()
    plot_df = summary.sort_values("total_loss", ascending=True)
    fig.add_trace(go.Bar(name="Lost to Bench", x=plot_df["manager"], y=-plot_df["bench_loss"], marker_color="#f59e0b"))
    fig.add_trace(go.Bar(name="Lost to Captaincy", x=plot_df["manager"], y=-plot_df["cap_loss"], marker_color="#ef4444"))
    fig.update_layout(
        barmode="stack",
        title=dict(text="Points Left Behind: Bench vs Captaincy Decisions", font=dict(size=15, color="#ffffff")),
        paper_bgcolor="#161922",
        plot_bgcolor="#161922",
        font=dict(color="#d1d5db"),
        height=340,
        margin=dict(l=40, r=20, t=50, b=30),
        yaxis=dict(title="Points Lost", gridcolor="#232733"),
    )
    st.plotly_chart(fig, width="stretch")

    st.subheader("Manager Skill Leaderboard")
    disp = summary.rename(
        columns={
            "manager": "Manager",
            "actual_pts": "Actual Pts",
            "optimal_pts": "Hindsight XI Pts",
            "bench_loss": "Lost (Bench)",
            "cap_loss": "Lost (Captain)",
            "total_loss": "Total Lost",
            "efficiency_pct": "Efficiency (%)",
        }
    )
    st.dataframe(
        style_dark_table(
            disp,
            label_col="Manager",
            signed_cols=["Lost (Bench)", "Lost (Captain)", "Total Lost"],
            red_if_neg_cols=["Lost (Bench)", "Lost (Captain)", "Total Lost"],
            float_cols=["Efficiency (%)"],
        ),
        hide_index=True,
        width="stretch",
    )
