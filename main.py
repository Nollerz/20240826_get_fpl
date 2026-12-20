import argparse
from datetime import datetime
import logging
from pathlib import Path
import sqlite3
import subprocess
import sys
from typing import Optional

import pandas as pd
import yaml

from fpl_client import FPLClient
from odds_simulator import run_odds_simulations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def launch_streamlit_app(app_path: str = "app/main_app.py") -> None:
    logger.info("Launching Streamlit dashboard: %s", app_path)
    subprocess.run([sys.executable, "-m", "streamlit", "run", app_path], check=True)


def run_api_and_sql(cfg: dict, run_ts: str) -> Optional[int]:
    """Fetch FPL API data, load into SQLite, execute SQL queries into output tables, and return remaining GWs."""
    api_cfg = cfg["api"]
    client = FPLClient(
        base_url=api_cfg["base_url"],
        timeout=api_cfg.get("timeout_seconds", 10),
        max_retries=api_cfg.get("max_retries", 3),
        backoff_factor=api_cfg.get("backoff_factor", 1.0),
    )

    logger.info("Starting FPL data extraction")
    tables = client.get_team_data(cfg["teams"])

    logger.info("Fetching fixtures and reference data")
    tables["df_fixtures"] = client.get_fixtures()
    (
        tables["df_gameweek"],
        tables["df_players_curr_gw"],
        tables["df_teams"],
        tables["df_months"],
    ) = client.get_reference_data()

    df_gw = tables["df_gameweek"]
    finished_gws = df_gw.loc[df_gw["finished"] == True, "id"]
    last_finished_gw = int(finished_gws.max()) if not finished_gws.empty else 0
    remaining_gws = max(0, 38 - last_finished_gw)

    pick_ids = set(tables["df_picks"]["element"].dropna().astype(int).unique())
    transfer_in_ids = set(tables["df_transfers"]["element_in"].dropna().astype(int).unique())
    transfer_out_ids = set(tables["df_transfers"]["element_out"].dropna().astype(int).unique())
    all_player_ids = sorted(pick_ids | transfer_in_ids | transfer_out_ids)

    tables["df_player_points"] = client.get_player_points(all_player_ids)

    db_path = cfg["database"]["path"]
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    logger.info("Loading %d raw tables into SQLite (%s)", len(tables), db_path)
    with sqlite3.connect(db_path) as conn:
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="replace", index=False)

        for q in cfg["queries"]:
            sql_file = Path(q["sql_path"])
            out_table = q["output_table"]
            if_exists = q.get("if_exists", "replace")

            logger.info("Running query '%s' from %s", q["name"], sql_file)
            query_text = sql_file.read_text(encoding="utf-8")
            result_df = pd.read_sql_query(query_text, conn)
            result_df["run_timestamp"] = run_ts

            result_df.to_sql(out_table, conn, if_exists=if_exists, index=False)
            logger.info(
                "Saved SQLite table '%s' (%d rows, %d cols, mode=%s)",
                out_table,
                *result_df.shape,
                if_exists,
            )

    return remaining_gws


def run_pipeline(
    config_path: str = "config.yaml",
    sql_only: bool = False,
    odds_only: bool = False,
    launch_app: bool = False,
) -> None:
    cfg = load_config(config_path)
    db_path = cfg["database"]["path"]
    ts_fmt = cfg.get("odds", {}).get("timestamp_format", "%Y-%m-%d %H:%M:%S")
    run_ts = datetime.now().strftime(ts_fmt)

    auto_remaining_gws = None
    if not odds_only:
        auto_remaining_gws = run_api_and_sql(cfg, run_ts=run_ts)

    if not sql_only and "odds" in cfg:
        run_odds_simulations(
            odds_cfg=cfg["odds"],
            db_path=db_path,
            run_timestamp=run_ts,
            auto_remaining_gws=auto_remaining_gws,
        )

    logger.info("Pipeline completed successfully (db=%s, run_ts=%s)", db_path, run_ts)

    if launch_app:
        launch_streamlit_app()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FPL Minileague Stats & Odds Pipeline")
    parser.add_argument(
        "--config", default="config.yaml", help="Path to YAML config file"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--sql-only", action="store_true", help="Only run API extraction and SQL transforms"
    )
    group.add_argument(
        "--odds-only", action="store_true", help="Only run Monte Carlo odds simulations"
    )
    parser.add_argument(
        "--launch-app",
        action="store_true",
        help="Launch the Streamlit dashboard after the pipeline finishes",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(
        config_path=args.config,
        sql_only=args.sql_only,
        odds_only=args.odds_only,
        launch_app=args.launch_app,
    )
