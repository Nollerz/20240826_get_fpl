from typing import Dict, List

import pandas as pd
import streamlit as st

DAYS_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]
HOURS_ORDER = list(range(4, 24)) + list(range(0, 4))  # 04:00 -> 03:00
HOURS_BEFORE_ORDER = ["24+"] + [str(h) for h in range(23, -1, -1)]


def _tv_bg_color(val: float, min_tv: float, max_tv: float) -> str:
    """Interpolate team value banner color from red (lowest) to green (highest)."""
    if max_tv <= min_tv:
        return "rgba(74, 222, 128, 0.45)"
    ratio = (val - min_tv) / (max_tv - min_tv)
    r = int(239 + (74 - 239) * ratio)
    g = int(68 + (222 - 68) * ratio)
    b = int(68 + (128 - 68) * ratio)
    return f"rgba({r}, {g}, {b}, 0.55)"


def _build_pct_pivot(
    df: pd.DataFrame,
    row_col: str,
    row_order: List,
    managers: List[str],
) -> pd.DataFrame:
    """Return % of each manager's transfers falling into each row bucket."""
    counts = df.groupby([row_col, "manager"]).size().unstack(fill_value=0)
    counts = counts.reindex(index=row_order, columns=managers, fill_value=0)
    totals = counts.sum(axis=0).replace(0, 1)
    return (counts / totals) * 100.0


def _render_heatmap_html(
    title: str,
    row_header: str,
    pct_df: pd.DataFrame,
    managers: List[str],
    team_values: Dict[str, float],
    show_tv_banner: bool = False,
) -> str:
    """Render a compact dark-mode green heatmap with optional Team Value banner."""
    tv_row_html = ""
    if show_tv_banner:
        vals = [team_values.get(m, 100.0) for m in managers]
        min_tv, max_tv = (min(vals), max(vals)) if vals else (100.0, 100.0)
        tv_cells = []
        for m in managers:
            tv = team_values.get(m)
            if tv is not None:
                bg = _tv_bg_color(tv, min_tv, max_tv)
                tv_cells.append(
                    f'<th class="tt-tv" style="background:{bg};">£{tv:.1f}</th>'
                )
            else:
                tv_cells.append('<th class="tt-tv">-</th>')
        tv_row_html = (
            f'<tr><th class="tt-tv-lbl">Team Value</th>{"".join(tv_cells)}</tr>'
        )

    mgr_headers = "".join(f'<th class="tt-mgr">{m}</th>' for m in managers)
    col_header_html = (
        f'<tr><th class="tt-row-hdr">{row_header}</th>{mgr_headers}</tr>'
    )

    max_pct = float(pct_df.values.max()) if not pct_df.empty else 1.0
    max_pct = max(max_pct, 1.0)

    body_rows = []
    for idx, row in pct_df.iterrows():
        cells = []
        for m in managers:
            pct = float(row[m])
            if pct <= 0:
                cells.append('<td class="tt-cell"></td>')
            else:
                alpha = round(0.15 + 0.60 * (pct / max_pct), 2)
                cells.append(
                    f'<td class="tt-cell" style="background:rgba(74, 222, 128, {alpha});">'
                    f'{pct:.0f}%</td>'
                )
        body_rows.append(
            f'<tr><td class="tt-idx">{idx}</td>{"".join(cells)}</tr>'
        )

    return (
        f'<div class="tt-wrap">'
        f'<div class="tt-title">{title}</div>'
        f'<table class="tt-table">'
        f'<thead>{tv_row_html}{col_header_html}</thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        f'</table>'
        f'</div>'
    )


