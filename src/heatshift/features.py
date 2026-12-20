"""Cheap-input feature construction shared by training and inference.

Cheap inputs are what a site actually has without a WBGT instrument or a
radiation sensor: air temperature, relative humidity, clock time, date,
latitude, and optionally wind speed. Solar load enters only through a
clear-sky proxy computed from latitude/date/hour, so cloud cover is the
irreducible uncertainty the conformal bound has to cover.
"""
from __future__ import annotations

import math

from .physics import clear_sky_irradiance_wm2, dew_point_c, solar_zenith_deg, vapor_pressure_hpa, wet_bulb_stull

FEATURE_NAMES = [
    "temp_c", "rh_pct", "wet_bulb_c", "dew_point_c", "vapor_hpa",
    "temp_minus_wetbulb", "hour_sin", "hour_cos", "doy_sin", "doy_cos",
    "lat_deg", "abs_lat", "clear_sky_wm2", "cos_zenith",
    "clear_sky_x_dry", "clear_sky_x_temp", "temp_x_rh", "wetbulb_x_clear",
]
WIND_FEATURES = ["wind_ms", "log_wind", "clear_sky_div_wind"]


def base_features(temp_c, rh_pct, hour, day_of_year, lat_deg):
    tw = wet_bulb_stull(temp_c, rh_pct)
    cs = clear_sky_irradiance_wm2(lat_deg, day_of_year, hour)
    zen = solar_zenith_deg(lat_deg, day_of_year, hour)
    return [
        temp_c,
        rh_pct,
        tw,
        dew_point_c(temp_c, rh_pct),
        vapor_pressure_hpa(temp_c, rh_pct),
        temp_c - tw,
        math.sin(2 * math.pi * hour / 24.0),
        math.cos(2 * math.pi * hour / 24.0),
        math.sin(2 * math.pi * day_of_year / 365.25),
        math.cos(2 * math.pi * day_of_year / 365.25),
        lat_deg,
        abs(lat_deg),
        cs / 100.0,
        math.cos(math.radians(zen)),
        (cs / 100.0) * (1.0 - rh_pct / 100.0),
        (cs / 100.0) * temp_c / 10.0,
        temp_c * rh_pct / 100.0,
        tw * cs / 1000.0,
    ]


def wind_features(temp_c, rh_pct, hour, day_of_year, lat_deg, wind_ms):
    cs = clear_sky_irradiance_wm2(lat_deg, day_of_year, hour)
    w = max(wind_ms, 0.1)
    return [wind_ms, math.log1p(wind_ms), (cs / 100.0) / (1.0 + w)]


def expand(features):
    """Degree-2 expansion: [1, x_i, x_i*x_j (i<=j)] with scaled squares."""
    out = [1.0]
    out.extend(features)
    n = len(features)
    for i in range(n):
        xi = features[i]
        for j in range(i, n):
            out.append(xi * features[j] / 10.0)
    return out
