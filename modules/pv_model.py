"""
modules/pv_model.py
===================
Solar PV generation module using pvlib.

Fetches NASA POWER hourly irradiance data, resamples to 15-minute resolution,
and runs a pvlib ModelChain to produce AC power output for the simulation.

Reference:
  Holmgren, W. F., Hansen, C. W., & Mikofski, M. A. (2018). pvlib python:
  A python package for modeling solar energy systems.
  Journal of Open Source Software, 3(29), 884.
  https://doi.org/10.21105/joss.00884
"""

import os
import warnings
import numpy as np
import pandas as pd
import pvlib
from pvlib.location import Location
from pvlib.pvsystem import PVSystem
from pvlib.modelchain import ModelChain

warnings.filterwarnings("ignore")

# ── PV SYSTEM CONSTANTS ───────────────────────────────────────────────────────
MODULE_POWER_W     = 330   # Wp per module (polycrystalline)
MODULES_PER_STRING = 10
SURFACE_TILT       = 15    # degrees from horizontal (rooftop)
SURFACE_AZIMUTH    = 180   # south-facing
TEMP_PARAMS        = pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS[
                         "sapm"]["open_rack_glass_polymer"]

# ── FALLBACK module spec if CEC database is unavailable ──────────────────────
_FALLBACK_MODULE = {
    "Name": "Generic_330Wp_Poly",
    "T_NOCT": 45.0,
    "A_c": 1.656,
    "N_s": 60,
    "I_sc_ref": 9.20,
    "V_oc_ref": 45.5,
    "I_mp_ref": 8.63,
    "V_mp_ref": 38.3,
    "alpha_sc": 0.0045,
    "beta_oc": -0.34100,
    "a_ref": 1.4614,
    "I_L_ref": 9.21,
    "I_o_ref": 2.87e-10,
    "R_s": 0.393,
    "R_sh_ref": 298.16,
    "Adjust": 8.70,
    "gamma_r": -0.476,
    "Technology": "Poly-c-Si",
    "STC": 330.0,
}


def fetch_nasa_power(latitude: float,
                     longitude: float,
                     timezone: str,
                     start_year: int,
                     end_year: int,
                     cache_path: str = None) -> pd.DataFrame:
    """
    Download hourly irradiance from the PVGIS API via ``pvlib.iotools.get_pvgis_hourly``,
    then resample to 15-minute resolution.

    On the first call the data is optionally saved to ``cache_path``.
    Subsequent calls load from that CSV instead of fetching again.

    Returns
    -------
    pd.DataFrame
        Columns: ghi, dhi, dni, temp_air, wind_speed
        Index: DatetimeIndex at 15-min resolution, timezone-aware.
    """
    if cache_path and os.path.exists(cache_path):
        print(f"    Loading cached irradiance: {cache_path}")
        df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        if df.index.tzinfo is None:
            df.index = df.index.tz_localize(timezone)
        else:
            df.index = df.index.tz_convert(timezone)
        return _resample_15min(df)

    print(f"    Fetching PVGIS irradiance ({start_year}-{end_year}) ...", flush=True)
    frames = []
    for yr in range(start_year, end_year + 1):
        try:
            result = pvlib.iotools.get_pvgis_hourly(
                latitude=latitude,
                longitude=longitude,
                start=yr,
                end=yr,
                outputformat="json",
                usehorizon=True,
                pvcalculation=False,
                components=True,
            )
            # pvlib versions may return (data, metadata) or (data, metadata, url).
            # We only need the DataFrame, so always take the first element when a tuple/list.
            if isinstance(result, (tuple, list)):
                if not result:
                    raise RuntimeError("get_pvgis_hourly returned an empty result tuple.")
                data = result[0]
            else:
                data = result
            frames.append(data)
        except Exception as exc:
            print(f"      Warning: could not fetch {yr}: {exc}")

    if not frames:
        raise RuntimeError(
            "PVGIS irradiance fetch failed for all years. "
            "Check your internet connection, or place cached CSVs in data/ "
            "and set USE_CACHED=True in config/scenarios.py."
        )

    df = pd.concat(frames).sort_index()

    # Rename PVGIS column labels to pvlib standard names
    rename = {"G(h)": "ghi", "Gb(n)": "dni", "Gd(h)": "dhi",
              "T2m": "temp_air", "WS10m": "wind_speed"}
    df.rename(columns={k: v for k, v in rename.items() if k in df.columns},
              inplace=True)

    for col in ["ghi", "dhi", "dni", "temp_air", "wind_speed"]:
        if col not in df.columns:
            df[col] = 0.0

    df = df[["ghi", "dhi", "dni", "temp_air", "wind_speed"]]
    df.index = df.index.tz_convert(timezone)

    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
        df.to_csv(cache_path)
        print(f"    Saved to {cache_path}")

    return _resample_15min(df)


