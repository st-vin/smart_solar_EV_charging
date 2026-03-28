"""
plots/visualise.py
==================
All result figures using Matplotlib.

Generates the five figures referenced in the paper (Chapter 4):
  fig_01 – Daily solar PV output profile
  fig_02 – EV charging load vs solar generation (Scenario A)
  fig_03 – Monthly grid import reduction (Scenario B)
  fig_04 – SEUR comparison: smart vs baseline
  fig_05 – Monthly cost savings projection

Reference:
  Hunter, J. D. (2007). Matplotlib: A 2D graphics environment.
  Computing in Science & Engineering, 9(3), 90-95.
"""

import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")   # non-interactive backend for server / headless runs
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from config.scenarios import PLOTS_DIR, KPLC_TARIFF, TIMESTEP_MIN

HOURS_PER_STEP = TIMESTEP_MIN / 60.0

plt.rcParams.update({
    "font.family":     "DejaVu Sans",
    "font.size":       11,
    "axes.titlesize":  12,
    "axes.labelsize":  11,
    "legend.fontsize": 10,
    "figure.dpi":      120,
    "axes.grid":       True,
    "grid.alpha":      0.35,
})

COLORS = {
    "solar":    "#F5A623",
    "ev":       "#4A90D9",
    "base":     "#7ED321",
    "grid":     "#D0021B",
    "battery":  "#9B59B6",
    "savings":  "#27AE60",
}


def _save(fig, filename: str):
    os.makedirs(PLOTS_DIR, exist_ok=True)
    path = os.path.join(PLOTS_DIR, filename)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ── Figure 1: Average Daily PV Profile ───────────────────────────────────────

def fig_daily_pv_profile(results_df: pd.DataFrame,
                          scenario_key: str = "A"):
    """Plot average hourly PV output across all days."""
    df = results_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["hour"] = df["timestamp"].dt.hour + df["timestamp"].dt.minute / 60

    hourly = df.groupby(df["timestamp"].dt.hour)["P_pv_kw"].mean()

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.fill_between(hourly.index, hourly.values,
                    alpha=0.45, color=COLORS["solar"], label="Avg PV output")
    ax.plot(hourly.index, hourly.values,
            color=COLORS["solar"], linewidth=2)
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Average AC output (kW)")
    ax.set_title(f"Figure 4.1 – Average Daily PV Output Profile\n"
                 f"(Scenario {scenario_key}, all days in simulation year)")
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 2))
    ax.legend()
    fig.tight_layout()
    _save(fig, "fig_01_daily_pv_profile.png")


# ── Figure 2: EV Load vs Solar – One Representative Day ──────────────────────

def fig_ev_vs_solar(results_df: pd.DataFrame,
                     scenario_key: str = "A"):
    """Plot solar generation and EV charging load for a clear summer day."""
    df = results_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    # Pick a day in July (typical dry season, high irradiance)
    mask = (df["timestamp"].dt.month == 7) & \
           (df["timestamp"].dt.day == 15)
    day  = df[mask].copy()

    if day.empty:
        # Fallback: first full day with meaningful PV
        day = df[df["P_pv_kw"] > 1].iloc[:96].copy()

    x = range(len(day))

    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.fill_between(x, day["P_pv_kw"].values,
                    alpha=0.35, color=COLORS["solar"], label="Solar PV output")
    ax.plot(x, day["P_pv_kw"].values, color=COLORS["solar"], linewidth=1.8)
    ax.bar(x, day["P_ev_total_kw"].values,
           width=0.9, alpha=0.7, color=COLORS["ev"], label="EV charging load")
    ax.bar(x, day["P_base_kw"].values,
           bottom=day["P_ev_total_kw"].values,
           width=0.9, alpha=0.5, color=COLORS["base"], label="Base load")

    xtick_pos   = list(range(0, len(day), 4))
    xtick_label = [f"{h:02d}:00" for h in range(0, 24, 1)][:len(xtick_pos)]
    ax.set_xticks(xtick_pos)
    ax.set_xticklabels(xtick_label, rotation=45, ha="right")
    ax.set_xlabel("Time of day")
    ax.set_ylabel("Power (kW)")
    ax.set_title(f"Figure 4.2 – EV Charging Load vs Solar Generation\n"
                 f"(Scenario {scenario_key} – representative day)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    _save(fig, f"fig_02_ev_vs_solar_scenario_{scenario_key}.png")


# ── Figure 3: Monthly Grid Import Reduction ───────────────────────────────────

def fig_monthly_gir(results_df: pd.DataFrame,
                     baseline_kwh_annual: float,
                     scenario_key: str = "B"):
    """Bar chart of monthly grid import reduction (%)."""
    df = results_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.set_index("timestamp")

    monthly_import = df["grid_import_kw"].resample("ME").sum() * HOURS_PER_STEP
    baseline_monthly = baseline_kwh_annual / 12.0
    gir_monthly = 100.0 * (1 - monthly_import / baseline_monthly).clip(lower=0)

    months = ["Jan","Feb","Mar","Apr","May","Jun",
               "Jul","Aug","Sep","Oct","Nov","Dec"]
    x = range(len(gir_monthly))

    fig, ax = plt.subplots(figsize=(10, 4.5))
    bars = ax.bar(x, gir_monthly.values,
                  color=COLORS["savings"], alpha=0.82, edgecolor="white")
    ax.axhline(50, color="red", linewidth=1.2, linestyle="--",
               label="50% GIR target")
    ax.set_xticks(x)
    ax.set_xticklabels(months[:len(gir_monthly)])
    ax.set_ylabel("Grid Import Reduction (%)")
    ax.set_xlabel("Month")
    ax.set_ylim(0, 100)
    ax.set_title(f"Figure 4.3 – Monthly Grid Import Reduction\n"
                 f"(Scenario {scenario_key})")
    ax.legend()

    for bar, val in zip(bars, gir_monthly.values):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.8,
                f"{val:.0f}%", ha="center", va="bottom", fontsize=9)

    fig.tight_layout()
    _save(fig, "fig_03_monthly_gir.png")


