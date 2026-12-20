from typing import List, Tuple

import pandas as pd
import streamlit as st


def _format_val(val: float, fmt: str) -> str:
    if pd.isna(val):
        return "-"
    if fmt == "int":
        return f"{int(round(val)):,}"
    if fmt == "signed_int":
        v = int(round(val))
        return f"{v:+,}" if v != 0 else "0"
    if fmt == "float1":
        return f"{val:,.1f}"
    if fmt == "signed_float1":
        return f"{val:+,.1f}" if round(val, 1) != 0 else "0.0"
    return str(val)


def _best_worst_labels(
    values: dict,
    higher_is_better: bool,
    fmt: str,
) -> Tuple[str, str]:
    """Return ('Name - val', 'Name - val') strings for Best and Worst columns."""
    clean = {m: v for m, v in values.items() if pd.notna(v)}
    if not clean:
        return "-", "-"

    best_val = max(clean.values()) if higher_is_better else min(clean.values())
    worst_val = min(clean.values()) if higher_is_better else max(clean.values())

    best_mgrs = [m for m, v in clean.items() if v == best_val]
    worst_mgrs = [m for m, v in clean.items() if v == worst_val]

    n_total = len(clean)
    best_name = "All" if len(best_mgrs) == n_total else (
        "Rest" if len(best_mgrs) >= n_total - 1 else ", ".join(best_mgrs)
    )
    worst_name = "All" if len(worst_mgrs) == n_total else (
        "Rest" if len(worst_mgrs) >= n_total - 1 else ", ".join(worst_mgrs)
    )

    return (
        f"{best_name} - {_format_val(best_val, fmt)}",
        f"{worst_name} - {_format_val(worst_val, fmt)}",
    )


def _render_section_html(
    section_title: str,
    managers: List[str],
    rows: List[Tuple[str, dict, bool, str]],
) -> str:
    """Render a compact dark-mode HTML table for one stat category."""
    mgr_headers = "".join(f'<th class="fs-mgr">{m}</th>' for m in managers)
    header_html = (
        f'<tr>'
        f'<th class="fs-sec">{section_title}</th>'
        f'{mgr_headers}'
        f'<th class="fs-bw-hdr fs-best-hdr">Best</th>'
        f'<th class="fs-bw-hdr fs-worst-hdr">Worst</th>'
        f'</tr>'
    )

    body_rows = []
    for label, values, higher_is_better, fmt in rows:
        best_str, worst_str = _best_worst_labels(values, higher_is_better, fmt)
        cells = []
        for m in managers:
            v = values.get(m, 0)
            txt = _format_val(v, fmt)
            if fmt.startswith("signed"):
                color = "#4ade80" if v > 0 else ("#f87171" if v < 0 else "#ffffff")
            elif label == "Transfer Pts" and v < 0:
                color = "#f87171"
            else:
                color = "#e5e7eb"
            cells.append(f'<td class="fs-val" style="color:{color};">{txt}</td>')

        body_rows.append(
            f'<tr>'
            f'<td class="fs-lbl">{label}</td>'
            f'{"".join(cells)}'
            f'<td class="fs-best">{best_str}</td>'
            f'<td class="fs-worst">{worst_str}</td>'
            f'</tr>'
        )

    return (
        f'<div class="fs-wrap">'
        f'<table class="fs-table">'
        f'<thead>{header_html}</thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        f'</table>'
        f'</div>'
    )


