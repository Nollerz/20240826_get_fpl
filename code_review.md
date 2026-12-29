### 1. Repository Snapshot

* **Detected Stack & Type:** Python 3.11 / SQLite / Streamlit personal data pipeline & 16-view analytics dashboard
* **Overall Health Rating:** **Solid**
* **Key Strengths:**
  * **Clean modular UI:** Splitting the 16 dashboard views into individual modules under `app/tabs/` with a shared `app/common.py` makes the codebase easy to navigate and extend.
  * **Config-driven pipeline:** Centralising API retry settings, SQL query definitions, and Monte Carlo model parameters in `config.yaml` keeps `main.py` and `odds_simulator.py` clean and readable.
  * **Good UX & developer ergonomics:** Clear `README.md` with exact CLI flags (`--sql-only`, `--odds-only`, `--launch-app`), sensible `@st.cache_data` usage, and a working `.devcontainer` setup.

---

### 2. Prioritised Findings

| Priority | Category | Issue / Observation | Recommended Action |
| :--- | :--- | :--- | :--- |
| **P0 (Critical)** | Hygiene | **Missing `.gitignore`** and **mixed input/output data**: `outputs/fpl_hist.xlsx` (a static input) lives in `outputs/` alongside the generated `outputs/fpl.db`. Without a `.gitignore`, SQLite databases, `__pycache__/`, and virtualenvs can easily be committed. | Add a `.gitignore` (ignoring `outputs/`, `__pycache__/`, `.venv/`, `*.db`) and move `fpl_hist.xlsx` into a dedicated `data/` folder. |
| **P1 (High)** | Config / Maintainability | **Manager mappings duplicated across files**: Team keys and display names are split between `config.yaml` (`teams`, `odds.team_name_map`, `odds.chip_status`) and `app/common.py` (`TEAM_DISPLAY_MAP`, `ODDS_DISPLAY_MAP`). Adding/removing a manager next season requires editing multiple files. | Consolidate display names into `config.yaml` (e.g., under `teams`) and load the mapping dynamically in `app/common.py`. |
| **P1 (High)** | SQL / Code Debt | **Missing columns in `get_main_output.sql` force a Python workaround**: `is_captain` and `is_vice_captain` are omitted from `get_output`, forcing `app/common.py` to run a fallback SQLite query + Pandas merge against `df_picks` on every cache miss. | Add `is_captain` and `is_vice_captain` to `get_output` in `queries/live/get_main_output.sql` and remove the fallback merge in `app/common.py`. |
| **P2 (Medium)** | Code Duplication | **Duplicated constants & helpers across tabs**: `BADGE_URL` is redefined in `player_points.py` and `team_points.py`; `LINE_COLORS` is redefined in `mom.py` and `wow.py`; `RANK_BG_COLORS` and rank-count table rendering are duplicated between `mom.py` and `wow.py`. | Import `BADGE_URL` and `LINE_COLORS` from `app/common.py`, and extract shared rank-count / dark-card helpers into `app/common.py`. |
| **P2 (Medium)** | Tooling / DX | **No linter/formatter or basic unit tests**: Minor dead code is creeping in (unused `import numpy as np` in `template_diff.py`, unused `all_labels` in `wow.py`, unreferenced `check_counts` CTE in `get_main_output.sql`). Pure-logic functions (`odds_simulator.py`, `_optimal_squad_score` in `hindsight.py`) have no tests. | Add a lightweight `pyproject.toml` with `ruff` for instant lint/format checks, and add 1–2 small `pytest` files for `odds_simulator.py` and `hindsight.py`. |
| **P3 (Low)** | Repo Hygiene | **Scratchpad SQL files & loose root modules**: `queries/wip/roughwork_v1..v3.sql` are committed scratchpads, and `fpl_client.py` / `odds_simulator.py` sit loose at the root alongside `main.py`. | Delete (or gitignore) `queries/wip/` and optionally group `fpl_client.py` + `odds_simulator.py` into a `pipeline/` package while keeping `main.py` at the root. |