def render_transfer_timing_tab(
    df_transfers: pd.DataFrame,
    df_gw: pd.DataFrame,
    team_values: Dict[str, float],
) -> None:
    st.markdown(
        """
        <style>
        .tt-wrap {
            background: #161922;
            border: 1px solid #2d3240;
            border-radius: 8px;
            overflow-x: auto;
            margin-bottom: 16px;
        }
        .tt-title {
            padding: 8px 12px 4px 12px;
            color: #9ca3af;
            font-size: 13px;
            font-style: italic;
        }
        .tt-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 12px;
        }
        .tt-table th, .tt-table td {
            padding: 4px 6px;
            border-bottom: 1px solid #232733;
            white-space: nowrap;
            text-align: center;
        }
        .tt-table tr:last-child td { border-bottom: none; }
        .tt-tv-lbl {
            color: #9ca3af;
            font-weight: 600;
            text-align: left !important;
            padding-left: 10px !important;
        }
        .tt-tv {
            color: #ffffff;
            font-weight: 700;
            border-left: 1px solid #161922;
        }
        .tt-row-hdr {
            background: #1f2430;
            color: #ffffff;
            font-weight: 700;
            text-align: left !important;
            padding-left: 10px !important;
            width: 115px;
        }
        .tt-mgr {
            background: #1f2430;
            color: #60a5fa;
            font-weight: 700;
            width: 68px;
        }
        .tt-idx {
            color: #d1d5db;
            text-align: left !important;
            padding-left: 10px !important;
        }
        .tt-cell {
            color: #ffffff;
            font-weight: 600;
            border-left: 1px solid #1e222d;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if df_transfers.empty or df_gw.empty:
        st.info("No transfer or gameweek deadline data available.")
        return

    # Join transfer timestamps with GW deadlines
    tr = df_transfers.copy()
    gw = df_gw[["id", "deadline_time"]].copy()
    gw["id"] = gw["id"].astype(int)
    tr["event"] = tr["event"].astype(int)

    merged = tr.merge(gw, left_on="event", right_on="id", how="left")
    merged["ts_utc"] = pd.to_datetime(merged["time"], utc=True, errors="coerce")
    merged["dl_utc"] = pd.to_datetime(merged["deadline_time"], utc=True, errors="coerce")
    merged = merged.dropna(subset=["ts_utc", "dl_utc"])

    # Convert transfer time to UK/Ireland local time for Day & Hour heatmaps
    local_ts = merged["ts_utc"].dt.tz_convert("Europe/London")
    merged["day_name"] = local_ts.dt.day_name()
    merged["hour_label"] = local_ts.dt.hour.map(lambda h: f"{h:02d}:00")

    # Time before deadline
    delta_secs = (merged["dl_utc"] - merged["ts_utc"]).dt.total_seconds().clip(lower=0)
    merged["days_before"] = (delta_secs // 86400).astype(int)
    hours_before_int = (delta_secs // 3600).astype(int)
    merged["hours_before"] = hours_before_int.map(
        lambda h: "24+" if h >= 24 else str(h)
    )

    # Order managers by Team Value descending
    all_mgrs = sorted(merged["manager"].dropna().unique().tolist())
    managers = sorted(
        all_mgrs,
        key=lambda m: team_values.get(m, 0.0),
        reverse=True,
    )

    # Build the 4 percentage pivots
    day_pct = _build_pct_pivot(merged, "day_name", DAYS_ORDER, managers)

    hour_labels = [f"{h:02d}:00" for h in HOURS_ORDER]
    hour_pct = _build_pct_pivot(merged, "hour_label", hour_labels, managers)

    max_days = int(merged["days_before"].max()) if not merged.empty else 7
    days_order = sorted(
        set(range(0, min(max_days, 7) + 1)) | set(merged["days_before"].unique()),
        reverse=True,
    )
    days_before_pct = _build_pct_pivot(merged, "days_before", days_order, managers)

    hours_before_pct = _build_pct_pivot(
        merged, "hours_before", HOURS_BEFORE_ORDER, managers
    )

    col_left, col_right = st.columns(2, gap="medium")

    with col_left:
        st.markdown(
            _render_heatmap_html(
                "% of transfers occurring on each day of week",
                "Day",
                day_pct,
                managers,
                team_values,
                show_tv_banner=True,
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_heatmap_html(
                "% of transfers occurring on each hour of the day",
                "Hour",
                hour_pct,
                managers,
                team_values,
                show_tv_banner=False,
            ),
            unsafe_allow_html=True,
        )

    with col_right:
        st.markdown(
            _render_heatmap_html(
                "% of transfers by days before deadline",
                "Days Before Deadline",
                days_before_pct,
                managers,
                team_values,
                show_tv_banner=True,
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            _render_heatmap_html(
                "% of transfers by hours before deadline",
                "Hours Before Deadline",
                hours_before_pct,
                managers,
                team_values,
                show_tv_banner=False,
            ),
            unsafe_allow_html=True,
        )