def _resample_15min(df: pd.DataFrame) -> pd.DataFrame:
    """Resample hourly DataFrame to 15-minute intervals."""
    df_15 = df.resample("15min").interpolate(method="cubic")
    df_15[["ghi", "dhi", "dni"]] = df_15[["ghi", "dhi", "dni"]].clip(lower=0.0)
    df_15[["temp_air", "wind_speed"]] = df_15[
        ["temp_air", "wind_speed"]].interpolate(method="linear")
    return df_15


def build_pv_system(pv_capacity_kwp: float,
                    latitude: float,
                    longitude: float,
                    altitude: float,
                    timezone: str):
    """
    Construct a pvlib ModelChain for a rooftop PV array.

    Parameters
    ----------
    pv_capacity_kwp : float  – array peak power in kWp
    latitude, longitude, altitude : float
    timezone : str  – e.g. "Africa/Nairobi"

    Returns
    -------
    mc       : pvlib.modelchain.ModelChain
    location : pvlib.location.Location
    """
    location = Location(
        latitude=latitude, longitude=longitude,
        altitude=altitude, tz=timezone, name="SchoolSite"
    )

    n_modules = max(1, round((pv_capacity_kwp * 1000) / MODULE_POWER_W))
    n_strings = max(1, round(n_modules / MODULES_PER_STRING))

    module_params   = _get_module()
    inverter_params = _get_inverter(pv_capacity_kwp)

    system = PVSystem(
        surface_tilt=SURFACE_TILT,
        surface_azimuth=SURFACE_AZIMUTH,
        module_parameters=module_params,
        inverter_parameters=inverter_params,
        temperature_model_parameters=TEMP_PARAMS,
        modules_per_string=MODULES_PER_STRING,
        strings_per_inverter=n_strings,
    )

    mc = ModelChain(system, location,
                    aoi_model="physical",
                    spectral_model="no_loss")
    return mc, location


def _get_module() -> dict:
    try:
        mods = pvlib.pvsystem.retrieve_sam("CECMod")
        preferred = "Canadian_Solar_Inc__CS6X_330P"
        if preferred in mods.columns:
            return mods[preferred].to_dict()
        # fallback: any 330 Wp module
        for col in mods.columns:
            if "330" in col:
                return mods[col].to_dict()
    except Exception:
        pass
    return _FALLBACK_MODULE.copy()


def _get_inverter(pv_capacity_kwp: float) -> dict:
    try:
        invs = pvlib.pvsystem.retrieve_sam("CECInverter")
        target_w = pv_capacity_kwp * 1000.0
        paco_row = invs.loc["Paco"] if "Paco" in invs.index else invs.iloc[0]
        best_col = (paco_row - target_w).abs().idxmin()
        return invs[best_col].to_dict()
    except Exception:
        pass
    return {
        "Paco": pv_capacity_kwp * 1000,
        "Pdco": pv_capacity_kwp * 1025,
        "Vdco": 400,
        "Pso":  pv_capacity_kwp * 5,
        "C0":  -4.1e-5, "C1": -9.1e-5, "C2": 8.9e-4, "C3": -6.0e-5,
        "Pnt":  pv_capacity_kwp * 0.5,
    }


def compute_pv_output(mc: ModelChain, weather_15min: pd.DataFrame) -> pd.Series:
    """Run the ModelChain; return AC output in kW."""
    mc.run_model(weather_15min)
    ac_kw = (mc.results.ac / 1000.0).clip(lower=0.0)
    ac_kw.name = "P_pv_kw"
    return ac_kw


def build_solar_forecast(pv_kw: pd.Series,
                         window_steps: int = 4) -> pd.Series:
    """
    Simple 60-minute rolling-average look-ahead forecast used by the PBS
    algorithm to detect upcoming generation drops.

    Returns a Series aligned with pv_kw.
    """
    fcast = (pv_kw
             .rolling(window=window_steps, min_periods=1)
             .mean()
             .shift(-window_steps)
             .ffill()
             .fillna(0.0))
    fcast.name = "P_pv_forecast_kw"
    return fcast
