from datetime import datetime
from fractions import Fraction
import logging
from pathlib import Path
import sqlite3
from typing import Dict, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

STANDARD_BOOKIE_FRACTIONS = [
    (1, 100), (1, 50), (1, 33), (1, 25), (1, 20), (1, 10), (1, 9), (1, 8),
    (1, 7), (1, 6), (1, 5), (1, 4), (2, 7), (3, 10), (1, 3), (4, 11),
    (2, 5), (4, 9), (1, 2), (8, 15), (4, 7), (3, 5), (8, 13), (4, 6),
    (8, 11), (4, 5), (5, 6), (9, 10),
    (1, 1),
    (11, 10), (6, 5), (5, 4), (11, 8), (6, 4), (13, 8), (7, 4), (15, 8),
    (2, 1), (9, 4), (5, 2), (11, 4), (3, 1), (10, 3), (7, 2), (4, 1), (9, 2),
    (5, 1), (11, 2), (6, 1), (13, 2), (7, 1), (15, 2), (8, 1), (9, 1),
    (10, 1), (11, 1), (12, 1), (14, 1), (16, 1), (18, 1), (20, 1), (25, 1),
    (28, 1), (33, 1), (40, 1), (50, 1), (66, 1), (80, 1), (100, 1),
    (150, 1), (200, 1), (500, 1),
]


def get_fractional_odds(prob: float) -> str:
    """Convert a decimal probability into a clean fractional odds string."""
    if prob <= 0:
        return "999/1"
    if prob >= 1:
        return "1/999"
    raw_fraction = (1 - prob) / prob
    frac = Fraction(raw_fraction).limit_denominator(100)
    return f"{frac.numerator}/{frac.denominator}"


def get_traditional_odds(prob: float) -> str:
    """Map a decimal probability to the closest standard UK bookmaker fraction."""
    if prob <= 0.001:
        return "1000/1"
    if prob >= 0.99:
        return "1/100"
    target_ratio = (1 - prob) / prob
    closest_frac = min(
        STANDARD_BOOKIE_FRACTIONS,
        key=lambda f: abs((f[0] / f[1]) - target_ratio),
    )
    return f"{closest_frac[0]}/{closest_frac[1]}"


def _load_live_season_from_db(
    conn: sqlite3.Connection,
    current_season: int,
    team_name_map: Dict[str, str],
) -> pd.DataFrame:
    """Pull current-season GW net points per manager from out_main in SQLite."""
    tables = {
        r[0]
        for r in conn.execute(
            "select name from sqlite_master where type='table'"
        ).fetchall()
    }
    if "out_main" not in tables:
        logger.warning("Table 'out_main' not found in SQLite; cannot load live season data.")
        return pd.DataFrame(columns=["player", "season", "gw", "value"])

    live_df = pd.read_sql_query(
        """
        select
            team
            ,event as gw
            ,sum(total_points_net_transfer) as value
        from
            out_main
        group by
            team
            ,event
        """,
        conn,
    )
    if live_df.empty:
        return pd.DataFrame(columns=["player", "season", "gw", "value"])

    live_df["player"] = (
        live_df["team"].str.lower().map(team_name_map).fillna(live_df["team"].str.lower())
    )
    live_df["season"] = int(current_season)
    return live_df[["player", "season", "gw", "value"]]


def _resolve_remaining_gws(
    conn: sqlite3.Connection,
    rem_cfg,
    auto_remaining_gws: Optional[int],
) -> int:
    """Resolve remaining_gws from config, API pass-through, or out_gw_stats in SQLite."""
    if str(rem_cfg).lower() != "auto":
        return int(rem_cfg)

    if auto_remaining_gws is not None:
        return int(auto_remaining_gws)

    tables = {
        r[0]
        for r in conn.execute(
            "select name from sqlite_master where type='table'"
        ).fetchall()
    }
    if "out_gw_stats" in tables:
        row = conn.execute(
            "select max(id) from out_gw_stats where finished = 1"
        ).fetchone()
        last_finished = int(row[0]) if row and row[0] is not None else 0
        return max(0, 38 - last_finished)

    raise ValueError(
        "remaining_gws is set to 'auto', but neither API data nor 'out_gw_stats' in SQLite is available."
    )


