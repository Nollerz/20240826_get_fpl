# FPL Minileague Stats, Odds & Streamlit Dashboard

Modular Python + SQLite pipeline and 16-view Streamlit dashboard for Fantasy Premier League minileagues.

## Setup

```powershell
python -m pip install -r requirements.txt
```

## Usage

```powershell
# Run full pipeline (API + SQL + Monte Carlo odds -> outputs/fpl.db) and launch Streamlit
python main.py --launch-app

# Run pipeline only
python main.py

# Run only API + SQL
python main.py --sql-only

# Run only Monte Carlo odds (uses live SQLite + Excel history)
python main.py --odds-only

# Launch Streamlit dashboard directly
python -m streamlit run app/main_app.py
```

## Included Dashboard Views (16)

1. **Summary** — GW / Month / Total Points with cascading slicers, dynamic FPL benchmarks, and bookies' odds
2. **Squad Spy (GW)** — Side-by-side 15-man squads with club badges, (C)/(V), bench divider, and unique differential highlights
3. **MoM** — Monthly points, Winner/Loser strip, Rank Counts, and interactive Bump Chart
4. **WoW** — Week-on-Week points, sticky manager column, GW range slider, Rank Counts, and Bump / Gap-to-1st chart
5. **Transfers** — KPI strip, Manager Transfer Leaderboard, and Transfer Log
6. **Transfer Timing** — Team Value banner + 4 heatmaps (Day of Week, Hour of Day, Days & Hours Before Deadline)
7. **Team Points** — 6-column Premier League club breakdown vs mini-league average with badges & data bars
8. **Player Points** — 6-column individual player breakdown vs mini-league average with badges & data bars
9. **Fun Stats** — Full season stat breakdown (Defense, Fouls, Choices, Chaos & Luck, Goals/xG, Assists/xA, Transfers)
10. **Odds History** — Title & Forfeit probability trends across Monte Carlo runs
11. **Captaincy** — Captaincy points, hit rate, blanks, Perma-Captain benchmark, and GW-by-GW matrix
12. **Chips & ROI** — Chip availability grid and exact points ROI per played chip
13. **Hindsight XI** — Optimal XI + Captain from each manager's own 15-man squad (Bench vs Captaincy points lost)
14. **xG/xA Luck Index** — Fraud Watch scatter plot and cumulative luck trend
15. **Template vs Diff** — Global ownership bar chart and 6x6 Squad Overlap copycat heatmap
16. **Hall of Fame** — Multi-season career leaderboard, inverted log-scale Overall Rank chart, and Season Points matrix
