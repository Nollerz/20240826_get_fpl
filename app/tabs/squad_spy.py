import pandas as pd
import streamlit as st

from app.common import BADGE_URL


def _render_squad_card(
    manager: str,
    df_squad: pd.DataFrame,
    league_counts: dict,
    n_managers: int,
) -> str:
    """Render one manager's 15-man squad card with badges, (C)/(V), bench divider, and diff tags."""
    gw_pts = int(df_squad["total_points_net_transfer"].sum())
    chip_tags = []
    if int(df_squad["is_chip_wildcard"].max()) == 1:
        chip_tags.append("WC")
    if int(df_squad["is_chip_benchboost"].max()) == 1:
        chip_tags.append("BB")
    if int(df_squad["is_chip_triple_captain"].max()) == 1:
        chip_tags.append("TC")
    if int(df_squad["is_chip_freehit"].max()) == 1:
        chip_tags.append("FH")
    chip_html = (
        f' <span class="sq-chip">{" ".join(chip_tags)}</span>' if chip_tags else ""
    )

    rows_html = []
    bench_started = False

    for _, row in df_squad.sort_values("position").iterrows():
        is_bench = int(row["is_bench"]) == 1
        if is_bench and not bench_started:
            bench_started = True
            rows_html.append('<tr><td colspan="4" class="sq-bench-div">BENCH</td></tr>')

        pid = int(row["pl_player_id"]) if pd.notna(row["pl_player_id"]) else 0
        code = int(row["team_code"]) if pd.notna(row["team_code"]) else 0
        badge = BADGE_URL.format(code=code)
        name = row["web_name"]
        pts = int(row["total_points_active"]) if not is_bench or int(row["is_chip_benchboost"]) == 1 else int(row["sum_total_points"])
        finished = int(row["finished_"]) == 1

        # Badges for Captain / Vice / Auto-Sub
        tags = ""
        if int(row.get("is_captain", 0)) == 1:
            tags += ' <span class="sq-cap">C</span>'
        elif int(row.get("is_vice_captain", 0)) == 1:
            tags += ' <span class="sq-vc">V</span>'
        if int(row.get("is_auto_sub_in", 0)) == 1:
            tags += ' <span class="sq-sub">SUB</span>'

        # Highlight unique differentials (owned by only 1 manager in mini-league) vs template
        cnt = league_counts.get(pid, 1)
        if cnt == 1:
            row_bg = "background: rgba(56, 189, 248, 0.14);"  # Differential highlight (sky blue)
            own_dot = '<span class="sq-diff-tag" title="Unique Differential">1</span>'
        elif cnt >= n_managers:
            row_bg = "background: rgba(107, 114, 128, 0.12);"  # Owned by everyone
            own_dot = f'<span class="sq-tmpl-tag" title="Owned by all {cnt}">{cnt}</span>'
        else:
            row_bg = ""
            own_dot = f'<span class="sq-mid-tag" title="Owned by {cnt} managers">{cnt}</span>'

        pts_str = f"{pts}" if finished else f"{pts}*"
        pts_color = "#9ca3af" if is_bench and int(row["is_chip_benchboost"]) == 0 else ("#4ade80" if pts >= 8 else "#ffffff")

        rows_html.append(
            f'<tr style="{row_bg}">'
            f'<td class="sq-badge"><img src="{badge}" alt="" /></td>'
            f'<td class="sq-name" title="{name}">{name}{tags}</td>'
            f'<td class="sq-own">{own_dot}</td>'
            f'<td class="sq-pts" style="color:{pts_color};">{pts_str}</td>'
            f'</tr>'
        )

    return (
        f'<div class="sq-card">'
        f'<div class="sq-header">{manager} <span class="sq-total">({gw_pts})</span>{chip_html}</div>'
        f'<table class="sq-table"><tbody>{"".join(rows_html)}</tbody></table>'
        f'</div>'
    )


def render_squad_spy_tab(df_main: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .sq-card { background: #26002b; border: 1px solid #4a1550; border-radius: 8px; overflow: hidden; }
        .sq-header { background: #37003c; color: #60a5fa; font-weight: 700; font-size: 14px; text-align: center; padding: 6px 4px; border-bottom: 1px solid #4a1550; }
        .sq-total { color: #ffffff; font-weight: 700; }
        .sq-chip { background: #7c3aed; color: #ffffff; font-size: 10px; padding: 1px 5px; border-radius: 4px; margin-left: 4px; vertical-align: middle; }
        .sq-table { width: 100%; border-collapse: collapse; font-size: 12px; }
        .sq-table tr { border-bottom: 1px solid #232733; }
        .sq-table tr:last-child { border-bottom: none; }
        .sq-table td { padding: 3px 4px; white-space: nowrap; }
        .sq-badge { width: 22px; text-align: center; }
        .sq-badge img { height: 17px; width: 17px; object-fit: contain; vertical-align: middle; }
        .sq-name { color: #e5e7eb; max-width: 98px; overflow: hidden; text-overflow: ellipsis; }
        .sq-own { width: 20px; text-align: center; }
        .sq-pts { width: 28px; text-align: right; font-weight: 600; }
        .sq-bench-div { background: #37003c; color: #9ca3af; font-size: 10px; font-weight: 700; text-align: center; letter-spacing: 1px; padding: 2px 0 !important; }
        .sq-cap { background: #eab308; color: #111827; font-size: 10px; font-weight: 800; padding: 0 4px; border-radius: 3px; margin-left: 3px; }
        .sq-vc { background: #4b5563; color: #ffffff; font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 3px; margin-left: 3px; }
        .sq-sub { background: #22c55e; color: #111827; font-size: 9px; font-weight: 800; padding: 0 3px; border-radius: 3px; margin-left: 3px; }
        .sq-diff-tag { background: #0284c7; color: #ffffff; font-size: 10px; font-weight: 700; padding: 0 4px; border-radius: 8px; }
        .sq-mid-tag { color: #9ca3af; font-size: 10px; }
        .sq-tmpl-tag { color: #6b7280; font-size: 10px; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    all_gws = sorted(df_main["event"].dropna().astype(int).unique().tolist(), reverse=True)
    c1, c2 = st.columns([1.2, 4.0])
    with c1:
        selected_gw = st.selectbox("Select Gameweek", options=all_gws, index=0, key="spy_gw_select")
    with c2:
        st.markdown(
            "<div style='padding-top:32px; color:#9ca3af; font-size:13px;'>"
            "Blue highlight = <b>Unique Differential (1)</b> • Badge number = mini-league ownership • <b>*</b> = fixture still to finish"
            "</div>",
            unsafe_allow_html=True,
        )

    gw_df = df_main[df_main["event"].astype(int) == int(selected_gw)].copy()
    managers = (
        gw_df.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    n_mgrs = len(managers)

    # Mini-league ownership count per player for this GW
    league_counts = (
        gw_df.groupby("pl_player_id")["manager"]
        .nunique()
        .to_dict()
    )

    cols = st.columns(n_mgrs, gap="small")
    for col, mgr in zip(cols, managers):
        mgr_squad = gw_df[gw_df["manager"] == mgr]
        with col:
            st.markdown(
                _render_squad_card(mgr, mgr_squad, league_counts, n_mgrs),
                unsafe_allow_html=True,
            )
