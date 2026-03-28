"""
modules/ev_model.py
===================
Electric Vehicle fleet model.

Each EV object tracks:
  - battery capacity and charger rating
  - current SoC (state of charge, 0-1)
  - plug-in / plug-out times for each day
  - whether it has met the SoC target before departure

EV arrival SoC is drawn from a truncated normal distribution matching
the empirical parameters described in the paper:
  mean = 0.45, std = 0.15 
"""

import numpy as np
import pandas as pd
from config.scenarios import (
    EV_TYPES, EV_ARRIVE_SOC_MEAN, EV_ARRIVE_SOC_STD,
    EV_SOC_TARGET, TIMESTEP_MIN,
)

# School operating hours (EVs present on campus)
PLUG_IN_HOUR  = 7     # 07:00
PLUG_OUT_HOUR = 17    # 17:00 (day schools & day staff)

# Boarding school overnight EV (staff vehicle stays overnight)
OVERNIGHT_PLUG_IN  = 17
OVERNIGHT_PLUG_OUT = 7


class EV:
    """Single electric vehicle charger point."""

    def __init__(self, ev_type_key: str, ev_id: int, rng: np.random.Generator):
        spec = EV_TYPES[ev_type_key]
        self.ev_id       = ev_id
        self.label       = spec["label"]
        self.battery_kwh = spec["battery_kwh"]
        self.charger_kw  = spec["charger_kw"]
        self._rng        = rng

        # State
        self.soc           = self._random_arrive_soc()
        self.plugged_in    = False
        self.depart_steps  = 0       # timesteps until departure (set each morning)
        self.satisfied     = False   # reached SOC_TARGET before departure today
        self.user_flag     = 0       # urgent override (0 or 1)

        # Logging
        self.energy_received_kwh = 0.0
        self.satisfied_days      = 0
        self.total_days_plugged  = 0

    # ── SoC management ────────────────────────────────────────────────────────

    def _random_arrive_soc(self) -> float:
        soc = self._rng.normal(EV_ARRIVE_SOC_MEAN, EV_ARRIVE_SOC_STD)
        return float(np.clip(soc, 0.05, 0.90))

    def charge(self, power_kw: float):
        """Apply power_kw for one timestep; update SoC."""
        if not self.plugged_in or self.battery_kwh == 0:
            return
        delta_kwh = power_kw * (TIMESTEP_MIN / 60.0)
        new_soc   = self.soc + delta_kwh / self.battery_kwh
        self.soc  = min(new_soc, 1.0)
        self.energy_received_kwh += delta_kwh
        if self.soc >= EV_SOC_TARGET and not self.satisfied:
            self.satisfied = True

    def plug_in(self, depart_steps: int):
        """Called at the start of each school day for this EV."""
        self.soc             = self._random_arrive_soc()
        self.plugged_in      = True
        self.depart_steps    = depart_steps
        self.satisfied       = False
        self.user_flag       = 0
        self.total_days_plugged += 1

    def plug_out(self):
        """Called at departure; record satisfaction."""
        if self.satisfied:
            self.satisfied_days += 1
        self.plugged_in   = False
        self.depart_steps = 0

    def tick(self):
        """Advance depart_steps counter by one timestep."""
        if self.plugged_in and self.depart_steps > 0:
            self.depart_steps -= 1
            if self.depart_steps == 0:
                self.plug_out()

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def hours_to_depart(self) -> float:
        return max(0.25, self.depart_steps * (TIMESTEP_MIN / 60.0))

    @property
    def ecsr(self) -> float:
        """EV Charging Satisfaction Rate for this vehicle."""
        if self.total_days_plugged == 0:
            return 0.0
        return self.satisfied_days / self.total_days_plugged


class EVFleet:
    """
    Collection of EV objects representing the school's fleet.

    Manages daily plug-in / plug-out events based on school schedule.
    """

    def __init__(self, ev_type_keys: list[str], seed: int = 42):
        self._rng = np.random.default_rng(seed=seed)
        self.evs  = [EV(key, i, self._rng)
                     for i, key in enumerate(ev_type_keys)]
        self._prev_hour = -1

    def update(self, ts: pd.Timestamp):
        """
        Advance fleet state for one 15-minute timestep.
        Handles plug-in at 07:00 and plug-out at 17:00 each school day.
        """
        hour = ts.hour

        # Trigger events once per hour boundary
        if hour != self._prev_hour:
            if hour == PLUG_IN_HOUR and ts.dayofweek < 6:
                # Total steps until 17:00
                steps_to_depart = int((PLUG_OUT_HOUR - PLUG_IN_HOUR) * 60
                                      / TIMESTEP_MIN)
                for ev in self.evs:
                    if not ev.plugged_in:
                        ev.plug_in(depart_steps=steps_to_depart)

            elif hour == PLUG_OUT_HOUR:
                for ev in self.evs:
                    if ev.plugged_in:
                        ev.plug_out()

            self._prev_hour = hour

        # Advance departure counter for each EV
        for ev in self.evs:
            ev.tick()

    @property
    def plugged_in_evs(self) -> list[EV]:
        return [ev for ev in self.evs if ev.plugged_in]

    @property
    def soc_array(self) -> np.ndarray:
        """SoC values for all plugged-in EVs."""
        return np.array([ev.soc for ev in self.plugged_in_evs])

    @property
    def depart_steps_array(self) -> np.ndarray:
        return np.array([ev.depart_steps for ev in self.plugged_in_evs])

    @property
    def charger_kw_array(self) -> np.ndarray:
        return np.array([ev.charger_kw for ev in self.plugged_in_evs])

    @property
    def user_flag_array(self) -> np.ndarray:
        return np.array([ev.user_flag for ev in self.plugged_in_evs])

    def apply_power_allocation(self, power_alloc_kw: np.ndarray):
        """Push scheduler allocation into each plugged-in EV."""
        for ev, pwr in zip(self.plugged_in_evs, power_alloc_kw):
            ev.charge(pwr)

    @property
    def fleet_ecsr(self) -> float:
        """Overall fleet satisfaction rate."""
        total_days = sum(ev.total_days_plugged for ev in self.evs)
        sat_days   = sum(ev.satisfied_days for ev in self.evs)
        if total_days == 0:
            return 0.0
        return sat_days / total_days
