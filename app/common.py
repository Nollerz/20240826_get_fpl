from pathlib import Path
import sqlite3
from typing import Dict, Tuple

import pandas as pd
import streamlit as st
import yaml
import streamlit.components.v1 as components

TEAM_DISPLAY_MAP: Dict[str, str] = {
    "pad": "Paddy",
    "mol": "Molly",
    "sean": "Sean",
    "dec": "Dec",
    "der": "Derek",
    "corm": "Nolan",
}

ODDS_DISPLAY_MAP: Dict[str, str] = {
    "pad": "Paddy",
    "molly": "Molly",
    "sean": "Sean",
    "dec": "Dec",
    "der": "Derek",
    "nolan": "Nolan",
}


def inject_global_css() -> None:
    """Flow st.pills horizontally and wrap cleanly inside their container."""
    st.markdown(
        """
        <style>
        div[data-testid="stButtonGroup"] > div {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 6px !important;
        }
        div[data-testid="stButtonGroup"] button {
            width: auto !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

def get_db_path(config_path: str = "config.yaml") -> str:
    cfg_file = Path(config_path)
    if cfg_file.exists():
        with open(cfg_file, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return cfg.get("database", {}).get("path", "outputs/fpl.db")
    return "outputs/fpl.db"


@st.cache_data(ttl=300)
def load_data(
    db_path: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with sqlite3.connect(db_path) as conn:
        df_main = pd.read_sql_query("select * from out_main", conn)
        df_gw = pd.read_sql_query("select * from out_gw_stats", conn)

        tables = {
            r[0]
            for r in conn.execute(
                "select name from sqlite_master where type='table'"
            ).fetchall()
        }

        df_transfers = (
            pd.read_sql_query("select * from out_transfers", conn)
            if "out_transfers" in tables
            else pd.DataFrame()
        )

        if "odds_tunable" in tables:
            df_odds = pd.read_sql_query(
                """
                select
                    manager
                    ,bookies_odds
                    ,bookies_odds_last_place
                    ,run_timestamp
                from
                    odds_tunable
                where 1=1
                    and run_timestamp = (select max(run_timestamp) from odds_tunable)
                """,
                conn,
            )
        else:
            df_odds = pd.DataFrame(
                columns=[
                    "manager",
                    "bookies_odds",
                    "bookies_odds_last_place",
                    "run_timestamp",
                ]
            )

    df_main["manager"] = df_main["team"].map(TEAM_DISPLAY_MAP).fillna(df_main["team"])

    if not df_transfers.empty:
        df_transfers["manager"] = (
            df_transfers["team"].map(TEAM_DISPLAY_MAP).fillna(df_transfers["team"])
        )
        df_transfers["in_points"] = df_transfers["in_points"].fillna(0).astype(int)
        df_transfers["out_points"] = df_transfers["out_points"].fillna(0).astype(int)
        df_transfers["net_gain"] = (
            df_transfers["in_points"] - df_transfers["out_points"]
        )

    if not df_odds.empty:
        df_odds["manager"] = (
            df_odds["manager"]
            .str.lower()
            .map(ODDS_DISPLAY_MAP)
            .fillna(df_odds["manager"])
        )

    return df_main, df_gw, df_odds, df_transfers


def style_dark_table(
    df: pd.DataFrame,
    label_col: str,
    signed_cols: list,
    red_if_neg_cols: list,
    float_cols: list = None,
) -> "pd.io.formats.style.Styler":
    """Dark-mode styling: + green, - red, else white, with bright blue label column."""
    float_cols = float_cols or []
    fmt = {}
    for col in df.columns:
        if col in signed_cols and col in float_cols:
            fmt[col] = lambda v: f"{v:+,.1f}" if pd.notna(v) and v != 0 else "0.0"
        elif col in signed_cols:
            fmt[col] = lambda v: f"{v:+,.0f}" if pd.notna(v) and v != 0 else "0"
        elif col in float_cols:
            fmt[col] = "{:,.1f}"
        elif pd.api.types.is_numeric_dtype(df[col]):
            fmt[col] = "{:,.0f}"

    def _color_signed(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return "color: #4ade80; font-weight: 600;"
            if val < 0:
                return "color: #f87171; font-weight: 600;"
        return "color: #ffffff;"

    def _color_neg_only(val):
        if isinstance(val, (int, float)) and val < 0:
            return "color: #f87171; font-weight: 600;"
        return "color: #ffffff;"

    signed_present = [c for c in signed_cols if c in df.columns]
    neg_only_present = [
        c for c in red_if_neg_cols if c in df.columns and c not in signed_present
    ]
    other_cols = [
        c
        for c in df.columns
        if c not in ([label_col] + signed_present + neg_only_present)
    ]

    return (
        df.style.format(fmt)
        .set_properties(
            subset=[label_col], **{"color": "#60a5fa", "font-weight": "600"}
        )
        .set_properties(subset=other_cols, **{"color": "#ffffff"})
        .map(_color_signed, subset=signed_present)
        .map(_color_neg_only, subset=neg_only_present)
    )

def render_screenshot_button(label: str = "Download Page Image") -> None:
    """Render a button that captures the current Streamlit page as a full-height PNG."""
    components.html(
        f"""
        <div style="display:flex; justify-content:flex-end; align-items:center; height:42px;">
            <button id="fpl-snap-btn" style="
                background-color: #262730;
                color: #ffffff;
                border: 1px solid #4a4d57;
                border-radius: 0.5rem;
                padding: 0.45rem 0.9rem;
                font-size: 14px;
                font-family: 'Source Sans Pro', sans-serif;
                cursor: pointer;
                width: 100%;
            ">{label}</button>
        </div>
        <script>
            const btn = document.getElementById("fpl-snap-btn");

            function loadHtml2Canvas(pWin, pDoc) {{
                return new Promise((resolve, reject) => {{
                    if (pWin.html2canvas) return resolve(pWin.html2canvas);
                    const s = pDoc.createElement("script");
                    s.src = "https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js";
                    s.onload = () => resolve(pWin.html2canvas);
                    s.onerror = reject;
                    pDoc.head.appendChild(s);
                }});
            }}

            btn.addEventListener("click", async () => {{
                btn.disabled = true;
                btn.innerText = "Capturing...";
                try {{
                    const pWin = window.parent;
                    const pDoc = pWin.document;
                    const html2canvas = await loadHtml2Canvas(pWin, pDoc);

                    const target =
                        pDoc.querySelector('[data-testid="stMainBlockContainer"]') ||
                        pDoc.querySelector('section[data-testid="stMain"]') ||
                        pDoc.body;

                    const canvas = await html2canvas(target, {{
                        backgroundColor: "#0e1117",
                        scale: 2,
                        useCORS: true,
                        logging: false,
                        windowWidth: target.scrollWidth,
                        windowHeight: target.scrollHeight,
                    }});

                    const now = new Date();
                    const ts = now.toISOString().replace(/[-:T]/g, "").slice(0, 15);
                    const link = pDoc.createElement("a");
                    link.download = `fpl_snapshot_${{ts}}.png`;
                    link.href = canvas.toDataURL("image/png");
                    link.click();
                }} catch (err) {{
                    console.error("Screenshot failed:", err);
                    alert("Could not capture screenshot. Check browser console.");
                }} finally {{
                    btn.disabled = false;
                    btn.innerText = "{label}";
                }}
            }});
        </script>
        """,
        height=48,
    )

@st.cache_data(ttl=300)
def load_teams(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(
            "select id, name, short_name, code from df_teams",
            conn,
        )

@st.cache_data(ttl=300)
def load_team_values(db_path: str) -> Dict[str, float]:
    """Return latest team value (£m) per manager display name from df_current."""
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            """
            select
                a.team
                ,a.value
            from
                df_current as a
                    inner join (
                        select team, max(event) as max_event
                        from df_current
                        group by team
                    ) as b
                        on a.team = b.team
                        and a.event = b.max_event
            """,
            conn,
        )
    if df.empty or "value" not in df.columns:
        return {}
    df["manager"] = df["team"].map(TEAM_DISPLAY_MAP).fillna(df["team"])
    return {
        row["manager"]: round(float(row["value"]) / 10.0, 1)
        for _, row in df.iterrows()
        if pd.notna(row["value"])
    }    