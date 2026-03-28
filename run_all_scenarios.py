"""
run_all_scenarios.py
====================
Main entry point: runs all five scenarios sequentially, prints the
performance metrics summary table, and generates all figures.

Usage:
    python run_all_scenarios.py
"""

import os
import sys

# Ensure project root is on the path so all modules resolve correctly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from config.scenarios import SCENARIOS, EV_TYPES
from simulation.runner import run_scenario
from modules.metrics    import compute_baseline_grid_import
from modules.school_load import build_load_profile
from modules.pv_model   import fetch_nasa_power
from config.scenarios   import LOCATIONS, DATA_YEARS, DATA_DIR, SIM_YEAR
from plots.visualise    import generate_all_figures


def main():
    all_metrics      = []
    scenario_results = {}
    baseline_kwh_map = {}

    for key in SCENARIOS:
        results_df, metrics = run_scenario(key)
        all_metrics.append(metrics)
        scenario_results[key] = results_df

        # Compute baseline grid import for this scenario (for figure 3)
        scen     = SCENARIOS[key]
        loc      = LOCATIONS[scen["location"]]
        cache    = os.path.join(DATA_DIR, f"irradiance_{scen['location']}.csv")
        weather  = fetch_nasa_power(
            latitude=loc["latitude"], longitude=loc["longitude"],
            timezone=loc["timezone"],
            start_year=DATA_YEARS[0], end_year=DATA_YEARS[1],
            cache_path=cache,
        )
        sim_wx = weather[weather.index.year == SIM_YEAR]
        if sim_wx.empty:
            sim_wx = weather[weather.index.year == weather.index.year.max()]

        base_load = build_load_profile(scen["school_type"], sim_wx.index)
        ev_kws    = [EV_TYPES[k]["charger_kw"] for k in scen["ev_fleet"]]
        baseline_kwh_map[key] = compute_baseline_grid_import(base_load, ev_kws)

    # ── Print summary table ────────────────────────────────────────────────────
    print("\n")
    print("=" * 75)
    print("  PERFORMANCE METRICS SUMMARY")
    print("=" * 75)
    header = f"{'Scenario':<10} {'SEUR%':>7} {'ECSR%':>7} {'GIR%':>7} "  \
             f"{'MCS (KSh)':>12} {'CER(t/mo)':>11} {'SCR%':>6}"
    print(header)
    print("-" * 75)
    for m in all_metrics:
        print(
            f"{m['scenario_key']:<10}"
            f"{m['SEUR']:>7.1f}"
            f"{m['ECSR']:>7.1f}"
            f"{m['GIR']:>7.1f}"
            f"{m['MCS_ksh']:>12,.0f}"
            f"{m['CER_tco2_per_month']:>11.3f}"
            f"{m['SCR']:>6.1f}"
        )
    print("=" * 75)

    # Targets from paper (Table 3.4)
    print("\n  Targets: SEUR>75% | ECSR>90% | GIR>50% | MCS>10,000 | "
          "CER>0.5 | SCR<20%")

    # ── Check hypothesis ──────────────────────────────────────────────────────
    avg_seur = sum(m["SEUR"] for m in all_metrics) / len(all_metrics)
    avg_gir  = sum(m["GIR"]  for m in all_metrics) / len(all_metrics)
    print(f"\n  Average SEUR: {avg_seur:.1f}% (baseline ~51%) "
          f"=> improvement {avg_seur-51:.1f}pp (target >=25pp)")
    print(f"  Average GIR:  {avg_gir:.1f}%  => cost reduction ~{avg_gir:.0f}% "
          f"(target >=50%)")

    # ── Generate figures ───────────────────────────────────────────────────────
    generate_all_figures(scenario_results, all_metrics, baseline_kwh_map)

    # ── Save consolidated metrics CSV ─────────────────────────────────────────
    metrics_df = pd.DataFrame(all_metrics)
    metrics_df.to_csv("results/metrics_summary.csv", index=False)
    print("\n  Metrics summary saved to results/metrics_summary.csv")
    print("\nDone.")


if __name__ == "__main__":
    main()
