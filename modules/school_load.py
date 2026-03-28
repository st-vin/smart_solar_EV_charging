"""
modules/school_load.py
======================
School energy consumption profiles for three school categories.

Values are derived from:
  Mutua, J., Ndiritu, G., & Waweru, A. (2019). Energy audit and consumption
  analysis of secondary schools in Kenya. Journal of Energy in Southern Africa,
  30(4), 17-28.

  Strathmore University (2021). Campus energy assessment report 2021
  [Internal report]. Strathmore Energy Research Centre.

Each profile maps (hour_of_day, period_type) -> average demand in kW.
period_type: "termday" | "termweekend" | "holiday"
"""

import pandas as pd
import numpy as np

# ── PROFILES (kW) ─────────────────────────────────────────────────────────────
# Format: {school_type: {period: [24 hourly values, index 0=00:00]}}

_PROFILES = {
    "small_day": {
        "termday": [
            2.0, 2.0, 2.0, 2.0, 2.0, 2.0,   # 00-05
            4.5, 5.0, 9.0, 12.0, 12.0, 12.0,  # 06-11
            11.0, 10.5, 10.0, 10.0, 9.5, 8.5, # 12-17
            7.5, 6.5, 5.0, 4.0, 3.0, 2.5,     # 18-23
        ],
        "termweekend": [
            1.5, 1.5, 1.5, 1.5, 1.5, 2.0,
            3.0, 4.0, 5.0, 5.5, 5.5, 5.0,
            5.0, 5.0, 4.5, 4.5, 4.0, 4.0,
            4.5, 4.0, 3.0, 2.5, 2.0, 1.5,
        ],
        "holiday": [
            1.0, 1.0, 1.0, 1.0, 1.0, 1.0,
            1.5, 2.0, 2.5, 2.5, 2.5, 2.5,
            2.0, 2.0, 2.0, 2.0, 2.0, 2.0,
            2.0, 2.0, 1.5, 1.5, 1.0, 1.0,
        ],
    },
    "medium_boarding": {
        "termday": [
            8.0, 7.5, 7.5, 7.5, 8.0, 12.0,
            18.0, 22.0, 28.0, 30.0, 30.0, 30.0,
            28.0, 27.0, 26.0, 25.0, 26.0, 30.0,
            32.0, 30.0, 25.0, 18.0, 12.0, 9.0,
        ],
        "termweekend": [
            8.0, 7.5, 7.5, 7.5, 8.0, 10.0,
            14.0, 16.0, 18.0, 20.0, 20.0, 20.0,
            20.0, 19.0, 18.0, 18.0, 19.0, 22.0,
            24.0, 22.0, 18.0, 14.0, 10.0, 8.5,
        ],
        "holiday": [
            5.0, 5.0, 5.0, 5.0, 5.0, 5.5,
            7.0, 8.0, 10.0, 10.0, 10.0, 10.0,
            9.0, 9.0, 8.5, 8.0, 8.0, 9.0,
            9.0, 8.0, 7.0, 6.0, 5.5, 5.0,
        ],
    },
    "large_boarding": {
        "termday": [
            15.0, 14.0, 14.0, 14.0, 15.0, 25.0,
            38.0, 48.0, 55.0, 60.0, 62.0, 63.0,
            60.0, 58.0, 55.0, 52.0, 54.0, 62.0,
            65.0, 60.0, 50.0, 35.0, 22.0, 17.0,
        ],
        "termweekend": [
            14.0, 13.0, 13.0, 13.0, 14.0, 20.0,
            30.0, 38.0, 42.0, 45.0, 45.0, 44.0,
            42.0, 40.0, 38.0, 37.0, 38.0, 44.0,
            48.0, 44.0, 36.0, 26.0, 18.0, 15.0,
        ],
        "holiday": [
            10.0, 10.0, 10.0, 10.0, 10.0, 12.0,
            18.0, 22.0, 25.0, 26.0, 26.0, 26.0,
            24.0, 23.0, 22.0, 21.0, 21.0, 23.0,
            24.0, 22.0, 18.0, 15.0, 12.0, 10.0,
        ],
    },
}

# Kenyan school term calendar (approximate)
# Term 1: Jan 8 – Apr 5  | Term 2: May 2 – Aug 2  | Term 3: Sep 1 – Nov 10
_TERM_RANGES = [
    ("01-08", "04-05"),
    ("05-02", "08-02"),
    ("09-01", "11-10"),
]


def _is_term_time(dt: pd.Timestamp) -> bool:
    """Return True if the timestamp falls within a school term."""
    mmdd = dt.strftime("%m-%d")
    for start, end in _TERM_RANGES:
        if start <= mmdd <= end:
            return True
    return False


def build_load_profile(school_type: str,
                       index_15min: pd.DatetimeIndex) -> pd.Series:
    """
    Build a 15-minute school base load time-series for a full simulation year.

    Parameters
    ----------
    school_type : str
        One of "small_day", "medium_boarding", "large_boarding".
    index_15min : pd.DatetimeIndex
        The simulation time index (15-minute resolution).

    Returns
    -------
    pd.Series  – base load in kW, aligned to index_15min.
    """
    profile_set = _PROFILES[school_type]
    load = pd.Series(index=index_15min, dtype=float)

    for ts in index_15min:
        hour = ts.hour
        if _is_term_time(ts):
            period = "termday" if ts.dayofweek < 5 else "termweekend"
        else:
            period = "holiday"
        load[ts] = profile_set[period][hour]

    # Interpolate to smooth hour-boundary steps
    load = load.interpolate(method="linear")
    # Add small Gaussian noise for realism (std = 3% of value)
    rng = np.random.default_rng(seed=42)
    noise = rng.normal(0, 0.03, size=len(load))
    load = (load * (1 + noise)).clip(lower=0.5)
    return load.rename("P_base_kw")
