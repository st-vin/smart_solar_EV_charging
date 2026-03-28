"""
modules/pbs_scheduler.py
========================
Priority-Based Scheduling (PBS) algorithm.

The algorithm runs every 15 minutes inside the SEMU and allocates
available solar power to plugged-in EVs in three stages:

  Stage 1 – Power Budget:
      P_avail = P_pv + P_bat_disch - P_base - P_reserve

  Stage 2 – Priority Score per EV:
      PS_i = w1*(1 - SoC_i) + w2*(1/T_dep_i) + w3*UF_i
      Proactive boost applied if solar forecast predicts >30% drop.

  Stage 3 – Power Allocation:
      Iterate EVs in descending PS order; allocate up to rated charger power.
      Remaining budget goes to battery charging.

Reference:
  Sortomme, E., & El-Sharkawi, M. A. (2012). Optimal scheduling of
  vehicle-to-grid energy and ancillary services.
  IEEE Transactions on Smart Grid, 3(1), 351-359.
"""

import numpy as np
from config.scenarios import (
    PBS_WEIGHTS, CHARGER_MIN_FRAC,
    FORECAST_DROP_THRESH, EV_SOC_TARGET, TIMESTEP_MIN,
)


def pbs_scheduler(
    P_pv:        float,
    P_bat_disch: float,
    P_base:      float,
    P_reserve:   float,
    soc_ev:      np.ndarray,
    charger_kw:  np.ndarray,
    depart_steps: np.ndarray,
    user_flag:   np.ndarray,
    bat_charge_max: float,
    P_pv_now:    float,
    P_pv_forecast: float,
) -> tuple[np.ndarray, float]:
    """
    Compute EV power allocation and battery charge command for one timestep.

    Parameters
    ----------
    P_pv          : float  – solar PV output (kW)
    P_bat_disch   : float  – max battery discharge available (kW)
    P_base        : float  – school base load (kW)
    P_reserve     : float  – SEMU reserve margin (kW)
    soc_ev        : ndarray – current SoC for each plugged-in EV (0-1)
    charger_kw    : ndarray – rated charger power per EV (kW)
    depart_steps  : ndarray – timesteps until departure per EV
    user_flag     : ndarray – binary urgency override per EV (0 or 1)
    bat_charge_max: float  – max power battery can accept (kW)
    P_pv_now      : float  – same as P_pv (used for forecast comparison)
    P_pv_forecast : float  – 60-min-ahead forecast (kW)

    Returns
    -------
    alloc_kw   : ndarray  – power allocated to each EV (kW)
    bat_charge : float    – power to send to battery (kW)
    """
    n_ev = len(soc_ev)
    alloc_kw = np.zeros(n_ev)

    # ── Stage 1: Power Budget ─────────────────────────────────────────────────
    P_avail = max(0.0, P_pv + P_bat_disch - P_base - P_reserve)

    if n_ev == 0 or P_avail < 0.01:
        # No EVs or no power; charge battery if any surplus
        bat_charge = min(bat_charge_max, max(0.0, P_pv - P_base - P_reserve))
        return alloc_kw, max(0.0, bat_charge)

    # ── Stage 2: Priority Scores ──────────────────────────────────────────────
    w1, w2, w3 = PBS_WEIGHTS["w1"], PBS_WEIGHTS["w2"], PBS_WEIGHTS["w3"]

    # Convert depart_steps to hours (avoid division by zero)
    hours_to_dep = np.maximum(depart_steps * (TIMESTEP_MIN / 60.0), 0.25)

    soc_deficit  = 1.0 - soc_ev                      # higher = needs more charge
    time_urgency = 1.0 / hours_to_dep                 # higher = less time left

    # Proactive boost: if forecast shows >THRESH drop, boost weight on urgency
    forecast_ratio = P_pv_forecast / (P_pv_now + 1e-6)
    if forecast_ratio < (1.0 - FORECAST_DROP_THRESH) and P_pv_now > 0.5:
        # Increase urgency weight temporarily
        w2_eff = min(w1 + w2, w2 * 1.4)  # boost but keep w1+w2 <= 0.8
        w1_eff = (w1 + w2) - w2_eff
    else:
        w1_eff, w2_eff = w1, w2

    # Mask EVs already at target SoC
    needs_charge = soc_ev < EV_SOC_TARGET

    PS = w1_eff * soc_deficit + w2_eff * time_urgency + w3 * user_flag
    PS = PS * needs_charge   # zero-out EVs that don't need charging

    rank_idx = np.argsort(PS)[::-1]  # highest priority first

    # ── Stage 3: Power Allocation ─────────────────────────────────────────────
    P_remaining = P_avail

    for i in rank_idx:
        if not needs_charge[i]:
            continue
        min_power = charger_kw[i] * CHARGER_MIN_FRAC
        if P_remaining < min_power:
            break
        allocated     = min(charger_kw[i], P_remaining)
        alloc_kw[i]   = allocated
        P_remaining  -= allocated

    # Surplus to battery
    bat_charge = min(bat_charge_max, P_remaining)

    return alloc_kw, max(0.0, bat_charge)
