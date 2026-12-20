from typing import List

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

SEASON_MONTHS = [
    ("01. August", "Aug"),
    ("02. September", "Sep"),
    ("03. October", "Oct"),
    ("04. November", "Nov"),
    ("05. December", "Dec"),
    ("06. January", "Jan"),
    ("07. February", "Feb"),
    ("08. March", "Mar"),
    ("09. April", "Apr"),
    ("10. May", "May"),
]

# Rank column background colors (1st -> last)
RANK_BG_COLORS = [
    "rgba(34, 197, 94, 0.35)",   # 1st - green
    "rgba(74, 222, 128, 0.22)",  # 2nd - light green
    "rgba(250, 204, 21, 0.22)",  # 3rd - yellow
    "rgba(251, 191, 36, 0.22)",  # 4th - amber
    "rgba(248, 113, 113, 0.25)", # 5th - light red
    "rgba(239, 68, 68, 0.38)",   # 6th - red
]

LINE_COLORS = ["#f97316", "#eab308", "#22c55e", "#38bdf8", "#3b82f6", "#ef4444"]


def _render_monthly_table(
    title: str,
    df_piv: pd.DataFrame,
    managers: List[str],
    month_labels: List[str],
    fmt: str = "int",
) -> str:
    """Render a dark-mode monthly matrix (MoM, Rank, Cumulative, Cumulative Rank)."""
    hdrs = "".join(f'<th class="mom-col">{m}</th>' for m in month_labels)
    header_html = f'<tr><th class="mom-lbl-hdr">{title}</th>{hdrs}</tr>'

    rows_html = []
    for mgr in managers:
        cells = []
        for col in month_labels:
            val = df_piv.at[mgr, col] if (mgr in df_piv.index and col in df_piv.columns) else None
            if pd.isna(val):
                cells.append('<td class="mom-val"></td>')
            elif fmt == "comma":
                cells.append(f'<td class="mom-val">{int(round(val)):,}</td>')
            else:
                cells.append(f'<td class="mom-val">{int(round(val))}</td>')
        rows_html.append(f'<tr><td class="mom-mgr">{mgr}</td>{"".join(cells)}</tr>')

    return (
        f'<div class="mom-wrap">'
        f'<table class="mom-table">'
        f'<thead>{header_html}</thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        f'</table>'
        f'</div>'
    )


def _render_winner_loser_table(
    mom_piv: pd.DataFrame,
    played_labels: List[str],
    month_labels: List[str],
) -> str:
    """Render the 2-row Winner / Loser strip under Monthly Points."""
    win_cells, lose_cells = [], []
    for col in month_labels:
        if col not in played_labels:
            win_cells.append('<td class="mom-val"></td>')
            lose_cells.append('<td class="mom-val"></td>')
            continue
        s = mom_piv[col].dropna()
        max_v, min_v = s.max(), s.min()
        winners = ", ".join(s[s == max_v].index.tolist())
        losers = ", ".join(s[s == min_v].index.tolist())
        win_cells.append(f'<td class="mom-win">{winners}</td>')
        lose_cells.append(f'<td class="mom-lose">{losers}</td>')

    return (
        f'<div class="mom-wrap">'
        f'<table class="mom-table"><tbody>'
        f'<tr><td class="mom-win-lbl">Winner</td>{"".join(win_cells)}</tr>'
        f'<tr><td class="mom-lose-lbl">Loser</td>{"".join(lose_cells)}</tr>'
        f'</tbody></table>'
        f'</div>'
    )


def _render_rank_count_table(
    title: str,
    rank_piv: pd.DataFrame,
    managers: List[str],
    played_labels: List[str],
) -> str:
    """Render the colour-coded Rank Count matrix (Manager x Rank 1..N)."""
    n_mgrs = len(managers)
    ranks = list(range(1, n_mgrs + 1))

    hdr_cells = []
    for idx, r in enumerate(ranks):
        bg = RANK_BG_COLORS[min(idx, len(RANK_BG_COLORS) - 1)]
        hdr_cells.append(f'<th class="mom-rc-hdr" style="background:{bg};">{r}</th>')
    header_html = f'<tr><th class="mom-lbl-hdr">{title}</th>{"".join(hdr_cells)}</tr>'

    rows_html = []
    played_df = rank_piv[played_labels] if played_labels else pd.DataFrame(index=managers)
    for mgr in managers:
        row_vals = played_df.loc[mgr].dropna().astype(int) if mgr in played_df.index else pd.Series(dtype=int)
        cells = []
        for idx, r in enumerate(ranks):
            cnt = int((row_vals == r).sum())
            bg = RANK_BG_COLORS[min(idx, len(RANK_BG_COLORS) - 1)]
            txt_color = "#ffffff" if cnt > 0 else "#9ca3af"
            cells.append(
                f'<td class="mom-rc-val" style="background:{bg}; color:{txt_color};">{cnt}</td>'
            )
        rows_html.append(f'<tr><td class="mom-mgr">{mgr}</td>{"".join(cells)}</tr>')

    return (
        f'<div class="mom-wrap">'
        f'<table class="mom-table">'
        f'<thead>{header_html}</thead>'
        f'<tbody>{"".join(rows_html)}</tbody>'
        f'</table>'
        f'</div>'
    )


