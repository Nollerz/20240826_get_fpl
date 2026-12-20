from typing import List

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

RANK_BG_COLORS = [
    "rgba(34, 197, 94, 0.35)",   # 1st - green
    "rgba(74, 222, 128, 0.22)",  # 2nd - light green
    "rgba(250, 204, 21, 0.22)",  # 3rd - yellow
    "rgba(251, 191, 36, 0.22)",  # 4th - amber
    "rgba(248, 113, 113, 0.25)", # 5th - light red
    "rgba(239, 68, 68, 0.38)",   # 6th - red
]

LINE_COLORS = ["#f97316", "#eab308", "#22c55e", "#38bdf8", "#3b82f6", "#ef4444"]

LABEL_COL_PX = 108
GW_COL_PX = 56


def _colgroup_html(n_cols: int) -> str:
    cols = f'<col style="width:{LABEL_COL_PX}px;">' + (
        f'<col style="width:{GW_COL_PX}px;">' * n_cols
    )
    return f"<colgroup>{cols}</colgroup>"


def _render_gw_table(
    title: str,
    df_piv: pd.DataFrame,
    managers: List[str],
    gw_labels: List[str],
    fmt: str = "int",
) -> str:
    """Render a dark-mode GW matrix with sticky first column and fixed widths."""
    table_w = LABEL_COL_PX + (GW_COL_PX * len(gw_labels))
    colgroup = _colgroup_html(len(gw_labels))
    hdrs = "".join(f'<th class="wow-col">{g}</th>' for g in gw_labels)
    header_html = f'<tr><th class="wow-lbl-hdr">{title}</th>{hdrs}</tr>'

    rows_html = []
    for mgr in managers:
        cells = []
        for col in gw_labels:
            val = (
                df_piv.at[mgr, col]
                if (mgr in df_piv.index and col in df_piv.columns)
                else None
            )
            if pd.isna(val):
                cells.append('<td class="wow-val"></td>')
            elif fmt == "comma":
                cells.append(f'<td class="wow-val">{int(round(val)):,}</td>')
            else:
                cells.append(f'<td class="wow-val">{int(round(val))}</td>')
        rows_html.append(f'<tr><td class="wow-mgr">{mgr}</td>{"".join(cells)}</tr>')

    return (
        f'<div class="wow-wrap">'
        f'<table class="wow-table" style="width:{table_w}px; min-width:100%;">'
        f"{colgroup}"
        f"<thead>{header_html}</thead>"
        f'<tbody>{"".join(rows_html)}</tbody>'
        f"</table>"
        f"</div>"
    )


def _render_winner_loser_table(
    wow_piv: pd.DataFrame,
    gw_labels: List[str],
) -> str:
    """Render the 2-row Winner / Loser strip pixel-aligned to GW columns."""
    table_w = LABEL_COL_PX + (GW_COL_PX * len(gw_labels))
    colgroup = _colgroup_html(len(gw_labels))
    win_cells, lose_cells = [], []

    for col in gw_labels:
        s = wow_piv[col].dropna()
        if s.empty:
            win_cells.append('<td class="wow-val"></td>')
            lose_cells.append('<td class="wow-val"></td>')
            continue
        max_v, min_v = s.max(), s.min()
        winners = ", ".join(s[s == max_v].index.tolist())
        losers = ", ".join(s[s == min_v].index.tolist())
        win_cells.append(f'<td class="wow-win" title="{winners}">{winners}</td>')
        lose_cells.append(f'<td class="wow-lose" title="{losers}">{losers}</td>')

    return (
        f'<div class="wow-wrap">'
        f'<table class="wow-table" style="width:{table_w}px; min-width:100%;">'
        f"{colgroup}"
        f"<tbody>"
        f'<tr><td class="wow-win-lbl">Winner</td>{"".join(win_cells)}</tr>'
        f'<tr><td class="wow-lose-lbl">Loser</td>{"".join(lose_cells)}</tr>'
        f"</tbody>"
        f"</table>"
        f"</div>"
    )


def _render_rank_count_table(
    title: str,
    rank_piv: pd.DataFrame,
    managers: List[str],
    gw_labels: List[str],
) -> str:
    """Render the colour-coded Rank Count matrix (Manager x Rank 1..N)."""
    n_mgrs = len(managers)
    ranks = list(range(1, n_mgrs + 1))

    hdr_cells = []
    for idx, r in enumerate(ranks):
        bg = RANK_BG_COLORS[min(idx, len(RANK_BG_COLORS) - 1)]
        hdr_cells.append(f'<th class="wow-rc-hdr" style="background:{bg};">{r}</th>')
    header_html = f'<tr><th class="wow-rc-lbl-hdr">{title}</th>{"".join(hdr_cells)}</tr>'

    rows_html = []
    sliced = rank_piv[gw_labels] if gw_labels else pd.DataFrame(index=managers)
    for mgr in managers:
        row_vals = (
            sliced.loc[mgr].dropna().astype(int)
            if mgr in sliced.index
            else pd.Series(dtype=int)
        )
        cells = []
        for idx, r in enumerate(ranks):
            cnt = int((row_vals == r).sum())
            bg = RANK_BG_COLORS[min(idx, len(RANK_BG_COLORS) - 1)]
            txt_color = "#ffffff" if cnt > 0 else "#9ca3af"
            cells.append(
                f'<td class="wow-rc-val" style="background:{bg}; color:{txt_color};">{cnt}</td>'
            )
        rows_html.append(f'<tr><td class="wow-rc-mgr">{mgr}</td>{"".join(cells)}</tr>')

    return (
        f'<div class="wow-wrap">'
        f'<table class="wow-rc-table">'
        f"<thead>{header_html}</thead>"
        f'<tbody>{"".join(rows_html)}</tbody>'
        f"</table>"
        f"</div>"
    )


