# FPL Minileague Stats & Odds Pipeline (SQLite)

Modular Python + SQLite pipeline for pulling Fantasy Premier League API data, running SQL analytics, and storing timestamped Monte Carlo odds directly in a single SQLite database (`outputs/fpl.db`).

## Setup

```bash
pip install -r requirements.txt
```

## Usage

1. Edit `config.yaml` to update team IDs, remaining gameweeks (`remaining_gws` or `"auto"`), chip statuses, and Monte Carlo model parameters.
2. Place your historical Excel file at `outputs/fpl_hist.xlsx` (sheet `dataset`) for the odds simulations.
3. Run the pipeline:

```bash
# Run everything (API + SQL + timestamped Monte Carlo odds -> outputs/fpl.db)
python main.py

# Run only API extraction + SQL output tables
python main.py --sql-only

# Run only Monte Carlo odds simulations
python main.py --odds-only
```

## SQLite Tables (`outputs/fpl.db`)

- **Raw API tables (`replace`):** `df_past`, `df_current`, `df_chips`, `df_picks`, `df_picks_autosubs`, `df_transfers`, `df_fixtures`, `df_gameweek`, `df_players_curr_gw`, `df_teams`, `df_months`, `df_player_points`
- **SQL output tables (`replace`, with `run_timestamp`):** `out_main`, `out_gw_stats`, `out_transfers`
- **Monte Carlo odds tables (`append`, with `run_timestamp` & `remaining_gws`):** `odds_managers_summary`, `odds_static`, `odds_dynamic`, `odds_tunable`, `odds_last_place`
