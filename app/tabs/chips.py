import pandas as pd
import streamlit as st

from app.common import style_dark_table

CHIP_CONFIG = [
    ("bboost", "Bench Boost"),
    ("3xc", "Triple Captain"),
    ("freehit", "Free Hit"),
    ("wildcard", "Wildcard"),
]


def _get_player_key_col(df_main: pd.DataFrame) -> str:
    """Detect the best player identifier column available in out_main."""
    for col in ("element", "player_id", "id", "web_name", "player_name"):
        if col in df_main.columns:
            return col
    return "position"


def _score_prev_team_in_gw(
    df_main: pd.DataFrame, manager: str, chip_gw: int, player_key: str
) -> int:
    """Score the manager's (chip_gw - 1) starting XI + captain using actual chip_gw points."""
    prev_gw = chip_gw - 1
    if prev_gw < 1:
        return 0

    prev_team = df_main[
        (df_main["manager"] == manager)
        & (df_main["event"] == prev_gw)
        & (df_main["is_bench"] == 0)
    ].copy()
    if prev_team.empty:
        return 0

    # Lookup actual raw points scored by each player in chip_gw
    gw_pts_lookup = (
        df_main[df_main["event"] == chip_gw]
        .groupby(player_key)["sum_total_points"]
        .max()
        .to_dict()
    )

    total = 0
    for _, row in prev_team.iterrows():
        pts = int(gw_pts_lookup.get(row[player_key], 0) or 0)
        is_cap = bool(row.get("is_captain", 0) == 1 and row.get("is_bench_captain", 0) == 0)
        is_vc_active = bool(row.get("is_vice_captain", 0) == 1 and row.get("is_bench_captain", 0) == 1)
        mult = 2 if (is_cap or is_vc_active) else 1
        total += pts * mult

    return total


def _build_chip_half_table(
    df_main: pd.DataFrame,
    df_chips: pd.DataFrame,
    managers: list[str],
    chip_code: str,
    gw_min: int,
    gw_max: int,
    player_key: str,
) -> pd.DataFrame:
    """Build a per-manager table for one chip in one half of the season."""
    sub_chips = df_chips[
        (df_chips["name"].astype(str).str.lower() == chip_code)
        & (df_chips["event"] >= gw_min)
        & (df_chips["event"] <= gw_max)
    ]

    rows = []
    for mgr in managers:
        mgr_chip = sub_chips[sub_chips["manager"] == mgr].sort_values("event")

        if mgr_chip.empty:
            base = {"Manager": mgr, "GW": "-"}
            if chip_code == "bboost":
                base.update({"Benefit": 0})
            elif chip_code == "3xc":
                base.update({"TC Total (3x)": 0, "Benefit": 0})
            else:
                base.update({"Chip Team": 0, "Pre-Chip Team": 0, "Benefit": 0})
            rows.append(base)
            continue

        gw = int(mgr_chip.iloc[0]["event"])
        gw_rows = df_main[(df_main["manager"] == mgr) & (df_main["event"] == gw)]

        if chip_code == "bboost":
            bench_pts = int(gw_rows[gw_rows["is_bench"] == 1]["sum_total_points"].sum())
            rows.append({"Manager": mgr, "GW": f"GW{gw}", "Benefit": bench_pts})

        elif chip_code == "3xc":
            cap_rows = gw_rows[
                ((gw_rows.get("is_captain", 0) == 1) & (gw_rows.get("is_bench_captain", 0) == 0))
                | ((gw_rows.get("is_vice_captain", 0) == 1) & (gw_rows.get("is_bench_captain", 0) == 1))
            ]
            base_pts = int(cap_rows["sum_total_points"].sum()) if not cap_rows.empty else 0
            rows.append(
                {
                    "Manager": mgr,
                    "GW": f"GW{gw}",
                    "TC Total (3x)": base_pts * 3,
                    "Benefit": base_pts,
                }
            )

        else:
            # Free Hit / Wildcard: actual GW score vs previous GW starting XI scored in this GW
            chip_pts = int(gw_rows["total_points_net_transfer"].sum())
            prev_pts = _score_prev_team_in_gw(df_main, mgr, gw, player_key)
            benefit = chip_pts - prev_pts if gw > 1 else 0
            rows.append(
                {
                    "Manager": mgr,
                    "GW": f"GW{gw}",
                    "Chip Team": chip_pts,
                    "Pre-Chip Team": prev_pts,
                    "Benefit": benefit,
                }
            )

    out = pd.DataFrame(rows)
    return out.sort_values(["Benefit", "Manager"], ascending=[False, True]).reset_index(drop=True)