def _build_bump_chart(
    rank_piv: pd.DataFrame,
    managers: List[str],
    month_labels: List[str],
    played_labels: List[str],
) -> go.Figure:
    """Build an inverted-Y Plotly bump chart with rank numbers inside circular markers."""
    fig = go.Figure()
    n_mgrs = len(managers)

    for i, mgr in enumerate(managers):
        color = LINE_COLORS[i % len(LINE_COLORS)]
        y_vals = [
            int(rank_piv.at[mgr, m]) if m in played_labels and pd.notna(rank_piv.at[mgr, m]) else None
            for m in month_labels
        ]
        text_vals = [str(v) if v is not None else "" for v in y_vals]

        fig.add_trace(
            go.Scatter(
                x=month_labels,
                y=y_vals,
                mode="lines+markers+text",
                name=mgr,
                text=text_vals,
                textposition="middle center",
                textfont=dict(color="#ffffff", size=11, family="sans-serif"),
                line=dict(color=color, width=2.5),
                marker=dict(
                    size=24,
                    color="#26002b",
                    line=dict(color=color, width=2.5),
                ),
                connectgaps=False,
                hovertemplate=f"<b>{mgr}</b><br>%{{x}}: Rank %{{y}}<extra></extra>",
            )
        )

    fig.update_layout(
        paper_bgcolor="#26002b",
        plot_bgcolor="#26002b",
        font=dict(color="#d1d5db"),
        height=380,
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
            categoryarray=month_labels,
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


def render_mom_tab(df_main: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .mom-wrap {
            background: #26002b;
            border: 1px solid #4a1550;
            border-radius: 8px;
            overflow-x: auto;
            margin-bottom: 12px;
        }

        .mom-table {
            width: 100%;
            border-collapse: collapse;
            table-layout: fixed;
            font-size: 12px;
        }
        .mom-table th, .mom-table td {
            padding: 4px 6px;
            border-bottom: 1px solid #232733;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            text-align: center;
        }
        .mom-table th:first-child,
        .mom-table td:first-child {
            width: 110px;
            text-align: left !important;
        }

        .mom-lbl-hdr {
            background: #37003c;
            color: #ffffff;
            font-weight: 700;
            text-align: left !important;
            width: 110px;
        }
        .mom-col {
            background: #37003c;
            color: #60a5fa;
            font-weight: 700;
            min-width: 56px;
        }
        .mom-mgr {
            color: #60a5fa;
            font-weight: 600;
            text-align: left !important;
        }
        .mom-val { color: #e5e7eb; }
        .mom-win-lbl {
            color: #4ade80;
            font-weight: 700;
            text-align: left !important;
            width: 110px;
        }
        .mom-lose-lbl {
            color: #f87171;
            font-weight: 700;
            text-align: left !important;
            width: 110px;
        }
        .mom-win { color: #4ade80; font-weight: 600; }
        .mom-lose { color: #f87171; font-weight: 600; }
        .mom-rc-hdr {
            color: #ffffff;
            font-weight: 700;
            min-width: 34px;
        }
        .mom-rc-val { font-weight: 600; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.caption("Monthly Points, Rankings & Cumulative Progression")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    # Order managers by overall total points descending
    managers = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    month_keys = [k for k, _ in SEASON_MONTHS]
    month_labels = [lbl for _, lbl in SEASON_MONTHS]
    key_to_label = dict(SEASON_MONTHS)

    # 1. Monthly Points pivot
    raw_mom = (
        df_main.groupby(["manager", "month_"])["total_points_net_transfer"]
        .sum()
        .unstack()
    )
    played_keys = [k for k in month_keys if k in raw_mom.columns and raw_mom[k].notna().any()]
    played_labels = [key_to_label[k] for k in played_keys]

    mom_piv = raw_mom.reindex(index=managers, columns=month_keys).rename(columns=key_to_label)

    # 2. Monthly Rank (1 = highest points in that month)
    rank_piv = mom_piv[played_labels].rank(axis=0, ascending=False, method="min")
    rank_piv = rank_piv.reindex(index=managers, columns=month_labels)

    # 3. Cumulative Points & Cumulative Rank
    cum_piv = mom_piv[played_labels].cumsum(axis=1)
    cum_rank_piv = cum_piv.rank(axis=0, ascending=False, method="min")
    cum_piv = cum_piv.reindex(index=managers, columns=month_labels)
    cum_rank_piv = cum_rank_piv.reindex(index=managers, columns=month_labels)

    # --- Top Layout: Left (Monthly Tables) + Right (Rank Count Matrices) ---
    left_col, right_col = st.columns([2.6, 1.1], gap="medium")

    with left_col:
        st.markdown(
            _render_monthly_table("MoM", mom_piv, managers, month_labels, fmt="comma"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_winner_loser_table(mom_piv, played_labels, month_labels),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_monthly_table("Rank", rank_piv, managers, month_labels, fmt="int"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_monthly_table("Cumulative", cum_piv, managers, month_labels, fmt="comma"),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_monthly_table("Cum. Rank", cum_rank_piv, managers, month_labels, fmt="int"),
            unsafe_allow_html=True,
        )

    with right_col:
        st.markdown("<div class='desktop-spacer' style='height: 120px;'></div>", unsafe_allow_html=True)
        st.markdown(
            _render_rank_count_table("Rank Count", rank_piv, managers, played_labels),
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height: 135px;'></div>", unsafe_allow_html=True)
        st.markdown(
            _render_rank_count_table("Cum. Rank Count", cum_rank_piv, managers, played_labels),
            unsafe_allow_html=True,
        )

    # --- Bottom: Interactive Bump Chart ---
    chart_mode = st.radio(
        "Bump Chart Metric",
        options=["Monthly Rank", "Cumulative Rank"],
        horizontal=True,
        key="mom_bump_mode",
    )
    chart_df = rank_piv if chart_mode == "Monthly Rank" else cum_rank_piv
    fig = _build_bump_chart(chart_df, managers, month_labels, played_labels)
    st.plotly_chart(fig, width="stretch")