def prep_fpl_data(
    raw_df: pd.DataFrame,
    current_season: int,
    chip_status: Optional[Dict[str, Dict[str, bool]]] = None,
) -> pd.DataFrame:
    """Transform combined historical + live GW logs into the manager summary DataFrame."""
    df = raw_df.copy()
    df["player"] = df["player"].astype(str).str.strip().str.lower()

    stats_df = df.groupby("player")["value"].agg(["mean", "std"]).reset_index()
    stats_df.rename(columns={"mean": "mu", "std": "sigma"}, inplace=True)
    stats_df["sigma"] = stats_df["sigma"].fillna(15.0)

    current_df = df[df["season"] == current_season]
    points_df = current_df.groupby("player")["value"].sum().reset_index()
    points_df.rename(columns={"value": "current_points"}, inplace=True)

    managers_df = pd.merge(stats_df, points_df, on="player", how="left")
    managers_df["current_points"] = managers_df["current_points"].fillna(0.0)
    managers_df.set_index("player", inplace=True)

    chip_cols = ["BB", "TC", "FH", "WC"]
    if chip_status:
        norm_chips = {k.strip().lower(): v for k, v in chip_status.items()}
        chips_df = pd.DataFrame.from_dict(norm_chips, orient="index")
        managers_df = managers_df.join(chips_df)

    for col in chip_cols:
        if col not in managers_df.columns:
            managers_df[col] = False
        managers_df[col] = managers_df[col].fillna(False).astype(bool)

    return managers_df


def _format_odds_results(
    results: Dict[str, np.ndarray],
    num_sims: int,
    include_last_place: bool = False,
) -> pd.DataFrame:
    sims_matrix = np.array(list(results.values())).T
    manager_names = list(results.keys())

    winning_indices = np.argmax(sims_matrix, axis=1)
    win_counts = {name: 0 for name in manager_names}
    unique_w, counts_w = np.unique(winning_indices, return_counts=True)
    for idx, count in zip(unique_w, counts_w):
        win_counts[manager_names[idx]] = int(count)

    last_counts = {name: 0 for name in manager_names}
    if include_last_place:
        last_indices = np.argmin(sims_matrix, axis=1)
        unique_l, counts_l = np.unique(last_indices, return_counts=True)
        for idx, count in zip(unique_l, counts_l):
            last_counts[manager_names[idx]] = int(count)

    output_data = []
    for manager in manager_names:
        win_prob = win_counts[manager] / num_sims
        row = {
            "manager": manager,
            "win_prob_pct": round(win_prob * 100, 2),
            "decimal_odds": round((1 / win_prob), 2) if win_prob > 0 else None,
            "fractional_odds": get_fractional_odds(win_prob),
            "bookies_odds": get_traditional_odds(win_prob),
        }

        if include_last_place:
            last_prob = last_counts[manager] / num_sims
            row.update(
                {
                    "last_place_prob_pct": round(last_prob * 100, 2),
                    "decimal_odds_last_place": round((1 / last_prob), 2)
                    if last_prob > 0
                    else None,
                    "fractional_odds_last_place": get_fractional_odds(last_prob),
                    "bookies_odds_last_place": get_traditional_odds(last_prob),
                }
            )

        output_data.append(row)

    return (
        pd.DataFrame(output_data)
        .sort_values(by="win_prob_pct", ascending=False)
        .reset_index(drop=True)
    )


