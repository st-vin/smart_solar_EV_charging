"""
config/scenarios.py
===================
All five scenario definitions, location data, EV catalogue, and global
simulation constants used throughout the Smart Solar EV Charging simulation.

Source: Alvin, M. O. (2026). Design and Simulation of a Smart Solar EV
        Charging System for Kenyan Schools. Kisii University.
"""

# ── GLOBAL SIMULATION PARAMETERS ─────────────────────────────────────────────
TIMESTEP_MIN   = 15            # simulation resolution in minutes
SIM_YEAR       = 2022          # calendar year used for the time-step loop
DATA_YEARS     = (2013, 2022)  # NASA POWER data range for irradiance averaging
USE_CACHED     = False         # True => load irradiance from local CSVs
DATA_DIR       = "data"        # folder for cached irradiance CSVs
RESULTS_DIR    = "results"     # folder where result CSVs are written
PLOTS_DIR      = "plots"       # folder where figures are saved

# Economic / environmental constants
KPLC_TARIFF    = 17.50    # KSh per kWh  (KPLC Schedule of Tariffs, 2023)
GRID_EF        = 0.43     # kg CO2 per kWh  (EPRA, 2023)

# ── LOCATION DEFINITIONS ──────────────────────────────────────────────────────
LOCATIONS = {
    "nairobi": dict(latitude=-1.2921, longitude=36.8219, altitude=1795,
                    timezone="Africa/Nairobi", label="Nairobi"),
    "kisumu":  dict(latitude=-0.0917, longitude=34.7679, altitude=1131,
                    timezone="Africa/Nairobi", label="Kisumu"),
    "nakuru":  dict(latitude=-0.3031, longitude=36.0800, altitude=1850,
                    timezone="Africa/Nairobi", label="Nakuru"),
}

# ── EV TYPE CATALOGUE ─────────────────────────────────────────────────────────
EV_TYPES = {
    "byd_e6":      dict(battery_kwh=60.0, charger_kw=7.2, label="BYD e6"),
    "nissan_leaf": dict(battery_kwh=40.0, charger_kw=6.6, label="Nissan Leaf"),
    "ampere_moto": dict(battery_kwh=2.5,  charger_kw=3.3, label="Ampere Magnus EX"),
}

# ── SCENARIO DEFINITIONS ──────────────────────────────────────────────────────
SCENARIOS = {
    "A": dict(
        label            = "Scenario A - Small Day School, Nairobi, No Storage",
        school_type      = "small_day",
        location         = "nairobi",
        pv_capacity_kwp  = 10.0,
        battery_kwh      = 0.0,
        ev_fleet         = ["nissan_leaf", "ampere_moto"],
        grid_availability= 0.98,
        pbs_reserve_kw   = 1.5,
        island_reserve_kw= 3.0,
    ),
    "B": dict(
        label            = "Scenario B - Medium Boarding, Kisumu, No Storage",
        school_type      = "medium_boarding",
        location         = "kisumu",
        pv_capacity_kwp  = 25.0,
        battery_kwh      = 0.0,
        ev_fleet         = ["byd_e6", "nissan_leaf", "nissan_leaf",
                             "ampere_moto", "ampere_moto"],
        grid_availability= 0.85,
        pbs_reserve_kw   = 1.5,
        island_reserve_kw= 3.0,
    ),
    "C": dict(
        label            = "Scenario C - Medium Boarding, Nairobi, 20 kWh Storage",
        school_type      = "medium_boarding",
        location         = "nairobi",
        pv_capacity_kwp  = 25.0,
        battery_kwh      = 20.0,
        ev_fleet         = ["byd_e6", "nissan_leaf", "nissan_leaf",
                             "ampere_moto", "ampere_moto"],
        grid_availability= 0.85,
        pbs_reserve_kw   = 1.5,
        island_reserve_kw= 3.0,
    ),
    "D": dict(
        label            = "Scenario D - Large Boarding, Nakuru, No Storage",
        school_type      = "large_boarding",
        location         = "nakuru",
        pv_capacity_kwp  = 50.0,
        battery_kwh      = 0.0,
        ev_fleet         = ["byd_e6", "byd_e6",
                             "nissan_leaf", "nissan_leaf",
                             "nissan_leaf", "nissan_leaf",
                             "ampere_moto", "ampere_moto"],
        grid_availability= 0.60,
        pbs_reserve_kw   = 2.0,
        island_reserve_kw= 4.0,
    ),
    "E": dict(
        label            = "Scenario E - Large Boarding, Nakuru, 40 kWh Storage",
        school_type      = "large_boarding",
        location         = "nakuru",
        pv_capacity_kwp  = 50.0,
        battery_kwh      = 40.0,
        ev_fleet         = ["byd_e6", "byd_e6", "byd_e6",
                             "nissan_leaf", "nissan_leaf", "nissan_leaf",
                             "ampere_moto", "ampere_moto",
                             "ampere_moto", "ampere_moto"],
        grid_availability= 0.60,
        pbs_reserve_kw   = 2.0,
        island_reserve_kw= 4.0,
    ),
}

# ── PBS ALGORITHM WEIGHTS ─────────────────────────────────────────────────────
PBS_WEIGHTS = dict(w1=0.4, w2=0.4, w3=0.2)  # SoC-deficit, time-urgency, user-flag

# ── CHARGING / BATTERY LIMITS ─────────────────────────────────────────────────
EV_SOC_TARGET       = 0.80   # SoC at which an EV is "satisfied"
CHARGER_MIN_FRAC    = 0.10   # minimum allocatable fraction of rated charger power

BAT_SOC_MIN         = 0.20
BAT_SOC_MAX         = 0.95
BAT_SOC_ISLAND_MIN  = 0.40   # battery must be above this to charge EVs in Island Mode
BAT_ROUNDTRIP_EFF   = 0.92   # round-trip efficiency (charge * discharge)
BAT_MAX_C_RATE      = 0.25   # max (dis)charge rate as fraction of capacity

# ── EV ARRIVAL SOC DISTRIBUTION ───────────────────────────────────────────────
EV_ARRIVE_SOC_MEAN  = 0.45
EV_ARRIVE_SOC_STD   = 0.15

# ── SOLAR FORECAST PARAMETERS ────────────────────────────────────────────────
FORECAST_DROP_THRESH  = 0.30   # fractional drop that triggers priority boost
FORECAST_WINDOW_STEPS = 4      # look-ahead steps (4 x 15 min = 60 min)