def render_fun_stats_tab(df_main: pd.DataFrame, df_transfers: pd.DataFrame) -> None:
    st.markdown(
        """
        <style>
        .fs-wrap {
            background: #26002b;
            border: 1px solid #4a1550;
            border-radius: 8px;
            overflow-x: auto;
            margin-bottom: 14px;
        }
        .fs-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
        }
        .fs-table th {
            background: #37003c;
            padding: 7px 10px;
            border-bottom: 1px solid #4a1550;
            white-space: nowrap;
        }
        .fs-sec {
            text-align: left;
            color: #ffffff;
            font-weight: 700;
            width: 170px;
        }
        .fs-mgr {
            text-align: center;
            color: #60a5fa;
            font-weight: 700;
            width: 95px;
        }
        .fs-bw-hdr {
            text-align: center;
            font-weight: 700;
            width: 145px;
            border-left: 1px solid #4a1550;
        }
        .fs-best-hdr { color: #4ade80; }
        .fs-worst-hdr { color: #f87171; }
        .fs-table td {
            padding: 5px 10px;
            border-bottom: 1px solid #232733;
            white-space: nowrap;
        }
        .fs-table tr:last-child td { border-bottom: none; }
        .fs-lbl {
            color: #93c5fd;
            font-weight: 600;
            text-align: left;
        }
        .fs-val { text-align: center; }
        .fs-best {
            text-align: center;
            color: #4ade80;
            font-weight: 600;
            border-left: 1px solid #4a1550;
        }
        .fs-worst {
            text-align: center;
            color: #f87171;
            font-weight: 600;
            border-left: 1px solid #4a1550;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.caption("Least Worst to Worst — Season Fun Stats")

    if df_main.empty:
        st.info("No data available in `out_main`.")
        return

    # Order managers by overall league standings (highest total points first)
    managers = (
        df_main.groupby("manager")["total_points_net_transfer"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )

    # Active players only (starters + bench boost) for on-pitch stats
    active = df_main[(df_main["is_bench"] == 0) | (df_main["is_chip_benchboost"] == 1)].copy()
    benched = df_main[(df_main["is_bench"] == 1) & (df_main["is_chip_benchboost"] == 0)].copy()

    def _sum_col(df: pd.DataFrame, col: str) -> dict:
        s = df.groupby("manager")[col].sum()
        return {m: float(s.get(m, 0)) for m in managers}

    # --- 1. Season Stats (GW Wins, Wooden Spoons, High/Low, Consistency) ---
    gw_totals = (
        df_main.groupby(["event", "manager"], as_index=False)["total_points_net_transfer"]
        .sum()
        .rename(columns={"total_points_net_transfer": "gw_pts"})
    )
    gw_max = gw_totals.groupby("event")["gw_pts"].transform("max")
    gw_min = gw_totals.groupby("event")["gw_pts"].transform("min")
    gw_wins = gw_totals[gw_totals["gw_pts"] == gw_max].groupby("manager")["event"].count()
    gw_lasts = gw_totals[gw_totals["gw_pts"] == gw_min].groupby("manager")["event"].count()
    gw_high = gw_totals.groupby("manager")["gw_pts"].max()
    gw_low = gw_totals.groupby("manager")["gw_pts"].min()
    gw_std = gw_totals.groupby("manager")["gw_pts"].std()

    season_rows = [
        ("Best GW (Wins)", {m: int(gw_wins.get(m, 0)) for m in managers}, True, "int"),
        ("Worst GW (Last)", {m: int(gw_lasts.get(m, 0)) for m in managers}, False, "int"),
        ("Highest Single GW", {m: float(gw_high.get(m, 0)) for m in managers}, True, "int"),
        ("Lowest Single GW", {m: float(gw_low.get(m, 0)) for m in managers}, True, "int"),
        ("GW Consistency (Std)", {m: float(gw_std.get(m, 0)) for m in managers}, False, "float1"),
    ]

    # --- 2. Defense ---
    defense_rows = [
        ("Clean Sheets", _sum_col(active, "sum_clean_sheets"), True, "int"),
        ("Goals Conceded", _sum_col(active, "sum_goals_conceded"), False, "int"),
        ("Own Goals", _sum_col(active, "sum_own_goals"), False, "int"),
        ("Saves", _sum_col(active, "sum_saves"), True, "int"),
    ]

    # --- 3. Fouls ---
    fouls_rows = [
        ("Penalties Saved", _sum_col(active, "sum_penalties_saved"), True, "int"),
        ("Penalties Missed", _sum_col(active, "sum_penalties_missed"), False, "int"),
        ("Yellow Cards", _sum_col(active, "sum_yellow_cards"), False, "int"),
        ("Red Cards", _sum_col(active, "sum_red_cards"), False, "int"),
    ]

    # --- 4. Good / Bad Choices ---
    defcon_pts = {m: v * 2 for m, v in _sum_col(active, "sum_defcon_achieved").items()}
    choices_rows = [
        ("Pts Benched", _sum_col(benched, "sum_total_points"), False, "int"),
        ("Transfer Pts", _sum_col(df_main, "event_transfers_cost"), True, "int"),
        ("Bonus", _sum_col(active, "sum_bonus"), True, "int"),
        ("DefCon Pts", defcon_pts, True, "int"),
        ("DefCon Total", _sum_col(active, "sum_defcon_total"), True, "int"),
    ]

    # --- 5. Chaos & Luck (New Fun Stats) ---
    active["cap_extra"] = (active["total_points_active"] - active["sum_total_points"]).clip(lower=0)
    autosubs = active[active["is_auto_sub_in"] == 1]
    autosub_count = autosubs.groupby("manager")["pl_player_id"].count()

    chaos_rows = [
        ("Captaincy Extra Pts", _sum_col(active, "cap_extra"), True, "int"),
        ("Auto-Sub Pts", _sum_col(autosubs, "total_points_active"), True, "int"),
        ("Auto-Subs Used", {m: int(autosub_count.get(m, 0)) for m in managers}, True, "int"),
    ]

    # --- 6. FPL Points by Position ---
    gk_pts = _sum_col(active[active["element_type"] == 1], "total_points_active")
    def_pts = _sum_col(active[active["element_type"] == 2], "total_points_active")
    def_gk_pts = {m: gk_pts[m] + def_pts[m] for m in managers}
    mid_pts = _sum_col(active[active["element_type"] == 3], "total_points_active")
    fwd_pts = _sum_col(active[active["element_type"] == 4], "total_points_active")

    pos_pts_rows = [
        ("Goalie", gk_pts, True, "int"),
        ("Defender", def_pts, True, "int"),
        ("Def & Goalie", def_gk_pts, True, "int"),
        ("Midfield", mid_pts, True, "int"),
        ("Striker", fwd_pts, True, "int"),
    ]

    # --- 7. Goals ---
    goals_total = _sum_col(active, "sum_goals_scored")
    xg_total = _sum_col(active, "sum_expected_goals")
    goals_vs_xg = {m: goals_total[m] - xg_total[m] for m in managers}

    goals_rows = [
        ("Goalie", _sum_col(active[active["element_type"] == 1], "sum_goals_scored"), True, "int"),
        ("Defender", _sum_col(active[active["element_type"] == 2], "sum_goals_scored"), True, "int"),
        ("Midfield", _sum_col(active[active["element_type"] == 3], "sum_goals_scored"), True, "int"),
        ("Striker", _sum_col(active[active["element_type"] == 4], "sum_goals_scored"), True, "int"),
        ("xP Goals", xg_total, True, "float1"),
        ("Goals", goals_total, True, "int"),
        ("Goals vs xP Goals", goals_vs_xg, True, "signed_float1"),
    ]

    # --- 8. Assists ---
    assists_total = _sum_col(active, "sum_assists")
    xa_total = _sum_col(active, "sum_expected_assists")
    assists_vs_xa = {m: assists_total[m] - xa_total[m] for m in managers}

    assists_rows = [
        ("Goalie", _sum_col(active[active["element_type"] == 1], "sum_assists"), True, "int"),
        ("Defender", _sum_col(active[active["element_type"] == 2], "sum_assists"), True, "int"),
        ("Midfield", _sum_col(active[active["element_type"] == 3], "sum_assists"), True, "int"),
        ("Striker", _sum_col(active[active["element_type"] == 4], "sum_assists"), True, "int"),
        ("xP Assists", xa_total, True, "float1"),
        ("Assists", assists_total, True, "int"),
        ("Assists vs xP Assists", assists_vs_xa, True, "signed_float1"),
    ]

    # --- 9. Transfers ---
    transfer_rows = []
    if not df_transfers.empty:
        tr_best = df_transfers.groupby("manager")["net_gain"].max()
        tr_worst = df_transfers.groupby("manager")["net_gain"].min()
        tr_net = df_transfers.groupby("manager")["net_gain"].sum()
        tr_cnt = df_transfers.groupby("manager")["event"].count()
        transfer_rows = [
            ("Best Transfer", {m: float(tr_best.get(m, 0)) for m in managers}, True, "signed_int"),
            ("Worst Transfer", {m: float(tr_worst.get(m, 0)) for m in managers}, True, "signed_int"),
            ("Net Transfer Gain", {m: float(tr_net.get(m, 0)) for m in managers}, True, "signed_int"),
            ("Transfers Made", {m: int(tr_cnt.get(m, 0)) for m in managers}, False, "int"),
        ]

    stat_sections = [
        ("Gameweek Records", season_rows),
        ("Defense", defense_rows),
        ("Fouls", fouls_rows),
        ("Good/Bad Choices", choices_rows),
        ("Chaos & Luck", chaos_rows),
        ("FPL Points", pos_pts_rows),
        ("Goals", goals_rows),
        ("Assists", assists_rows),
    ]
    if transfer_rows:
        stat_sections.append(("Transfers", transfer_rows))

    # Tally Best & Worst awards across all stat rows (excluding All / Rest ties)
    best_tally = {m: 0 for m in managers}
    worst_tally = {m: 0 for m in managers}
    n_total = len(managers)

    for _, rows in stat_sections:
        for _, values, higher_is_better, _ in rows:
            clean = {m: v for m, v in values.items() if pd.notna(v)}
            if not clean:
                continue

            best_val = max(clean.values()) if higher_is_better else min(clean.values())
            worst_val = min(clean.values()) if higher_is_better else max(clean.values())
            if best_val == worst_val:
                continue

            best_mgrs = [m for m, v in clean.items() if v == best_val]
            worst_mgrs = [m for m, v in clean.items() if v == worst_val]

            if len(best_mgrs) < n_total - 1:
                for m in best_mgrs:
                    best_tally[m] += 1
            if len(worst_mgrs) < n_total - 1:
                for m in worst_mgrs:
                    worst_tally[m] += 1

    awards_rows = [
        ("Best Awards", best_tally, True, "int"),
        ("Worst Awards", worst_tally, False, "int"),
    ]

    all_sections = [("Season Awards", awards_rows)] + stat_sections

    for title, rows in all_sections:
        st.markdown(_render_section_html(title, managers, rows), unsafe_allow_html=True)