def _build_rank_bump_chart(
    rank_piv: pd.DataFrame,
    managers: List[str],
    gw_labels: List[str],
) -> go.Figure:
    """Build an inverted-Y Plotly bump chart across gameweeks."""
    fig = go.Figure()
    n_mgrs = len(managers)
    compact = len(gw_labels) > 20
    marker_size = 16 if compact else 22
    font_size = 9 if compact else 11

    for i, mgr in enumerate(managers):
        color = LINE_COLORS[i % len(LINE_COLORS)]
        y_vals = [
            int(rank_piv.at[mgr, g]) if pd.notna(rank_piv.at[mgr, g]) else None
            for g in gw_labels
        ]
        text_vals = [str(v) if v is not None else "" for v in y_vals]

        fig.add_trace(
            go.Scatter(
                x=gw_labels,
                y=y_vals,
                mode="lines+markers+text",
                name=mgr,
                text=text_vals,
                textposition="middle center",
                textfont=dict(color="#ffffff", size=font_size, family="sans-serif"),
                line=dict(color=color, width=2.2),
                marker=dict(
                    size=marker_size,
                    color="#161922",
                    line=dict(color=color, width=2.2),
                ),
                connectgaps=False,
                hovertemplate=f"<b>{mgr}</b><br>%{{x}}: Rank %{{y}}<extra></extra>",
            )
        )

    fig.update_layout(
        paper_bgcolor="#161922",
        plot_bgcolor="#161922",
        font=dict(color="#d1d5db"),
        height=390,
        margin=dict(l=30, r=20, t=40, b=30),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
        ),
        xaxis=dict(
            showgrid=False,
            categoryorder="array",
            categoryarray=gw_labels,
        ),
        yaxis=dict(
            autorange="reversed",
            tickmode="linear",
            tick0=1,
            dtick=1,
            range=[n_mgrs + 0.5, 0.5],
            gridcolor="#232733",
            zeroline=False,
        ),
    )
    return fig


def _build_gap_to_first_chart(
    cum_piv: pd.DataFrame,
    managers: List[str],
    gw_labels: List[str],
) -> go.Figure:
    """Build a Plotly line chart showing each manager's points behind 1st place each GW."""
    fig = go.Figure()
    leader_by_gw = cum_piv[gw_labels].max(axis=0)

    for i, mgr in enumerate(managers):
        color = LINE_COLORS[i % len(LINE_COLORS)]
        y_vals = [
            int(round(cum_piv.at[mgr, g] - leader_by_gw[g]))
            if pd.notna(cum_piv.at[mgr, g])
            else None
            for g in gw_labels
        ]

        fig.add_trace(
            go.Scatter(
                x=gw_labels,
                y=y_vals,
                mode="lines+markers",
                name=mgr,
                line=dict(color=color, width=2.5),
                marker=dict(size=7, color=color),
                connectgaps=False,
                hovertemplate=f"<b>{mgr}</b><br>%{{x}}: %{{y:+d}} pts vs 1st<extra></extra>",
            )
        )

    fig.update_layout(
        paper_bgcolor="#161922",
        plot_bgcolor="#161922",
        font=dict(color="#d1d5db"),
        height=390,
        margin=dict(l=40, r=20, t=40, b=30),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5,
        ),
        xaxis=dict(
            showgrid=False,
            categoryorder="array",
            categoryarray=gw_labels,
        ),
        yaxis=dict(
            title="Points vs 1st",
            gridcolor="#232733",
            zeroline=True,
            zerolinecolor="#4ade80",
            zerolinewidth=1.5,
        ),
    )
    return fig


