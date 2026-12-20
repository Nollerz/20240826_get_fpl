import pandas as pd
import streamlit as st

BADGE_URL = "https://resources.premierleague.com/premierleague/badges/70/t{code}.png"


def _build_player_vs_avg(df_main: pd.DataFrame) -> pd.DataFrame:
    """Compute active points per manager x player and diff vs mini-league average."""
    managers = sorted(df_main["manager"].dropna().unique().tolist())

    players = (
        df_main[["pl_player_id", "web_name", "team_code"]]
        .dropna(subset=["pl_player_id"])
        .drop_duplicates(subset=["pl_player_id"])
        .copy()
    )
    players["pl_player_id"] = players["pl_player_id"].astype(int)
    players["team_code"] = players["team_code"].fillna(0).astype(int)

    # Full cartesian grid so 0-point (unowned) players still count toward league average
    grid = pd.DataFrame({"manager": managers}).merge(players, how="cross")

    pts = (
        df_main.groupby(["manager", "pl_player_id"], as_index=False)[
            "total_points_active"
        ]
        .sum()
        .rename(columns={"total_points_active": "points"})
    )
    pts["pl_player_id"] = pts["pl_player_id"].astype(int)

    merged = grid.merge(pts, on=["manager", "pl_player_id"], how="left")
    merged["points"] = merged["points"].fillna(0).astype(int)

    # Mini-league average per player across all managers
    player_avg = (
        merged.groupby("pl_player_id", as_index=False)["points"]
        .mean()
        .rename(columns={"points": "league_avg"})
    )
    merged = merged.merge(player_avg, on="pl_player_id", how="left")
    merged["pts_diff"] = (merged["points"] - merged["league_avg"]).round(0).astype(int)

    return merged


def _render_player_card(
    manager: str,
    df_mgr: pd.DataFrame,
    max_abs_diff: int,
) -> str:
    """Build a compact dark-mode HTML table with club badges and green/red data bars."""
    rows_html = []
    for _, row in df_mgr.iterrows():
        diff = int(row["pts_diff"])
        pts = int(row["points"])
        code = int(row["team_code"])
        player_name = row["web_name"]
        badge = BADGE_URL.format(code=code)

        pct = (
            min(100, int((abs(diff) / max_abs_diff) * 100)) if max_abs_diff > 0 else 0
        )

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
            f'<td class="pp-player" title="{player_name}">{player_name}</td>'
            f'<td class="pp-badge"><img src="{badge}" alt="" /></td>'
            f'<td class="pp-diff" style="color:{diff_color}; background:{bar_bg};">{diff_str}</td>'
            f'<td class="pp-pts" style="color:{pts_color};">{pts}</td>'
            f'</tr>'
        )

    return (
        f'<div class="pp-card">'
        f'<div class="pp-header">{manager}</div>'
        f'<table class="pp-table"><tbody>{"".join(rows_html)}</tbody></table>'
        f'</div>'
    )


def render_player_points_tab(df_main: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .pp-card {
            background: #26002b;
            border: 1px solid #4a1550;
            border-radius: 8px;
            overflow: hidden;
        }
        .pp-header {
            background: #37003c;
            color: #60a5fa;
            font-weight: 700;
            font-size: 15px;
            text-align: center;
            padding: 6px 4px;
            border-bottom: 1px solid #4a1550;
        }
        .pp-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }
        .pp-table tr {
            border-bottom: 1px solid #232733;
        }
        .pp-table tr:last-child {
            border-bottom: none;
        }
        .pp-table td {
            padding: 3px 5px;
            white-space: nowrap;
        }
        .pp-player {
            color: #d1d5db;
            max-width: 92px;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .pp-badge {
            width: 24px;
            text-align: center;
        }
        .pp-badge img {
            height: 18px;
            width: 18px;
            object-fit: contain;
            vertical-align: middle;
        }
        .pp-diff {
            text-align: right;
            font-weight: 600;
            width: 38px;
        }
        .pp-pts {
            text-align: right;
            width: 32px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if df_main.empty:
        st.info("No player points data available.")
        return

    # Top controls
    ctrl1, ctrl2, ctrl3 = st.columns([1.4, 1.0, 3.2])
    with ctrl1:
        sort_by = st.selectbox(
            "Sort by",
            options=["Points Diff (Best)", "Points Diff (Worst)", "Total Points", "Player Name"],
            index=0,
            key="pp_sort_by",
        )
    with ctrl2:
        show_limit = st.selectbox(
            "Show",
            options=["Top 20", "Top 30", "All"],
            index=0,
            key="pp_show_limit",
        )
    with ctrl3:
        st.markdown(
            f"<div style='padding-top:30px; color:#9ca3af; font-size:14px;'>"
            f"<b>Points per Player vs Average in mini league</b> ({sort_by.lower()})"
            f"</div>",
            unsafe_allow_html=True,
        )

    data = _build_player_vs_avg(df_main)

    # Order manager columns by overall total points (highest first)
    manager_order = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    max_abs_diff = int(data["pts_diff"].abs().max()) if not data.empty else 1
    limit_n = 20 if show_limit == "Top 20" else (30 if show_limit == "Top 30" else None)

    cols = st.columns(len(manager_order), gap="small")
    for col, manager in zip(cols, manager_order):
        df_mgr = data[data["manager"] == manager].copy()

        if sort_by == "Points Diff (Best)":
            df_mgr = df_mgr.sort_values(["pts_diff", "points"], ascending=[False, False])
        elif sort_by == "Points Diff (Worst)":
            df_mgr = df_mgr.sort_values(["pts_diff", "points"], ascending=[True, True])
        elif sort_by == "Total Points":
            df_mgr = df_mgr.sort_values(["points", "pts_diff"], ascending=[False, False])
        else:
            df_mgr = df_mgr.sort_values("web_name", ascending=True)

        if limit_n is not None:
            df_mgr = df_mgr.head(limit_n)

        with col:
            st.markdown(
                _render_player_card(manager, df_mgr, max_abs_diff),
                unsafe_allow_html=True,
            )