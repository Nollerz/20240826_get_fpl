# FPL Minileague Stats, Odds & Streamlit Dashboard

Modular Python + SQLite pipeline and multi-tab Streamlit dashboard for Fantasy Premier League minileagues.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

1. Edit `config.yaml` to update team IDs, chip statuses, and Monte Carlo parameters.
2. Place your historical Excel file at `outputs/fpl_hist.xlsx` (sheet `dataset`) for past-season stats; current-season points and GWs are pulled automatically from `outputs/fpl.db`.
3. Run the pipeline and dashboard:

```bash
# Run full pipeline (API + SQL + Monte Carlo odds -> outputs/fpl.db) and launch Streamlit
python main.py --launch-app

# Run pipeline only (no browser)
python main.py

# Run only API + SQL
python main.py --sql-only

# Run only Monte Carlo odds (uses live SQLite + Excel history)
python main.py --odds-only

# Launch Streamlit dashboard directly without re-fetching data
python -m streamlit run app/main_app.py
```

## Project Structure

- `config.yaml` — API settings, SQLite path, team IDs, SQL queries, and Monte Carlo config
- `main.py` — Pipeline orchestrator with `--sql-only`, `--odds-only`, and `--launch-app`
- `fpl_client.py` — Retrying FPL API client
- `odds_simulator.py` — Static, Dynamic, and Tunable (Gamma/Normal + Last Place) Monte Carlo sims
- `app/` — Modular Streamlit dashboard (`common.py`, `main_app.py`, `tabs/summary.py`, `tabs/transfers.py`)
- `queries/live/` — SQLite transformation scripts
