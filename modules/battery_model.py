"""
modules/battery_model.py
========================
LiFePO4 battery energy storage model.

Implements a simplified coulomb-counting SoC model with:
  - configurable capacity and charge/discharge efficiency
  - SoC limits (min 20%, max 95%)
  - Island Mode SoC floor (40%)
  - Maximum C-rate limiting

Reference:
  Kvasha, A. et al. (2006). A comparative study of lithium- and sodium-based
  electrolytes for use in polyaniline supercapacitors.
  Journal of Power Sources, 159(1), 545-551.
"""

from config.scenarios import (
    BAT_SOC_MIN, BAT_SOC_MAX, BAT_SOC_ISLAND_MIN,
    BAT_ROUNDTRIP_EFF, BAT_MAX_C_RATE, TIMESTEP_MIN,
)


class BatteryStorage:
    """
    LiFePO4 battery pack with BMS logic.

    Parameters
    ----------
    capacity_kwh : float
        Usable battery capacity in kWh (0 disables storage).
    initial_soc : float
        Starting SoC as a fraction (default 0.50).
    """

    def __init__(self, capacity_kwh: float, initial_soc: float = 0.50):
        self.capacity_kwh = capacity_kwh
        self.soc          = initial_soc if capacity_kwh > 0 else 0.0
        self.has_storage  = capacity_kwh > 0

        # Derived limits
        self._max_rate_kw   = capacity_kwh * BAT_MAX_C_RATE  # kW
        self._charge_eff    = BAT_ROUNDTRIP_EFF ** 0.5        # one-way efficiency
        self._discharge_eff = BAT_ROUNDTRIP_EFF ** 0.5

        # Logging
        self.energy_charged_kwh    = 0.0
        self.energy_discharged_kwh = 0.0

    # ── Queries ───────────────────────────────────────────────────────────────

    @property
    def max_charge_power_kw(self) -> float:
        """Maximum power the battery can accept right now (kW)."""
        if not self.has_storage:
            return 0.0
        headroom = (BAT_SOC_MAX - self.soc) * self.capacity_kwh  # kWh available
        max_by_headroom = headroom / (TIMESTEP_MIN / 60.0)
        return min(self._max_rate_kw, max_by_headroom)

    def max_discharge_power_kw(self, island_mode: bool = False) -> float:
        """Maximum power the battery can supply right now (kW)."""
        if not self.has_storage:
            return 0.0
        soc_floor = BAT_SOC_ISLAND_MIN if island_mode else BAT_SOC_MIN
        available = (self.soc - soc_floor) * self.capacity_kwh  # kWh available
        if available <= 0:
            return 0.0
        max_by_charge = available / (TIMESTEP_MIN / 60.0)
        return min(self._max_rate_kw, max_by_charge)

    def can_charge_evs_island(self) -> bool:
        """Return True if battery SoC is above island EV charging floor."""
        return self.has_storage and self.soc > BAT_SOC_ISLAND_MIN

    # ── State updates ─────────────────────────────────────────────────────────

    def charge(self, power_kw: float) -> float:
        """
        Charge battery at power_kw for one timestep.
        Returns actual power consumed (kW), accounting for efficiency and limits.
        """
        if not self.has_storage or power_kw <= 0:
            return 0.0
        power_kw = min(power_kw, self.max_charge_power_kw)
        energy_in = power_kw * (TIMESTEP_MIN / 60.0) * self._charge_eff
        self.soc  = min(BAT_SOC_MAX, self.soc + energy_in / self.capacity_kwh)
        self.energy_charged_kwh += energy_in
        return power_kw

    def discharge(self, power_kw: float,
                  island_mode: bool = False) -> float:
        """
        Discharge battery at power_kw for one timestep.
        Returns actual power delivered (kW).
        """
        if not self.has_storage or power_kw <= 0:
            return 0.0
        max_disch = self.max_discharge_power_kw(island_mode)
        power_kw  = min(power_kw, max_disch)
        energy_out = power_kw * (TIMESTEP_MIN / 60.0) / self._discharge_eff
        soc_floor  = BAT_SOC_ISLAND_MIN if island_mode else BAT_SOC_MIN
        self.soc   = max(soc_floor, self.soc - energy_out / self.capacity_kwh)
        self.energy_discharged_kwh += energy_out
        return power_kw
