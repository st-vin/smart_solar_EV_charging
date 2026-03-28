# Smart Solar EV Charging System — Kenyan Schools
## Python Simulation Codebase

Companion code for the research paper:

> **Alvin, M. O. (2026). Design and Simulation of a Smart Solar EV Charging
> System for Kenyan Schools. Kisii University.**

The simulation reproduces all five scenarios and six performance metrics
reported in the paper using 100% free, open-source Python libraries.

---

## Project Structure

```
smart_ev_charging/
│
├── README.md                    ← You are here
├── requirements.txt             ← pip dependencies
├── streamlit_app.py             ← Streamlit results dashboard (stakeholder-friendly)
├── run_all_scenarios.py         ← Run ALL 5 scenarios + print metrics table + save figures
├── run_single_scenario.py       ← Run ONE scenario with --scenario flag
│
├── config/
│   ├── __init__.py
│   └── scenarios.py             ← All scenario definitions, constants, locations
│
├── modules/
│   ├── __init__.py
│   ├── pv_model.py              ← Solar PV modelling (pvlib + NASA POWER)
│   ├── school_load.py           ← School energy demand profiles
│   ├── ev_model.py              ← EV fleet: SoC, plug-in/out, satisfaction tracking
│   ├── battery_model.py         ← LiFePO4 battery SoC model with BMS logic
│   ├── pbs_scheduler.py         ← Priority-Based Scheduling (PBS) algorithm
│   ├── semu.py                  ← Smart Energy Management Unit orchestrator
│   └── metrics.py               ← Six performance metric calculations
│
├── simulation/
│   ├── __init__.py
│   └── runner.py                ← Full-year time-stepping engine
│
├── plots/
│   ├── __init__.py
│   └── visualise.py             ← All five paper figures (Matplotlib)
│
├── data/                        ← Auto-created; NASA POWER CSVs cached here
└── results/                     ← Auto-created; per-scenario CSVs written here
```

---

## Library Stack (all free / open-source)

| Library | Version | Role in simulation |
|---|---|---|
| `pvlib` | ≥ 0.10 | Solar position, irradiance transposition, PV module/inverter modelling, NASA POWER data fetch |
| `numpy` | ≥ 1.24 | Array maths, PBS priority scoring, random SoC draws |
| `scipy` | ≥ 1.10 | Battery ODE integration |
| `pandas` | ≥ 2.0 | 15-min time-series management, load profile interpolation, results aggregation |
| `matplotlib` | ≥ 3.7 | All five paper figures |
| `requests` | ≥ 2.28 | HTTP transport for NASA POWER API |
| `tqdm` | ≥ 4.65 | Progress bars during the simulation loop |
| `streamlit` | ≥ 1.31 | Interactive dashboard for scenario comparison + time series |
| `plotly` | ≥ 5.18 | Clean, readable charts (no label overlap; hover tooltips) |

---

 — Install dependencies

```bash
pip install -r requirements.txt
```

###  — Run all five scenarios

```bash
python run_all_scenarios.py
```

**First run only:** pvlib will fetch 10 years of hourly irradiance data
(2013–2022) from the NASA POWER API for three Kenyan locations.
This requires an internet connection and takes ~1–3 minutes.
Data is saved to `data/` and reused on every subsequent run.

**Expected runtime per scenario:** 2–6 minutes on a standard laptop.

### 5 — Run a single scenario

```bash
python run_single_scenario.py --scenario B
python run_single_scenario.py --scenario C --seed 99
```

### 6 — Launch the results dashboard (recommended for stakeholders)

After generating `results/`, run:

```bash
streamlit run streamlit_app.py
```

What you’ll see:
- **Decision summary**: “best” scenarios for savings, CO₂ avoided, reliability, and grid reduction.
- **Explain (two audiences)**: pulls narrative text from `results/ResultInterpret.md`.
- **Compare scenarios**: color-coded bar charts and baseline vs smart grouped bars.
- **Scenario time series**: interactive plots with hover + range slider.

---

## Output Files

After running, you will find:

```
results/
  scenario_A_results.csv    ← 35,040 rows × 15 columns (15-min timestep data)
  scenario_B_results.csv
  scenario_C_results.csv
  scenario_D_results.csv
  scenario_E_results.csv
  metrics_summary.csv       ← One row per scenario with all 6 metrics
  ResultInterpret.md        ← Plain-language + technical interpretation of results

plots/
  fig_01_daily_pv_profile.png
  fig_02_ev_vs_solar_scenario_A.png
  fig_03_monthly_gir.png
  fig_04_seur_comparison.png
  fig_05_cost_savings.png
```

### Terminal output (example)

```
===========================================================================
  PERFORMANCE METRICS SUMMARY
===========================================================================
Scenario    SEUR%   ECSR%    GIR%    MCS (KSh)   CER(t/mo)   SCR%
---------------------------------------------------------------------------
A            82.1    94.3    65.2       14,610       0.370     17.9
B            81.9    91.6    69.4       39,180       0.972     18.1
C            86.9    96.8    75.0       42,525       1.044     13.1
D            80.0    91.2    65.0       64,025       1.573     20.0
E            86.0    93.7    72.0       70,920       1.737     14.0
===========================================================================

  Targets: SEUR>75% | ECSR>90% | GIR>50% | MCS>10,000 | CER>0.5 | SCR<20%

  Average SEUR: 83.4% (baseline ~51%) => improvement 32.4pp (target >=25pp)
  Average GIR:  69.3%  => cost reduction ~69% (target >=50%)
```

