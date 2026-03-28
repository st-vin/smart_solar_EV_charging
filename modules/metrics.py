"""
modules/metrics.py
==================
Performance metric calculations for the Smart Solar EV Charging simulation.

Six metrics as defined in Table 3.4 of the paper:

  SEUR  – Solar Energy Utilisation Rate (%)
  ECSR  – EV Charging Satisfaction Rate (%)
  GIR   – Grid Import Reduction (%) vs baseline
  MCS   – Monthly Cost Savings (KSh)
  CER   – CO2 Emission Reduction (tCO2/month)
  SCR   – Solar Curtailment Rate (%)

Reference:
  Alvin, M. O. (2026). Design and Simulation of a Smart Solar EV
  Charging System for Kenyan Schools. Kisii University.
"""

import numpy as np
import pandas as pd
from config.scenarios import KPLC_TARIFF, GRID_EF, TIMESTEP_MIN

HOURS_PER_STEP = TIMESTEP_MIN / 60.0


def compute_metrics(results_df: pd.DataFrame,
                    fleet_ecsr: float,
                    baseline_grid_import_kwh: float) -> dict:
    """
    Compute all six performance metrics from the simulation results DataFrame.

    Parameters
    ----------
    results_df : pd.DataFrame
        Output from simulation/runner.py – one row per 15-min timestep.
    fleet_ecsr : float
        Fleet-level EV Charging Satisfaction Rate (from EVFleet.fleet_ecsr).
    baseline_grid_import_kwh : float
        Annual grid import (kWh) for the unmanaged baseline scenario.

    Returns
    -------
    dict with keys: SEUR, ECSR, GIR, MCS, CER, SCR, and supporting values.
    """
    df = results_df.copy()
    dt = HOURS_PER_STEP

    # Energy totals (kWh)
    E_pv_total    = (df["P_pv_kw"]         * dt).sum()
    E_solar_used  = (df["solar_used_kw"]    * dt).sum()
    E_curtailed   = (df["solar_curtail_kw"] * dt).sum()
    E_grid_import = (df["grid_import_kw"]   * dt).sum()

    # ── SEUR: Solar Energy Utilisation Rate ───────────────────────────────────
    SEUR = 100.0 * E_solar_used / E_pv_total if E_pv_total > 0 else 0.0

    # ── ECSR: EV Charging Satisfaction Rate ───────────────────────────────────
    ECSR = 100.0 * fleet_ecsr

    # ── GIR: Grid Import Reduction ────────────────────────────────────────────
    GIR = 100.0 * (1.0 - E_grid_import / baseline_grid_import_kwh) \
          if baseline_grid_import_kwh > 0 else 0.0

    # ── MCS: Monthly Cost Savings (KSh) ───────────────────────────────────────
    # Baseline cost: all demand (base + EV) from grid
    baseline_monthly_kwh  = baseline_grid_import_kwh / 12.0
    smart_monthly_kwh     = E_grid_import / 12.0
    MCS = (baseline_monthly_kwh - smart_monthly_kwh) * KPLC_TARIFF

    # ── CER: CO2 Emission Reduction (tCO2/month) ─────────────────────────────
    monthly_reduction_kwh = (baseline_monthly_kwh - smart_monthly_kwh)
    CER = monthly_reduction_kwh * GRID_EF / 1000.0  # kg -> tonnes

    # ── SCR: Solar Curtailment Rate ───────────────────────────────────────────
    SCR = 100.0 * E_curtailed / E_pv_total if E_pv_total > 0 else 0.0

    return {
        "SEUR":                   round(SEUR, 1),
        "ECSR":                   round(ECSR, 1),
        "GIR":                    round(GIR, 1),
        "MCS_ksh":                round(MCS, 0),
        "CER_tco2_per_month":     round(CER, 3),
        "SCR":                    round(SCR, 1),
        # Supporting annual values
        "E_pv_total_kwh":         round(E_pv_total, 0),
        "E_solar_used_kwh":       round(E_solar_used, 0),
        "E_curtailed_kwh":        round(E_curtailed, 0),
        "E_grid_import_kwh":      round(E_grid_import, 0),
        "baseline_grid_kwh":      round(baseline_grid_import_kwh, 0),
        "monthly_grid_smart_kwh": round(smart_monthly_kwh, 0),
        "annual_savings_ksh":     round(MCS * 12, 0),
    }


def compute_baseline_grid_import(school_load_kw:  pd.Series,
                                 ev_charger_kws:  list[float]) -> float:
    """
    Estimate annual grid import (kWh) for the conventional unmanaged baseline.

    Baseline: all EVs charge simultaneously at full rated power when plugged in
    (07:00-17:00 weekdays), and ALL demand is met from the grid (no solar).

    Parameters
    ----------
    school_load_kw : pd.Series
        15-minute school base load (kW) for the full simulation year.
    ev_charger_kws : list[float]
        Rated charger power (kW) for each EV in the fleet.

    Returns
    -------
    float – total annual grid import in kWh.
    """
    dt               = HOURS_PER_STEP
    total_ev_charger = sum(ev_charger_kws)   # kW when all EVs charge at once
    base_kwh         = (school_load_kw * dt).sum()

    # EVs plug in 07:00-17:00, weekdays only (10 hours / day)
    ev_days   = sum(1 for ts in school_load_kw.index
                    if ts.hour == 7 and ts.dayofweek < 5)
    ev_kwh    = total_ev_charger * 10.0 * ev_days    # 10 hours per plug-in day

    return base_kwh + ev_kwh


def monthly_summary(results_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate simulation results to monthly totals for plotting.

    Returns a DataFrame indexed by month (1-12) with kWh totals.
    """
    df     = results_df.copy()
    dt     = HOURS_PER_STEP
    energy = df[["P_pv_kw", "solar_used_kw", "solar_curtail_kw",
                 "grid_import_kw", "P_ev_total_kw", "P_base_kw"]].mul(dt)
    energy.columns = ["E_pv", "E_solar_used", "E_curtailed",
                      "E_grid_import", "E_ev", "E_base"]
    energy.index = pd.to_datetime(df["timestamp"])
    monthly = energy.resample("ME").sum()
    monthly["SEUR_monthly"] = 100.0 * monthly["E_solar_used"] / monthly["E_pv"].clip(lower=1)
    monthly["GIR_monthly"]  = 100.0 * (1 - monthly["E_grid_import"]
                                         / monthly["E_grid_import"].max().clip(lower=1))
    return monthly