---

### 3. Proposed Target Directory Tree

```text
nollerz-20240826_get_fpl/
├── .devcontainer/
│   └── devcontainer.json
├── .streamlit/
│   └── config.toml
├── .gitignore                 # NEW: ignores outputs/, .venv/, __pycache__/, *.db
├── pyproject.toml             # NEW: minimal Ruff + Pytest config
├── README.md
├── config.yaml                # Single source of truth for team display names
├── requirements.txt
├── main.py                    # Root CLI entrypoint (unchanged UX)
├── data/
│   └── fpl_hist.xlsx          # MOVED from outputs/ (tracked static input)
├── outputs/                   # GITIGNORED (generated fpl.db lives here)
├── pipeline/                  # OPTIONAL: keeps root tidy
│   ├── __init__.py
│   ├── fpl_client.py          # MOVED from root
│   └── odds_simulator.py      # MOVED from root
├── queries/
│   ├── get_gw_stats.sql       # Flattened (no need for live/ once wip/ is gone)
│   ├── get_main_output.sql
│   └── get_transfers.sql
├── app/
│   ├── __init__.py
│   ├── common.py              # Loads display maps from config.yaml; shared constants/helpers
│   ├── main_app.py
│   └── tabs/
│       └── ... (16 tab modules, importing shared constants from app.common)
└── tests/                     # NEW: fast unit tests for pure logic
    ├── test_odds_simulator.py
    └── test_hindsight.py
```

---

### 4. Step-by-Step Migration Plan

1. **Add `.gitignore` and separate input data from outputs (P0)**
   ```bash
   mkdir -p data
   git mv outputs/fpl_hist.xlsx data/fpl_hist.xlsx
   ```
   * Update `input_excel: "data/fpl_hist.xlsx"` in `config.yaml` and the fallback path in `app/common.py` (`load_hist_gw_scores`).
   * Create `.gitignore` ignoring `outputs/`, `__pycache__/`, `.venv/`, and `*.db`.

2. **Add Ruff & clean up dead code (P2)**
   * Add a minimal `pyproject.toml` with `[tool.ruff]` and run `ruff check --fix .` to catch unused imports (`template_diff.py`) and variables (`wow.py`).
   * Remove `queries/wip/` (`git rm -r queries/wip`) and the unused `check_counts` CTE in `get_main_output.sql`.

3. **Fix SQL output & deduplicate manager config (P1)**
   * Add `is_captain` and `is_vice_captain` to the final `select` in `get_main_output.sql`, re-run `python main.py --sql-only`, and delete the fallback `df_picks` merge in `app/common.py`.
   * Move `TEAM_DISPLAY_MAP` / `ODDS_DISPLAY_MAP` into `config.yaml` and read them in `app/common.py`.

4. **Deduplicate tab constants & helpers (P2)**
   * Replace local `BADGE_URL` and `LINE_COLORS` definitions in `player_points.py`, `team_points.py`, `mom.py`, and `wow.py` with imports from `app.common`.
   * Move `RANK_BG_COLORS` and the shared rank-count table helper into `app/common.py`.

5. **Tidy root & add core logic tests (P2/P3)**
   ```bash
   mkdir -p pipeline tests
   touch pipeline/__init__.py
   git mv fpl_client.py pipeline/fpl_client.py
   git mv odds_simulator.py pipeline/odds_simulator.py
   ```
   * Update the two imports in `main.py` to `from pipeline.fpl_client import FPLClient` and `from pipeline.odds_simulator import run_odds_simulations`.
   * Add `tests/test_odds_simulator.py` (verifying `get_traditional_odds`, `prep_fpl_data`, and deterministic seeded simulation) and `tests/test_hindsight.py` (verifying `_optimal_squad_score` formation constraints).