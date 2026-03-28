"""
run_single_scenario.py
======================
Run and inspect a single scenario.

Usage:
    python run_single_scenario.py --scenario B
    python run_single_scenario.py --scenario C --seed 99
"""

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from simulation.runner import run_scenario
from plots.visualise   import (fig_daily_pv_profile, fig_ev_vs_solar,
                                fig_monthly_gir)
from modules.metrics   import compute_baseline_grid_import
from modules.school_load import build_load_profile
from modules.pv_model   import fetch_nasa_power
from config.scenarios   import (SCENARIOS, LOCATIONS, EV_TYPES,
                                 DATA_YEARS, DATA_DIR, SIM_YEAR)


def main():
    parser = argparse.ArgumentParser(
        description="Run a single Smart Solar EV Charging simulation scenario."
    )
    parser.add_argument(
        "--scenario", choices=["A", "B", "C", "D", "E"], default="B",
        help="Scenario key (default: B)"
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    args = parser.parse_args()

    results_df, metrics = run_scenario(args.scenario, seed=args.seed)

    print("\n── Performance Metrics ──────────────────────────────────────")
    for k, v in metrics.items():
        if k not in ("scenario_key", "scenario_label"):
            print(f"  {k:<35} {v}")

    # Compute baseline for GIR figure
    scen  = SCENARIOS[args.scenario]
    loc   = LOCATIONS[scen["location"]]
    cache = os.path.join(DATA_DIR, f"irradiance_{scen['location']}.csv")
    wx    = fetch_nasa_power(
        latitude=loc["latitude"], longitude=loc["longitude"],
        timezone=loc["timezone"],
        start_year=DATA_YEARS[0], end_year=DATA_YEARS[1],
        cache_path=cache,
    )
    sim_wx = wx[wx.index.year == SIM_YEAR]
    if sim_wx.empty:
        sim_wx = wx[wx.index.year == wx.index.year.max()]

    base  = build_load_profile(scen["school_type"], sim_wx.index)
    ev_kws = [EV_TYPES[k]["charger_kw"] for k in scen["ev_fleet"]]
    bl_kwh = compute_baseline_grid_import(base, ev_kws)

    print(f"\n── Generating scenario {args.scenario} figures ...")
    fig_daily_pv_profile(results_df, scenario_key=args.scenario)
    fig_ev_vs_solar(results_df, scenario_key=args.scenario)
    fig_monthly_gir(results_df, baseline_kwh_annual=bl_kwh,
                    scenario_key=args.scenario)
    print("Done.")


if __name__ == "__main__":
    main()