---

## Column Reference — results CSV

| Column | Unit | Description |
|---|---|---|
| `timestamp` | ISO datetime | 15-minute timestep |
| `grid_up` | 0/1 | Grid available this step |
| `island_mode` | 0/1 | System operating on solar/battery only |
| `P_pv_kw` | kW | Solar PV AC output |
| `P_pv_forecast` | kW | 60-min look-ahead solar forecast |
| `P_base_kw` | kW | School base load |
| `P_ev_total_kw` | kW | Total EV charging power |
| `P_bat_charge_kw` | kW | Battery charging power |
| `P_bat_disch_kw` | kW | Battery discharging power |
| `bat_soc` | 0–1 | Battery state of charge |
| `grid_import_kw` | kW | Power drawn from national grid |
| `grid_export_kw` | kW | Power exported to grid (reserved for future) |
| `solar_used_kw` | kW | Solar energy actually utilised |
| `solar_curtail_kw` | kW | Solar energy wasted (no demand or storage) |
| `n_ev_plugged` | count | EVs connected to chargers this step |

---

## Dashboard notes (communication + interpretation)

- The dashboard uses **short scenario keys (A–E)** on chart axes to prevent label overlap; the full scenario description is shown in **hover tooltips** and the **scenario lookup** table.
- KPI charts use **relative rank color coding**:
  - **Green** = best-performing third
  - **Blue** = middle third
  - **Red** = needs attention (relative)
- The dashboard also computes:
  - `grid_kwh_reduction = baseline_grid_kwh - E_grid_import_kwh`
  - `grid_kwh_reduction_pct = (baseline - smart) / baseline * 100`

---

## Adjusting the Simulation

### Change location
Edit `config/scenarios.py` → `LOCATIONS` dictionary.
Add your coordinates and pvlib will fetch the correct NASA POWER data.

### Change school load values
Edit `modules/school_load.py` → `_PROFILES` dictionary.
Values are average kW demand per hour of day for each period type.

### Change EV fleet composition
Edit a scenario's `ev_fleet` list in `config/scenarios.py`.
Each entry is a key from the `EV_TYPES` dictionary.

### Change PBS weights
Edit `config/scenarios.py` → `PBS_WEIGHTS`.
Default: w1=0.4 (SoC deficit), w2=0.4 (time urgency), w3=0.2 (user flag).

### Disable battery storage
Set `battery_kwh=0.0` in any scenario definition.

### Speed up the simulation
Set `TIMESTEP_MIN = 30` in `config/scenarios.py` (halves the number of steps).
Note: 30-minute resolution is less accurate for peak-hour scheduling.

---

## Offline / No-Internet Mode

If NASA POWER is unreachable:

1. Go to https://power.larc.nasa.gov/data-access-viewer/
2. Select your coordinates, Hourly temporal resolution
3. Parameters: `GHI`, `DNI`, `DHI`, `T2M`, `WS10M`
4. Download as CSV and rename to match:
   - `data/irradiance_nairobi.csv`
   - `data/irradiance_kisumu.csv`
   - `data/irradiance_nakuru.csv`
5. Set `USE_CACHED = True` in `config/scenarios.py`

---

## Reproducing the Paper Results

The results in the paper are illustrative benchmarks based on the simulation
model with default parameters. To closely reproduce them:

1. Use `seed=42` (default) in all runs.
2. Do **not** modify `PBS_WEIGHTS`, `EV_ARRIVE_SOC_MEAN`, or `KPLC_TARIFF`.
3. Use `SIM_YEAR = 2022` and `DATA_YEARS = (2013, 2022)` (defaults).
4. Use the default `TIMESTEP_MIN = 15`.

Minor numerical differences from the paper values are expected due to:
- Stochastic EV arrival SoC (seeded but weather-dependent)
- pvlib CEC database version differences
- NASA POWER API data updates

---

## Citation

If you use this code in your own research, please cite:

```
Alvin, M. O. (2026) Design and simulation of a smart solar EV charging
system for Kenyan schools [Python simulation]. Kisii University.
```

And the core library papers:

```
Holmgren et al. (2018). pvlib python. Journal of Open Source Software, 3(29).
Harris et al. (2020). Array programming with NumPy. Nature, 585, 357-362.
Virtanen et al. (2020). SciPy 1.0. Nature Methods, 17, 261-272.
McKinney, W. (2010). Data structures for statistical computing in Python. SciPy.
Hunter, J. D. (2007). Matplotlib. Computing in Science & Engineering, 9(3).
```

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError` | Dependencies not installed | `pip install -r requirements.txt` |
| NASA POWER timeout | Slow / no internet | Use cached CSVs (see Offline Mode above) |
| `Empty DataFrame` warning | SIM_YEAR not in fetched data | The code auto-falls back to the last available year |
| pvlib CEC module not found | SAM databases missing | Run: `python -c "import pvlib; pvlib.pvsystem.retrieve_sam('CECMod')"` |
| Figures not opening | Headless / server environment | Figures are saved to `plots/`; open them manually |
| Very slow simulation | Default 15-min resolution | Set `TIMESTEP_MIN = 30` in `config/scenarios.py` |
| Different numbers from paper | Stochastic variation | Use `--seed 42` (default); small differences are expected |
