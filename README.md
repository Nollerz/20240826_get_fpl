# FPL Minileague Stats & Odds Pipeline

Modular Python + SQLite pipeline for pulling Fantasy Premier League API data, running SQL analytics, and generating date- & timestamped Monte Carlo odds (static, dynamic, and tunable Gamma/Normal models).

## Setup

```bash
pip install -r requirements.txt
```

## Usage

1. Edit `config.yaml` to update team IDs, remaining gameweeks (`remaining_gws` or `"auto"`), chip statuses, and Monte Carlo model parameters.
2. Place your historical Excel file at `outputs/fpl_hist.xlsx` (sheet `dataset`) for the odds simulations.
3. Run the pipeline:

```bash
# Run everything (API + SQL + timestamped Monte Carlo odds)
python main.py

# Run only API extraction + SQL exports
python main.py --sql-only

# Run only Monte Carlo odds simulations
python main.py --odds-only
```

## Outputs

- `outputs/raw_data/`: `main.csv`, `gw_stats.csv`, `transfers.csv`
- `outputs/odds/`: Date & timestamped CSVs per run (`YYYYMMDD_HHMMSS`):
  - `managers_summary_<timestamp>.csv` (mean, std dev, current points, chips)
  - `odds_static_<timestamp>.csv`
  - `odds_dynamic_<timestamp>.csv`
  - `odds_tunable_<timestamp>.csv` (win + last place odds)
  - `odds_last_place_<timestamp>.csv` (sorted by last place probability)