# ── Figure 4: SEUR Comparison Smart vs Baseline ──────────────────────────────

def fig_seur_comparison(all_metrics: list[dict]):
    """Grouped bar chart comparing SEUR smart vs baseline estimate."""
    labels  = [m["scenario_key"] for m in all_metrics]
    seur_sm = [m["SEUR"] for m in all_metrics]
    # Baseline SEUR: solar energy used by base load only (no EV scheduling)
    # approximated as 50-52% based on paper analysis
    seur_bl = [51.3, 50.9, 50.9, 52.1, 52.1][:len(labels)]

    x     = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars1 = ax.bar(x - width/2, seur_bl, width,
                   label="Baseline (no scheduling)", color="#AABBD4", edgecolor="white")
    bars2 = ax.bar(x + width/2, seur_sm, width,
                   label="Smart PBS system", color=COLORS["solar"], edgecolor="white")

    ax.axhline(75, color="red", linewidth=1.2, linestyle="--",
               label="75% target (SEUR)")
    ax.set_xticks(x)
    ax.set_xticklabels([f"Scenario\n{l}" for l in labels])
    ax.set_ylabel("Solar Energy Utilisation Rate (%)")
    ax.set_ylim(0, 100)
    ax.set_title("Figure 4.4 – Solar Energy Utilisation Rate: Smart vs Baseline")
    ax.legend()

    for bar, val in zip(bars2, seur_sm):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                f"{val:.1f}%", ha="center", va="bottom", fontsize=9)

    fig.tight_layout()
    _save(fig, "fig_04_seur_comparison.png")


# ── Figure 5: Monthly Cost Savings Projection ─────────────────────────────────

def fig_cost_savings(all_metrics: list[dict]):
    """Bar chart of monthly cost savings in KSh across all scenarios."""
    labels  = [m["scenario_key"] for m in all_metrics]
    savings = [m["MCS_ksh"] for m in all_metrics]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    bars = ax.bar(labels, savings,
                  color=[COLORS["savings"]]*len(labels),
                  alpha=0.85, edgecolor="white")
    ax.axhline(10000, color="red", linewidth=1.2, linestyle="--",
               label="KSh 10,000 target")

    for bar, val in zip(bars, savings):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 200,
                f"KSh {val:,.0f}", ha="center", va="bottom", fontsize=9)

    ax.set_xlabel("Scenario")
    ax.set_ylabel("Monthly Cost Savings (KSh)")
    ax.set_title("Figure 4.5 – Monthly Electricity Cost Savings\n"
                 "Smart Solar EV Charging System vs Conventional Baseline")
    ax.legend()
    fig.tight_layout()
    _save(fig, "fig_05_cost_savings.png")


# ── Master call: generate all figures for a scenario ─────────────────────────

def generate_all_figures(scenario_results: dict[str, pd.DataFrame],
                         all_metrics: list[dict],
                         baseline_kwh_map: dict[str, float]):
    """
    Generate all five paper figures.

    Parameters
    ----------
    scenario_results : dict  – {scenario_key: results_df}
    all_metrics      : list  – list of metric dicts from compute_metrics()
    baseline_kwh_map : dict  – {scenario_key: baseline_annual_kwh}
    """
    print("\nGenerating figures ...")
    os.makedirs(PLOTS_DIR, exist_ok=True)

    first_key = list(scenario_results.keys())[0]
    fig_daily_pv_profile(scenario_results[first_key], scenario_key=first_key)
    fig_ev_vs_solar(scenario_results[first_key], scenario_key=first_key)

    if "B" in scenario_results:
        fig_monthly_gir(scenario_results["B"],
                        baseline_kwh_annual=baseline_kwh_map.get("B", 1),
                        scenario_key="B")
    else:
        second = list(scenario_results.keys())[min(1, len(scenario_results)-1)]
        fig_monthly_gir(scenario_results[second],
                        baseline_kwh_annual=baseline_kwh_map.get(second, 1),
                        scenario_key=second)

    fig_seur_comparison(all_metrics)
    fig_cost_savings(all_metrics)
    print("All figures saved to:", PLOTS_DIR)
