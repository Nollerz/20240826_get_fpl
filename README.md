# FPL Minileague Stats Pipeline

Modular Python + SQLite pipeline for pulling Fantasy Premier League API data and generating minileague analytics CSVs.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

1. Edit `config.yaml` to update team IDs, database persistence (`:memory:` or a `.db` path), or registered SQL queries.
2. Run the pipeline:

```bash
python main.py
```

Outputs are written to `outputs/raw_data/`.
