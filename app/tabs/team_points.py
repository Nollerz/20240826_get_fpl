import pandas as pd
import streamlit as st

BADGE_URL = "https://resources.premierleague.com/premierleague/badges/70/t{code}.png"


def _build_team_vs_avg(df_main: pd.DataFrame, df_teams: pd.DataFrame) -> pd.DataFrame:
    """Compute active points per manager x PL team and diff vs mini-league average."""
    managers = sorted(df_main["manager"].dropna().unique().tolist())
    teams = df_teams[["code", "name", "short_name"]].drop_duplicates().copy()
    teams["code"] = teams["code"].astype(int)

    # Full cartesian grid so 0-point teams still appear for every manager
    grid = (
        pd.DataFrame({"manager": managers})
        .merge(teams, how="cross")
    )

    pts = (
        df_main.groupby(["manager", "team_code"], as_index=False)["total_points_active"]
        .sum()
        .rename(columns={"team_code": "code", "total_points_active": "points"})
    )
    pts["code"] = pts["code"].astype(int)

    merged = grid.merge(pts, on=["manager", "code"], how="left")
    merged["points"] = merged["points"].fillna(0).astype(int)

    # Mini-league average per PL club
    club_avg = (
        merged.groupby("code", as_index=False)["points"]
        .mean()
        .rename(columns={"points": "league_avg"})
    )
    merged = merged.merge(club_avg, on="code", how="left")
    merged["pts_diff"] = (merged["points"] - merged["league_avg"]).round(0).astype(int)

    return merged


def _render_manager_card(
    manager: str,
    df_mgr: pd.DataFrame,
    max_abs_diff: int,
) -> str:
    """Build a compact dark-mode HTML table with badges and green/red data bars."""
    rows_html = []
    for _, row in df_mgr.iterrows():
        diff = int(row["pts_diff"])
        pts = int(row["points"])
        code = int(row["code"])
        team_name = row["name"]
        badge = BADGE_URL.format(code=code)

        # Proportional data-bar width (0% to 100%)
        pct = min(100, int((abs(diff) / max_abs_diff) * 100)) if max_abs_diff > 0 else 0

        if diff > 0:
            diff_str = f"+{diff}"
            diff_color = "#4ade80"
            bar_bg = f"linear-gradient(90deg, rgba(74, 222, 128, 0.28) {pct}%, transparent {pct}%)"
        elif diff < 0:
            diff_str = f"{diff}"
            diff_color = "#f87171"
            bar_bg = f"linear-gradient(90deg, rgba(248, 113, 113, 0.28) {pct}%, transparent {pct}%)"
        else:
            diff_str = "0"
            diff_color = "#9ca3af"
            bar_bg = "transparent"

        pts_color = "#ffffff" if pts > 0 else "#6b7280"

        rows_html.append(
            f'<tr>'
            f'<td class="tp-team">{team_name}</td>'
            f'<td class="tp-badge"><img src="{badge}" alt="{team_name}" /></td>'
            f'<td class="tp-diff" style="color:{diff_color}; background:{bar_bg};">{diff_str}</td>'
            f'<td class="tp-pts" style="color:{pts_color};">{pts}</td>'
            f'</tr>'
        )

    return (
        f'<div class="tp-card">'
        f'<div class="tp-header">{manager}</div>'
        f'<table class="tp-table"><tbody>{"".join(rows_html)}</tbody></table>'
        f'</div>'
    )


def render_team_points_tab(df_main: pd.DataFrame, df_teams: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .tp-card {
            background: #26002b;
            border: 1px solid #4a1550;
            border-radius: 8px;
            overflow: hidden;
        }
        .tp-header {
            background: #37003c;
            color: #60a5fa;
            font-weight: 700;
            font-size: 15px;
            text-align: center;
            padding: 6px 4px;
            border-bottom: 1px solid #4a1550;
        }
        .tp-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }
        .tp-table tr {
            border-bottom: 1px solid #232733;
        }
        .tp-table tr:last-child {
            border-bottom: none;
        }
        .tp-table td {
            padding: 3px 5px;
            white-space: nowrap;
        }
        .tp-team {
            color: #d1d5db;
            max-width: 92px;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .tp-badge {
            width: 24px;
            text-align: center;
        }
        .tp-badge img {
            height: 18px;
            width: 18px;
            object-fit: contain;
            vertical-align: middle;
        }
        .tp-diff {
            text-align: right;
            font-weight: 600;
            width: 38px;
        }
        .tp-pts {
            text-align: right;
            width: 32px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if df_main.empty or df_teams.empty:
        st.info("No team points data available.")
        return

    # Top controls
    ctrl1, ctrl2 = st.columns([1.4, 4])
    with ctrl1:
        sort_by = st.selectbox(
            "Sort by",
            options=["Points Diff", "Total Points", "Team Name"],
            index=0,
            key="tp_sort_by",
        )
    with ctrl2:
        st.markdown(
            f"<div style='padding-top:30px; color:#9ca3af; font-size:14px;'>"
            f"<b>Points for Team vs Average in mini league</b> (sorted by {sort_by.lower()})"
            f"</div>",
            unsafe_allow_html=True,
        )

    data = _build_team_vs_avg(df_main, df_teams)

    # Order manager columns by overall total points (highest first)
    manager_order = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    max_abs_diff = int(data["pts_diff"].abs().max()) if not data.empty else 1

    cols = st.columns(len(manager_order), gap="small")
    for col, manager in zip(cols, manager_order):
        df_mgr = data[data["manager"] == manager].copy()
        if sort_by == "Points Diff":
            df_mgr = df_mgr.sort_values(["pts_diff", "points"], ascending=[False, False])
        elif sort_by == "Total Points":
            df_mgr = df_mgr.sort_values(["points", "pts_diff"], ascending=[False, False])
        else:
            df_mgr = df_mgr.sort_values("name", ascending=True)

        with col:
            st.markdown(
                _render_manager_card(manager, df_mgr, max_abs_diff),
                unsafe_allow_html=True,
            )