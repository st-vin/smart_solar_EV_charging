"""
simulation/runner.py
====================
Main simulation time-stepping engine.

For a given scenario this module:
  1. Fetches / loads NASA POWER irradiance data via pvlib.
  2. Builds the PV ModelChain and computes the full-year AC output.
  3. Builds the school load profile (15-min time-series).
  4. Instantiates the EV fleet, battery, and SEMU.
  5. Runs the 15-min timestep loop for the entire simulation year.
  6. Collects results into a pandas DataFrame and saves a CSV.
  7. Computes and returns performance metrics.

Reference:
  Law, J. D. (2018). Simulation modeling and analysis (5th ed.).
  McGraw-Hill Education.
"""

import os
import numpy as np
import pandas as pd
from tqdm import tqdm

from config.scenarios import (
    SCENARIOS, LOCATIONS, EV_TYPES,
    DATA_DIR, RESULTS_DIR, TIMESTEP_MIN,
    DATA_YEARS, USE_CACHED, SIM_YEAR,
)
from modules.pv_model      import fetch_nasa_power, build_pv_system, \
                                   compute_pv_output, build_solar_forecast
from modules.school_load   import build_load_profile
from modules.ev_model      import EVFleet
from modules.battery_model import BatteryStorage
from modules.semu          import SEMU
from modules.metrics       import compute_metrics, compute_baseline_grid_import


def run_scenario(scenario_key: str, seed: int = 42) -> tuple[pd.DataFrame, dict]:
    """
    Run the full-year simulation for one scenario.

    Parameters
    ----------
    scenario_key : str
        One of "A", "B", "C", "D", "E".
    seed : int
        Random seed for reproducibility.

    Returns
    -------
    results_df : pd.DataFrame  – timestep-level logged data
    metrics    : dict          – six performance metrics + supporting values
    """
    scenario = SCENARIOS[scenario_key]
    loc_key  = scenario["location"]
    loc      = LOCATIONS[loc_key]

    print(f"\n{'='*60}")
    print(f"  Running {scenario['label']}")
    print(f"{'='*60}")

    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)

    # ── 1. Solar irradiance data ───────────────────────────────────────────────
    cache_file = os.path.join(DATA_DIR, f"irradiance_{loc_key}.csv")
    weather_15min = fetch_nasa_power(
        latitude   = loc["latitude"],
        longitude  = loc["longitude"],
        timezone   = loc["timezone"],
        start_year = DATA_YEARS[0],
        end_year   = DATA_YEARS[1],
        cache_path = cache_file if USE_CACHED or True else None,
    )

    # Restrict to simulation year
    sim_weather = weather_15min[
        weather_15min.index.year == SIM_YEAR
    ].copy()

    if sim_weather.empty:
        # If SIM_YEAR not in data range, use last available year
        last_yr = weather_15min.index.year.max()
        print(f"  Warning: SIM_YEAR {SIM_YEAR} not in data; using {last_yr}")
        sim_weather = weather_15min[weather_15min.index.year == last_yr].copy()

    # ── 2. PV system & output ──────────────────────────────────────────────────
    print("  Building PV system and computing output ...", flush=True)
    mc, _ = build_pv_system(
        pv_capacity_kwp = scenario["pv_capacity_kwp"],
        latitude        = loc["latitude"],
        longitude       = loc["longitude"],
        altitude        = loc["altitude"],
        timezone        = loc["timezone"],
    )
    pv_kw    = compute_pv_output(mc, sim_weather)
    fcast_kw = build_solar_forecast(pv_kw)

    # ── 3. School load profile ─────────────────────────────────────────────────
    print("  Building school load profile ...", flush=True)
    base_load_kw = build_load_profile(scenario["school_type"], pv_kw.index)

    # ── 4. Instantiate subsystems ─────────────────────────────────────────────
    rng     = np.random.default_rng(seed=seed)
    fleet   = EVFleet(scenario["ev_fleet"], seed=seed)
    battery = BatteryStorage(scenario["battery_kwh"])
    semu    = SEMU(scenario, battery, fleet, rng)

    # ── 5. Simulation loop ────────────────────────────────────────────────────
    print("  Running time-step loop ...", flush=True)
    rows = []
    timestamps = pv_kw.index.tolist()

    for ts in tqdm(timestamps, desc=f"  Scenario {scenario_key}",
                   unit="steps", ncols=70):
        # Advance fleet state (plug-in / plug-out events)
        fleet.update(ts)

        P_pv   = float(pv_kw.get(ts, 0.0))
        P_fore = float(fcast_kw.get(ts, 0.0))
        P_base = float(base_load_kw.get(ts, 5.0))

        row = semu.step(ts=ts,
                        P_pv=P_pv,
                        P_pv_forecast=P_fore,
                        P_base=P_base)
        rows.append(row)

    results_df = pd.DataFrame(rows)

    # ── 6. Save results CSV ───────────────────────────────────────────────────
    out_path = os.path.join(RESULTS_DIR, f"scenario_{scenario_key}_results.csv")
    results_df.to_csv(out_path, index=False)
    print(f"  Results saved to {out_path}")

    # ── 7. Performance metrics ────────────────────────────────────────────────
    ev_charger_kws = [EV_TYPES[k]["charger_kw"] for k in scenario["ev_fleet"]]
    baseline_kwh   = compute_baseline_grid_import(base_load_kw, ev_charger_kws)

    metrics = compute_metrics(
        results_df              = results_df,
        fleet_ecsr              = fleet.fleet_ecsr,
        baseline_grid_import_kwh= baseline_kwh,
    )
    metrics["scenario_key"]   = scenario_key
    metrics["scenario_label"] = scenario["label"]

    return results_df, metrics
