"""
modules/semu.py
===============
Smart Energy Management Unit (SEMU).

Orchestrates all subsystem interactions at each 15-minute timestep:
  1. Determines grid availability (stochastic Bernoulli draw).
  2. Chooses operating mode: Normal or Island.
  3. Calls the PBS scheduler with the appropriate power budget.
  4. Dispatches battery charge / discharge commands.
  5. Computes grid import / export at the timestep.
  6. Returns a row of logged state variables.
"""

import numpy as np
import pandas as pd

from modules.pbs_scheduler  import pbs_scheduler
from modules.battery_model  import BatteryStorage
from modules.ev_model        import EVFleet


class SEMU:
    """
    Smart Energy Management Unit.

    Parameters
    ----------
    scenario : dict
        Scenario config dictionary from config/scenarios.SCENARIOS.
    battery : BatteryStorage
    fleet   : EVFleet
    rng     : np.random.Generator
    """

    def __init__(self, scenario: dict,
                 battery: BatteryStorage,
                 fleet: EVFleet,
                 rng: np.random.Generator):
        self._scenario  = scenario
        self._battery   = battery
        self._fleet     = fleet
        self._rng       = rng
        self._grid_avail_prob = scenario["grid_availability"]

        # Reserve margins
        self._reserve_normal = scenario["pbs_reserve_kw"]
        self._reserve_island = scenario["island_reserve_kw"]

    def step(self,
             ts:            pd.Timestamp,
             P_pv:          float,
             P_pv_forecast: float,
             P_base:        float) -> dict:
        """
        Execute one 15-minute SEMU control cycle.

        Parameters
        ----------
        ts            : current simulation timestamp
        P_pv          : solar PV output (kW)
        P_pv_forecast : 60-min-ahead solar forecast (kW)
        P_base        : school base load (kW)

        Returns
        -------
        dict of logged state variables for this timestep.
        """
        # ── Grid availability (stochastic) ────────────────────────────────────
        grid_up    = self._rng.random() < self._grid_avail_prob
        island     = not grid_up
        P_reserve  = self._reserve_island if island else self._reserve_normal

        # ── Battery discharge budget ───────────────────────────────────────────
        P_bat_disch = self._battery.max_discharge_power_kw(island_mode=island)

        # ── Island Mode: restrict EV charging if battery SoC too low ──────────
        fleet_plugged = self._fleet.plugged_in_evs
        if island and not self._battery.can_charge_evs_island():
            # No EV charging in deep island mode
            ev_soc       = np.array([])
            ev_charger   = np.array([])
            ev_dep_steps = np.array([])
            ev_uf        = np.array([])
        else:
            ev_soc       = self._fleet.soc_array
            ev_charger   = self._fleet.charger_kw_array
            ev_dep_steps = self._fleet.depart_steps_array
            ev_uf        = self._fleet.user_flag_array

        # ── PBS Scheduler ─────────────────────────────────────────────────────
        alloc_kw, P_bat_charge_cmd = pbs_scheduler(
            P_pv          = P_pv,
            P_bat_disch   = P_bat_disch,
            P_base        = P_base,
            P_reserve     = P_reserve,
            soc_ev        = ev_soc,
            charger_kw    = ev_charger,
            depart_steps  = ev_dep_steps,
            user_flag     = ev_uf,
            bat_charge_max= self._battery.max_charge_power_kw,
            P_pv_now      = P_pv,
            P_pv_forecast = P_pv_forecast,
        )

        P_ev_total = float(alloc_kw.sum())

        # ── Apply decisions ───────────────────────────────────────────────────
        # 1. Push EV charging power
        if len(alloc_kw) > 0:
            self._fleet.apply_power_allocation(alloc_kw)

        # 2. Charge or discharge battery
        if P_bat_charge_cmd > 0:
            actual_charge = self._battery.charge(P_bat_charge_cmd)
            actual_disch  = 0.0
        else:
            actual_charge = 0.0
            actual_disch  = 0.0

        # If net demand exceeds PV, discharge battery to cover
        net_demand = P_base + P_ev_total - P_pv
        if net_demand > 0 and P_bat_disch > 0:
            actual_disch = self._battery.discharge(net_demand, island_mode=island)

        # ── Grid interaction ──────────────────────────────────────────────────
        total_supply  = P_pv + actual_disch
        total_demand  = P_base + P_ev_total + actual_charge
        grid_import   = 0.0
        grid_export   = 0.0

        if grid_up:
            deficit = total_demand - total_supply
            if deficit > 0:
                grid_import = deficit
            else:
                surplus = total_supply - total_demand
                # Curtail rather than export (school has no feed-in agreement)
                grid_export = 0.0

        # Solar energy directly used (base + EV + battery charge) vs generated
        solar_used  = min(P_pv, P_base + P_ev_total + actual_charge)
        solar_curtail = max(0.0, P_pv - total_demand - grid_export)

        return {
            "timestamp":      ts,
            "grid_up":        int(grid_up),
            "island_mode":    int(island),
            "P_pv_kw":        P_pv,
            "P_pv_forecast":  P_pv_forecast,
            "P_base_kw":      P_base,
            "P_ev_total_kw":  P_ev_total,
            "P_bat_charge_kw": actual_charge,
            "P_bat_disch_kw": actual_disch,
            "bat_soc":        self._battery.soc,
            "grid_import_kw": grid_import,
            "grid_export_kw": grid_export,
            "solar_used_kw":  solar_used,
            "solar_curtail_kw": solar_curtail,
            "n_ev_plugged":   len(fleet_plugged),
        }