def render_chips_tab(df_main: pd.DataFrame, df_chips: pd.DataFrame) -> None:
    st.caption(
        "Chip ROI split by 1st Half (GW 1–19) and 2nd Half (GW 20–38). "
        "Free Hit & Wildcard compare actual GW points against the prior GW's starting XI with zero transfers."
    )

    if df_main.empty:
        st.info("No gameweek data available in `out_main`.")
        return

    managers = sorted(df_main["manager"].dropna().unique().tolist())
    player_key = _get_player_key_col(df_main)

    chips_clean = df_chips.copy() if not df_chips.empty else pd.DataFrame(columns=["manager", "name", "event"])
    if not chips_clean.empty:
        chips_clean["event"] = pd.to_numeric(chips_clean["event"], errors="coerce")
        chips_clean = chips_clean.dropna(subset=["event"])

    # Pre-compute all 8 tables (4 chips x 2 halves)
    tables: dict[tuple[str, str], pd.DataFrame] = {}
    for code, _ in CHIP_CONFIG:
        tables[(code, "H1")] = _build_chip_half_table(df_main, chips_clean, managers, code, 1, 19, player_key)
        tables[(code, "H2")] = _build_chip_half_table(df_main, chips_clean, managers, code, 20, 38, player_key)

    # --- Overall Chip ROI Summary Table ---
    summary_rows = []
    for mgr in managers:
        h1_total = sum(
            int(tables[(code, "H1")].loc[tables[(code, "H1")]["Manager"] == mgr, "Benefit"].iloc[0])
            for code, _ in CHIP_CONFIG
        )
        h2_total = sum(
            int(tables[(code, "H2")].loc[tables[(code, "H2")]["Manager"] == mgr, "Benefit"].iloc[0])
            for code, _ in CHIP_CONFIG
        )
        chips_used = int((chips_clean["manager"] == mgr).sum()) if not chips_clean.empty else 0
        summary_rows.append(
            {
                "Manager": mgr,
                "Chips Used": chips_used,
                "1st Half ROI": h1_total,
                "2nd Half ROI": h2_total,
                "Total Chip ROI": h1_total + h2_total,
            }
        )

    df_summary = (
        pd.DataFrame(summary_rows)
        .sort_values("Total Chip ROI", ascending=False)
        .reset_index(drop=True)
    )

    # --- Top KPI Callouts ---
    k1, k2, k3 = st.columns(3)
    top_mgr = df_summary.iloc[0]
    k1.metric(
        "Best Chip Manager",
        f"{top_mgr['Manager']}",
        f"{int(top_mgr['Total Chip ROI']):+d} pts total",
    )
    h1_used = int((chips_clean["event"] <= 19).sum()) if not chips_clean.empty else 0
    h2_used = int((chips_clean["event"] >= 20).sum()) if not chips_clean.empty else 0
    k2.metric("1st Half Chips Used", f"{h1_used} / {len(managers) * 4}")
    k3.metric("2nd Half Chips Used", f"{h2_used} / {len(managers) * 4}")

    st.subheader("Overall Chip ROI Leaderboard")
    st.dataframe(
        style_dark_table(
            df_summary,
            label_col="Manager",
            signed_cols=["1st Half ROI", "2nd Half ROI", "Total Chip ROI"],
            red_if_neg_cols=["1st Half ROI", "2nd Half ROI", "Total Chip ROI"],
        ),
        hide_index=True,
        width="stretch",
    )

    st.divider()

    # --- Per-Chip Tables (1st Half vs 2nd Half) ---
    for code, label in CHIP_CONFIG:
        st.subheader(label)
        c1, c2 = st.columns(2, gap="medium")

        with c1:
            st.caption("1st Half (GW 1–19)")
            st.dataframe(
                style_dark_table(
                    tables[(code, "H1")],
                    label_col="Manager",
                    signed_cols=["Benefit"],
                    red_if_neg_cols=["Benefit"],
                ),
                hide_index=True,
                width="stretch",
            )

        with c2:
            st.caption("2nd Half (GW 20–38)")
            st.dataframe(
                style_dark_table(
                    tables[(code, "H2")],
                    label_col="Manager",
                    signed_cols=["Benefit"],
                    red_if_neg_cols=["Benefit"],
                ),
                hide_index=True,
                width="stretch",
            )