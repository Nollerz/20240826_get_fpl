from datetime import datetime
from fractions import Fraction
import logging
from pathlib import Path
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


def prep_fpl_data(
    raw_df: pd.DataFrame,
    current_season: int,
    chip_status: Optional[Dict[str, Dict[str, bool]]] = None,
) -> pd.DataFrame:
    """Transform raw gameweek logs into the manager summary DataFrame."""
    stats_df = raw_df.groupby("player")["value"].agg(["mean", "std"]).reset_index()
    stats_df.rename(columns={"mean": "mu", "std": "sigma"}, inplace=True)
    stats_df["sigma"] = stats_df["sigma"].fillna(15.0)

    current_df = raw_df[raw_df["season"] == current_season]
    points_df = current_df.groupby("player")["value"].sum().reset_index()
    points_df.rename(columns={"value": "current_points"}, inplace=True)

    managers_df = pd.merge(stats_df, points_df, on="player", how="left")
    managers_df["current_points"] = managers_df["current_points"].fillna(0.0)
    managers_df.set_index("player", inplace=True)

    chip_cols = ["BB", "TC", "FH", "WC"]
    if chip_status:
        chips_df = pd.DataFrame.from_dict(chip_status, orient="index")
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
            "Manager": manager,
            "Win Prob (%)": round(win_prob * 100, 2),
            "Decimal Odds": round((1 / win_prob), 2) if win_prob > 0 else np.inf,
            "Fractional Odds": get_fractional_odds(win_prob),
            "Bookies Odds": get_traditional_odds(win_prob),
        }

        if include_last_place:
            last_prob = last_counts[manager] / num_sims
            row.update(
                {
                    "Last Place Prob (%)": round(last_prob * 100, 2),
                    "Decimal Odds (Last Place)": round((1 / last_prob), 2)
                    if last_prob > 0
                    else np.inf,
                    "Fractional Odds (Last Place)": get_fractional_odds(last_prob),
                    "Bookies Odds (Last Place)": get_traditional_odds(last_prob),
                }
            )

        output_data.append(row)

    return (
        pd.DataFrame(output_data)
        .sort_values(by="Win Prob (%)", ascending=False)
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
    run_timestamp: Optional[str] = None,
    auto_remaining_gws: Optional[int] = None,
) -> Dict[str, Path]:
    """Load historical Excel dataset, run enabled Monte Carlo models, and write timestamped CSVs."""
    if not odds_cfg.get("enabled", True):
        logger.info("Odds simulation disabled in config; skipping.")
        return {}

    input_path = Path(odds_cfg["input_excel"])
    if not input_path.exists():
        logger.warning(
            "Odds input file not found at '%s'. Skipping odds simulations.", input_path
        )
        return {}

    ts_fmt = odds_cfg.get("timestamp_format", "%Y%m%d_%H%M%S")
    ts = run_timestamp or datetime.now().strftime(ts_fmt)
    out_dir = Path(odds_cfg.get("output_dir", "outputs/odds"))
    out_dir.mkdir(parents=True, exist_ok=True)

    rem_cfg = odds_cfg.get("remaining_gws", 4)
    if str(rem_cfg).lower() == "auto":
        if auto_remaining_gws is None:
            raise ValueError(
                "remaining_gws is set to 'auto', but API gameweek data was not fetched. "
                "Either run the full pipeline or set an integer value in config.yaml."
            )
        remaining_gws = int(auto_remaining_gws)
    else:
        remaining_gws = int(rem_cfg)

    logger.info(
        "Loading odds dataset from %s (sheet: %s) | remaining_gws=%d",
        input_path,
        odds_cfg.get("sheet_name", "dataset"),
        remaining_gws,
    )
    raw_df = pd.read_excel(input_path, sheet_name=odds_cfg.get("sheet_name", "dataset"))
    managers_df = prep_fpl_data(
        raw_df=raw_df,
        current_season=int(odds_cfg["current_season"]),
        chip_status=odds_cfg.get("chip_status", {}),
    )

    seed = odds_cfg.get("random_seed")
    rng = np.random.default_rng(seed)
    saved_files: Dict[str, Path] = {}

    # Save manager summary (mu, sigma, current_points, chips)
    summary_path = out_dir / f"managers_summary_{ts}.csv"
    summary_export = managers_df.reset_index().copy()
    summary_export["run_timestamp"] = ts
    summary_export["remaining_gws"] = remaining_gws
    summary_export.to_csv(summary_path, index=False)
    saved_files["managers_summary"] = summary_path
    logger.info("Saved %s", summary_path)

    models_cfg = odds_cfg.get("models", {})

    if models_cfg.get("static", {}).get("enabled", False):
        logger.info("Running static Monte Carlo model...")
        df_static = simulate_static(managers_df, models_cfg["static"], remaining_gws, rng)
        df_static["run_timestamp"] = ts
        df_static["remaining_gws"] = remaining_gws
        path = out_dir / f"odds_static_{ts}.csv"
        df_static.to_csv(path, index=False)
        saved_files["odds_static"] = path
        logger.info("Saved %s", path)

    if models_cfg.get("dynamic", {}).get("enabled", False):
        logger.info("Running dynamic Monte Carlo model...")
        df_dynamic = simulate_dynamic(managers_df, models_cfg["dynamic"], remaining_gws, rng)
        df_dynamic["run_timestamp"] = ts
        df_dynamic["remaining_gws"] = remaining_gws
        path = out_dir / f"odds_dynamic_{ts}.csv"
        df_dynamic.to_csv(path, index=False)
        saved_files["odds_dynamic"] = path
        logger.info("Saved %s", path)

    if models_cfg.get("tunable", {}).get("enabled", False):
        logger.info("Running tunable Monte Carlo model...")
        df_tunable = simulate_tunable(managers_df, models_cfg["tunable"], remaining_gws, rng)
        df_tunable["run_timestamp"] = ts
        df_tunable["remaining_gws"] = remaining_gws
        path = out_dir / f"odds_tunable_{ts}.csv"
        df_tunable.to_csv(path, index=False)
        saved_files["odds_tunable"] = path
        logger.info("Saved %s", path)

        # Also export a dedicated Last Place sorted view
        last_place_cols = [
            "Manager",
            "Last Place Prob (%)",
            "Decimal Odds (Last Place)",
            "Fractional Odds (Last Place)",
            "Bookies Odds (Last Place)",
            "run_timestamp",
            "remaining_gws",
        ]
        df_last = df_tunable[last_place_cols].sort_values(
            "Last Place Prob (%)", ascending=False
        )
        lp_path = out_dir / f"odds_last_place_{ts}.csv"
        df_last.to_csv(lp_path, index=False)
        saved_files["odds_last_place"] = lp_path
        logger.info("Saved %s", lp_path)

    return saved_files