def render_wow_tab(df_main: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .wow-wrap {
            background: #161922;
            border: 1px solid #2d3240;
            border-radius: 8px;
            overflow-x: auto;
            margin-bottom: 12px;
        }
        .wow-table {
            border-collapse: collapse;
            table-layout: fixed;
            font-size: 12px;
        }
        .wow-table th, .wow-table td {
            padding: 4px 5px;
            border-bottom: 1px solid #232733;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            text-align: center;
        }
        .wow-table tr:last-child td { border-bottom: none; }
        .wow-table th:first-child,
        .wow-table td:first-child {
            position: sticky;
            left: 0;
            z-index: 2;
            text-align: left !important;
            padding-left: 8px;
            border-right: 1px solid #2d3240;
        }
        .wow-lbl-hdr {
            background: #1f2430;
            color: #ffffff;
            font-weight: 700;
        }
        .wow-col {
            background: #1f2430;
            color: #60a5fa;
            font-weight: 700;
        }
        .wow-mgr {
            background: #161922;
            color: #60a5fa;
            font-weight: 600;
        }
        .wow-val { color: #e5e7eb; }
        .wow-win-lbl {
            background: #161922;
            color: #4ade80;
            font-weight: 700;
        }
        .wow-lose-lbl {
            background: #161922;
            color: #f87171;
            font-weight: 700;
        }
        .wow-win { color: #4ade80; font-weight: 600; }
        .wow-lose { color: #f87171; font-weight: 600; }
        .wow-rc-table {
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            font-size: 12px;
        }
        .wow-rc-table th, .wow-rc-table td {
            padding: 4px 6px;
            border-bottom: 1px solid #232733;
            white-space: nowrap;
            text-align: center;
        }
        .wow-rc-table tr:last-child td { border-bottom: none; }
        .wow-rc-lbl-hdr {
            background: #1f2430;
            color: #ffffff;
            font-weight: 700;
            text-align: left !important;
            width: 112px;
        }
        .wow-rc-mgr {
            color: #60a5fa;
            font-weight: 600;
            text-align: left !important;
            width: 112px;
        }
        .wow-rc-hdr { color: #ffffff; font-weight: 700; }
        .wow-rc-val { font-weight: 600; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.caption("Week-on-Week Points, Rankings & Cumulative Progression")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    managers = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    played_gws = sorted(df_main["event"].dropna().astype(int).unique().tolist())
    if not played_gws:
        st.info("No gameweek records found.")
        return

    # Optional GW range slider so long seasons stay easy to inspect or screenshot
    min_gw, max_gw = played_gws[0], played_gws[-1]
    if max_gw > min_gw:
        gw_start, gw_end = st.slider(
            "Gameweek Range",
            min_value=min_gw,
            max_value=max_gw,
            value=(min_gw, max_gw),
            key="wow_gw_range",
        )
    else:
        gw_start, gw_end = min_gw, max_gw

    selected_gws = [g for g in played_gws if gw_start <= g <= gw_end]
    all_labels = [f"GW{g}" for g in played_gws]
    sel_labels = [f"GW{g}" for g in selected_gws]
    gw_to_label = {g: f"GW{g}" for g in played_gws}

    # Build full-season matrices first so cumulative totals/ranks stay accurate when zoomed in
    raw_wow = (
        df_main.groupby(["manager", "event"])["total_points_net_transfer"]
        .sum()
        .unstack()
    )
    raw_wow.columns = [int(c) for c in raw_wow.columns]
    wow_full = raw_wow.reindex(index=managers, columns=played_gws).rename(
        columns=gw_to_label
    )

    rank_full = wow_full.rank(axis=0, ascending=False, method="min")
    cum_full = wow_full.cumsum(axis=1)
    cum_rank_full = cum_full.rank(axis=0, ascending=False, method="min")

    # Slice to selected GW range
    wow_view = wow_full[sel_labels]
    rank_view = rank_full[sel_labels]
    cum_view = cum_full[sel_labels]
    cum_rank_view = cum_rank_full[sel_labels]

    # --- Top Layout: Left (GW Tables) + Right (Rank Count Matrices) ---
    left_col, right_col = st.columns([2.6, 1.1], gap="medium")

    with left_col:
        st.markdown(
            _render_gw_table("WoW", wow_view, managers, sel_labels, fmt="int"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_winner_loser_table(wow_view, sel_labels),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_gw_table("GW Rank", rank_view, managers, sel_labels, fmt="int"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_gw_table("Cumulative", cum_view, managers, sel_labels, fmt="comma"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_gw_table("Cum. Rank", cum_rank_view, managers, sel_labels, fmt="int"),
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown("<div class='desktop-spacer' style='height: 120px;'></div>", unsafe_allow_html=True)
        st.markdown(
            _render_rank_count_table("GW Rank Count", rank_view, managers, sel_labels),
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height: 135px;'></div>", unsafe_allow_html=True)
        st.markdown(
            _render_rank_count_table(
                "Cum. Rank Count", cum_rank_view, managers, sel_labels
            ),
            unsafe_allow_html=True,
        )

    # --- Bottom: Interactive Progression Chart ---
    chart_mode = st.radio(
        "Progression Chart",
        options=["Cumulative Rank", "GW Rank", "Gap to 1st"],
        horizontal=True,
        key="wow_chart_mode",
    )

    if chart_mode == "Gap to 1st":
        fig = _build_gap_to_first_chart(cum_view, managers, sel_labels)
    elif chart_mode == "GW Rank":
        fig = _build_rank_bump_chart(rank_view, managers, sel_labels)
    else:
        fig = _build_rank_bump_chart(cum_rank_view, managers, sel_labels)

    st.plotly_chart(fig, width="stretch")