def simulate_static(
    managers_df: pd.DataFrame,
    model_cfg: dict,
    remaining_gws: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Static EV Monte Carlo simulation (Normal distribution + fixed chip EV)."""
    num_sims = int(model_cfg.get("num_sims", 100000))
    chip_ev = model_cfg.get("chip_ev", {"BB": 0, "TC": 0, "FH": 0, "WC": 0})
    results = {}

    for manager, row in managers_df.iterrows():
        if remaining_gws > 0:
            sim_gws = rng.normal(
                loc=row["mu"], scale=row["sigma"], size=(num_sims, remaining_gws)
            )
            totals = sim_gws.sum(axis=1) + row["current_points"]
        else:
            totals = np.full(num_sims, row["current_points"], dtype=float)

        chip_bonus = sum(
            chip_ev.get(chip, 0) for chip in ("BB", "TC", "FH", "WC") if row.get(chip, False)
        )
        results[manager] = totals + chip_bonus

    return _format_odds_results(results, num_sims=num_sims, include_last_place=False)


def simulate_dynamic(
    managers_df: pd.DataFrame,
    model_cfg: dict,
    remaining_gws: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Dynamic Monte Carlo simulation (Normal distribution + probabilistic chips)."""
    num_sims = int(model_cfg.get("num_sims", 100000))
    wc_boost = float(model_cfg.get("wc_ev_boost", 3.5))
    chips_cfg = model_cfg.get("chips", {})
    results = {}

    for manager, row in managers_df.iterrows():
        active_mu = row["mu"] + (wc_boost if row.get("WC", False) else 0.0)
        if remaining_gws > 0:
            sim_gws = rng.normal(
                loc=active_mu, scale=row["sigma"], size=(num_sims, remaining_gws)
            )
            totals = sim_gws.sum(axis=1) + row["current_points"]
        else:
            totals = np.full(num_sims, row["current_points"], dtype=float)

        chip_bonus = np.zeros(num_sims)
        for chip in ("BB", "TC", "FH"):
            if row.get(chip, False) and chip in chips_cfg:
                params = chips_cfg[chip]
                sim = rng.normal(loc=params["loc"], scale=params["scale"], size=num_sims)
                chip_bonus += np.clip(sim, params.get("min"), params.get("max"))

        results[manager] = totals + chip_bonus

    return _format_odds_results(results, num_sims=num_sims, include_last_place=False)


def simulate_tunable(
    managers_df: pd.DataFrame,
    model_cfg: dict,
    remaining_gws: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Tunable Monte Carlo simulation (Gamma or Normal + clipped chips + last place odds)."""
    num_sims = int(model_cfg.get("num_sims", 1000000))
    gw_dist = model_cfg.get("gw_distribution", "gamma").lower()
    wc_boost = float(model_cfg.get("wc_ev_boost", 3.5))
    chips_cfg = model_cfg.get("chips", {})
    results = {}

    for manager, row in managers_df.iterrows():
        active_mu = row["mu"] + (wc_boost if row.get("WC", False) else 0.0)
        sigma = row["sigma"]

        if remaining_gws > 0:
            if gw_dist == "gamma" and active_mu > 0 and sigma > 0:
                k = (active_mu / sigma) ** 2
                theta = (sigma ** 2) / active_mu
                sim_gws = rng.gamma(shape=k, scale=theta, size=(num_sims, remaining_gws))
            else:
                sim_gws = rng.normal(
                    loc=active_mu, scale=sigma, size=(num_sims, remaining_gws)
                )
            totals = sim_gws.sum(axis=1) + row["current_points"]
        else:
            totals = np.full(num_sims, row["current_points"], dtype=float)

        chip_bonus = np.zeros(num_sims)
        for chip in ("BB", "TC", "FH"):
            if row.get(chip, False) and chip in chips_cfg:
                params = chips_cfg[chip]
                sim = rng.normal(loc=params["loc"], scale=params["scale"], size=num_sims)
                chip_bonus += np.clip(sim, params.get("min"), params.get("max"))

        results[manager] = totals + chip_bonus

    return _format_odds_results(results, num_sims=num_sims, include_last_place=True)


def run_odds_simulations(
    odds_cfg: dict,
    db_path: str,
    run_timestamp: Optional[str] = None,
    auto_remaining_gws: Optional[int] = None,
) -> Dict[str, int]:
    """Combine historical Excel data + live SQLite current season, run Monte Carlo models, and write to SQLite."""
    if not odds_cfg.get("enabled", True):
        logger.info("Odds simulation disabled in config; skipping.")
        return {}

    current_season = int(odds_cfg["current_season"])
    ts_fmt = odds_cfg.get("timestamp_format", "%Y-%m-%d %H:%M:%S")
    ts = run_timestamp or datetime.now().strftime(ts_fmt)
    if_exists = odds_cfg.get("if_exists", "append")
    team_name_map = {
        k.lower(): v.lower()
        for k, v in odds_cfg.get("team_name_map", {}).items()
    }

    # 1. Load past seasons from Excel (excluding current_season to avoid duplicates)
    hist_frames = []
    input_path = Path(odds_cfg["input_excel"])
    if input_path.exists():
        logger.info(
            "Loading historical odds dataset from %s (sheet: %s)",
            input_path,
            odds_cfg.get("sheet_name", "dataset"),
        )
        hist_df = pd.read_excel(
            input_path, sheet_name=odds_cfg.get("sheet_name", "dataset")
        )
        hist_df = hist_df[hist_df["season"] != current_season]
        hist_frames.append(hist_df[["player", "season", "value"]])
    else:
        logger.warning(
            "Historical Excel not found at '%s'; using live SQLite season data only.",
            input_path,
        )

    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    rows_written: Dict[str, int] = {}
    with sqlite3.connect(db_path) as conn:
        # 2. Load live current season from out_main in SQLite
        live_df = _load_live_season_from_db(conn, current_season, team_name_map)
        if not live_df.empty:
            logger.info(
                "Loaded %d live manager-GW rows for season %d from SQLite 'out_main'",
                len(live_df),
                current_season,
            )
            hist_frames.append(live_df[["player", "season", "value"]])

        if not hist_frames:
            logger.warning("No historical or live data available; skipping odds simulations.")
            return {}

        combined_df = pd.concat(hist_frames, ignore_index=True)
        remaining_gws = _resolve_remaining_gws(
            conn, odds_cfg.get("remaining_gws", "auto"), auto_remaining_gws
        )
        logger.info("Running Monte Carlo simulations with remaining_gws=%d", remaining_gws)

        managers_df = prep_fpl_data(
            raw_df=combined_df,
            current_season=current_season,
            chip_status=odds_cfg.get("chip_status", {}),
        )

        seed = odds_cfg.get("random_seed")
        rng = np.random.default_rng(seed)

        table_names = odds_cfg.get("tables", {})
        models_cfg = odds_cfg.get("models", {})

        def _write(df: pd.DataFrame, key: str, default_table: str) -> None:
            tbl = table_names.get(key, default_table)
            df = df.copy()
            df.insert(0, "run_timestamp", ts)
            df.insert(1, "remaining_gws", remaining_gws)
            df.to_sql(tbl, conn, if_exists=if_exists, index=False)
            rows_written[tbl] = len(df)
            logger.info("Wrote %d rows to SQLite table '%s' (%s)", len(df), tbl, if_exists)

        _write(managers_df.reset_index(), "managers_summary", "odds_managers_summary")

        if models_cfg.get("static", {}).get("enabled", False):
            logger.info("Running static Monte Carlo model...")
            df_static = simulate_static(managers_df, models_cfg["static"], remaining_gws, rng)
            _write(df_static, "static", "odds_static")

        if models_cfg.get("dynamic", {}).get("enabled", False):
            logger.info("Running dynamic Monte Carlo model...")
            df_dynamic = simulate_dynamic(managers_df, models_cfg["dynamic"], remaining_gws, rng)
            _write(df_dynamic, "dynamic", "odds_dynamic")

        if models_cfg.get("tunable", {}).get("enabled", False):
            logger.info("Running tunable Monte Carlo model...")
            df_tunable = simulate_tunable(managers_df, models_cfg["tunable"], remaining_gws, rng)
            _write(df_tunable, "tunable", "odds_tunable")

            last_place_cols = [
                "manager",
                "last_place_prob_pct",
                "decimal_odds_last_place",
                "fractional_odds_last_place",
                "bookies_odds_last_place",
            ]
            df_last = df_tunable[last_place_cols].sort_values(
                "last_place_prob_pct", ascending=False
            )
            _write(df_last, "last_place", "odds_last_place")

    return rows_written