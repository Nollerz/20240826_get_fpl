from pathlib import Path
import sqlite3
from typing import Dict, Tuple

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yaml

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

BADGE_URL = "https://resources.premierleague.com/premierleague/badges/70/t{code}.png"
LINE_COLORS = ["#f97316", "#eab308", "#22c55e", "#38bdf8", "#3b82f6", "#ef4444"]


def inject_global_css() -> None:
    """Apply official FPL-inspired colour scheme, typography, and mobile responsiveness."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
            font-variant-numeric: tabular-nums;
        }

        /* Punchy FPL-style headings */
        h1 {
            font-size: 2rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.03em !important;
            padding-bottom: 0.2rem !important;
        }
        h2, h3 {
            font-size: 1.15rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.02em !important;
        }

        /* FPL KPI Cards with mint-to-cyan top strip (renders cleanly in PNG exports) */
        div[data-testid="stMetric"] {
            background-color: #26002b;
            background-image: linear-gradient(90deg, #00ff87, #04f5ff);
            background-size: 100% 3px;
            background-repeat: no-repeat;
            border: 1px solid #4a1550;
            border-radius: 8px;
            padding: 16px 16px 14px 16px;
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.72rem !important;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #d8c8db !important;
            font-weight: 700 !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.55rem !important;
            font-weight: 800 !important;
            letter-spacing: -0.02em;
            color: #ffffff !important;
        }

        /* Horizontal pill slicers */
        div[data-testid="stButtonGroup"] > div {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 6px !important;
        }
        div[data-testid="stButtonGroup"] button {
            width: auto !important;
            border-radius: 6px !important;
            border-color: #4a1550 !important;
        }

        /* Mobile tweaks */
        @media (max-width: 768px) {
            .block-container {
                padding-top: 2rem !important;
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
            }
            .mom-table {
                min-width: 660px !important;
            }
            .desktop-spacer {
                display: none !important;
            }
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


def _get_tables(conn: sqlite3.Connection) -> set:
    return {
        r[0]
        for r in conn.execute(
            "select name from sqlite_master where type='table'"
        ).fetchall()
    }


@st.cache_data(ttl=300)
def load_data(
    db_path: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    with sqlite3.connect(db_path) as conn:
        tables = _get_tables(conn)
        df_main = pd.read_sql_query("select * from out_main", conn)
        df_gw = pd.read_sql_query("select * from out_gw_stats", conn)

        # Ensure is_captain / is_vice_captain are present even on older fpl.db builds
        if (
            "is_captain" not in df_main.columns
            or "is_vice_captain" not in df_main.columns
        ) and "df_picks" in tables:
            df_picks = pd.read_sql_query(
                """
                select
                    team
                    ,event
                    ,element as pl_player_id
                    ,is_captain
                    ,is_vice_captain
                from
                    df_picks
                """,
                conn,
            )
            df_main = df_main.merge(
                df_picks,
                on=["team", "event", "pl_player_id"],
                how="left",
            )

        for col in ("is_captain", "is_vice_captain"):
            if col not in df_main.columns:
                df_main[col] = 0
            df_main[col] = df_main[col].fillna(0).astype(int)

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


@st.cache_data(ttl=300)
def load_teams(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        if "df_teams" not in _get_tables(conn):
            return pd.DataFrame(columns=["id", "name", "short_name", "code"])
        return pd.read_sql_query(
            "select id, name, short_name, code from df_teams", conn
        )


@st.cache_data(ttl=300)
def load_team_values(db_path: str) -> Dict[str, float]:
    """Return latest team value (£m) per manager display name from df_current."""
    with sqlite3.connect(db_path) as conn:
        if "df_current" not in _get_tables(conn):
            return {}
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


@st.cache_data(ttl=300)
def load_odds_history(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        if "odds_tunable" not in _get_tables(conn):
            return pd.DataFrame()
        df = pd.read_sql_query("select * from odds_tunable", conn)
    if not df.empty:
        df["manager"] = (
            df["manager"].str.lower().map(ODDS_DISPLAY_MAP).fillna(df["manager"])
        )
    return df


@st.cache_data(ttl=300)
def load_chips(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        if "df_chips" not in _get_tables(conn):
            return pd.DataFrame(columns=["name", "time", "event", "team", "team_id"])
        df = pd.read_sql_query("select * from df_chips", conn)
    if not df.empty:
        df["manager"] = df["team"].map(TEAM_DISPLAY_MAP).fillna(df["team"])
    return df


@st.cache_data(ttl=300)
def load_past_seasons(db_path: str) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        if "df_past" not in _get_tables(conn):
            return pd.DataFrame(
                columns=["season_name", "total_points", "rank", "team", "team_id"]
            )
        df = pd.read_sql_query("select * from df_past", conn)
    if not df.empty:
        df["manager"] = df["team"].map(TEAM_DISPLAY_MAP).fillna(df["team"])
    return df

def _format_season(val) -> str:
    """Format season code like 2425 -> '24/25'."""
    s = str(int(val)) if isinstance(val, (int, float)) and pd.notna(val) else str(val).strip()
    if len(s) == 4 and s.isdigit():
        return f"{s[:2]}/{s[2:]}"
    return s


@st.cache_data(ttl=300)
def load_hist_gw_scores(config_path: str = "config.yaml") -> Tuple[pd.DataFrame, str]:
    """Load historical GW scores from fpl_hist.xlsx (excluding current_season) + return current season label."""
    cfg_file = Path(config_path)
    cfg = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) if cfg_file.exists() else {}
    odds_cfg = (cfg or {}).get("odds", {})

    excel_path = Path(odds_cfg.get("input_excel", "outputs/fpl_hist.xlsx"))
    sheet_name = odds_cfg.get("sheet_name", "dataset")
    current_season = odds_cfg.get("current_season", 2627)
    current_season_lbl = _format_season(current_season)

    empty = pd.DataFrame(columns=["season", "season_sort", "event", "manager", "pts"])
    if not excel_path.exists():
        return empty, current_season_lbl

    df = pd.read_excel(excel_path, sheet_name=sheet_name)
    df.columns = [str(c).strip().lower() for c in df.columns]

    gw_col = next((c for c in ("gw", "event", "gameweek") if c in df.columns), None)
    if not {"player", "season", "value"}.issubset(df.columns) or gw_col is None:
        return empty, current_season_lbl

    df["season_num"] = pd.to_numeric(df["season"], errors="coerce")
    df = df[df["season_num"] != int(current_season)].copy()
    df["event"] = pd.to_numeric(df[gw_col], errors="coerce")
    df["pts"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["season_num", "event", "pts"])

    df["season_sort"] = df["season_num"].astype(int)
    df["season"] = df["season_sort"].map(_format_season)
    df["event"] = df["event"].astype(int)
    df["manager"] = (
        df["player"].astype(str).str.strip().str.lower().map(ODDS_DISPLAY_MAP).fillna(df["player"])
    )

    return df[["season", "season_sort", "event", "manager", "pts"]], current_season_lbl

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
                return "color: #00ff87; font-weight: 600;"
            if val < 0:
                return "color: #ff2882; font-weight: 600;"
        return "color: #ffffff;"

    def _color_neg_only(val):
        if isinstance(val, (int, float)) and val < 0:
            return "color: #ff2882; font-weight: 600;"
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
            subset=[label_col], **{"color": "#f9fafb", "font-weight": "600"}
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
                background-color: #26002b;
                color: #ffffff;
                border: 1px solid #4a1550;
                border-radius: 0.5rem;
                padding: 0.45rem 0.9rem;
                font-size: 14px;
                font-family: 'Plus Jakarta Sans', sans-serif;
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

                    const rawBg = pWin.getComputedStyle(
                        pDoc.querySelector('[data-testid="stApp"]') || pDoc.body
                    ).backgroundColor;
                    const appBg =
                        !rawBg || rawBg === "rgba(0, 0, 0, 0)" || rawBg === "transparent"
                            ? "#18001c"
                            : rawBg;

                    const canvas = await html2canvas(target, {{
                        backgroundColor: appBg,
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