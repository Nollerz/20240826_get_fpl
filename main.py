import logging
import sqlite3
from pathlib import Path

import pandas as pd
import yaml

from fpl_client import FPLClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_pipeline(config_path: str = "config.yaml") -> None:
    cfg = load_config(config_path)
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

    pick_ids = set(tables["df_picks"]["element"].dropna().astype(int).unique())
    transfer_in_ids = set(tables["df_transfers"]["element_in"].dropna().astype(int).unique())
    transfer_out_ids = set(tables["df_transfers"]["element_out"].dropna().astype(int).unique())
    all_player_ids = sorted(pick_ids | transfer_in_ids | transfer_out_ids)

    tables["df_player_points"] = client.get_player_points(all_player_ids)

    db_path = cfg["database"]["path"]
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    logger.info("Loading %d tables into SQLite (%s)", len(tables), db_path)
    with sqlite3.connect(db_path) as conn:
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="replace", index=False)

        for q in cfg["queries"]:
            sql_file = Path(q["sql_path"])
            out_file = Path(q["output_csv"])
            out_file.parent.mkdir(parents=True, exist_ok=True)

            logger.info("Running query '%s' from %s", q["name"], sql_file)
            query_text = sql_file.read_text(encoding="utf-8")
            result_df = pd.read_sql_query(query_text, conn)

            result_df.to_csv(out_file, index=False)
            logger.info("Saved %s (%d rows, %d cols)", out_file, *result_df.shape)

    logger.info("Pipeline completed successfully")


if __name__ == "__main__":
    run_pipeline()
