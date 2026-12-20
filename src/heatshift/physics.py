"""Physics reference for WBGT estimation.

Reference WBGT here is an *estimate from standard meteorological variables*,
not an instrument reading:

* psychrometric wet-bulb via Stull (2011), valid 5-99% RH, -20..50 C;
* black-globe temperature via the Dimiceli & Piltz (NWS Tulsa) linearised
  energy balance of a black globe (solar, direct/diffuse split, zenith,
  wind, air emissivity);
* outdoor WBGT = 0.7*Tnwb + 0.2*Tg + 0.1*Ta (ISO 7243 weighting), with the
  natural wet-bulb approximated by the psychrometric wet-bulb. That last
  approximation is a known, disclosed limitation: in strong sun and low wind
  a natural (unventilated, sun-exposed) wick reads warmer than a psychrometric
  wet-bulb, so the reference can understate instrument WBGT in those hours.
  HeatShift therefore plans against a conformal *upper* bound, never the mean.
"""
from __future__ import annotations

import math

SIGMA = 5.67e-8  # Stefan-Boltzmann, W m-2 K-4


def wet_bulb_stull(temp_c: float, rh_pct: float) -> float:
    rh = min(max(rh_pct, 1.0), 100.0)
    tw = (
        temp_c * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(temp_c + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * rh**1.5 * math.atan(0.023101 * rh)
        - 4.686035
    )
    return min(tw, temp_c)


def vapor_pressure_hpa(temp_c: float, rh_pct: float) -> float:
    """Actual vapour pressure (hPa), Magnus form."""
    es = 6.105 * math.exp(17.27 * temp_c / (237.7 + temp_c))
    return es * min(max(rh_pct, 0.0), 100.0) / 100.0


def dew_point_c(temp_c: float, rh_pct: float) -> float:
    rh = min(max(rh_pct, 0.1), 100.0)
    a = math.log(rh / 100.0) + 17.27 * temp_c / (237.7 + temp_c)
    return 237.7 * a / (17.27 - a)


def solar_zenith_deg(lat_deg: float, day_of_year: int, hour_local: float) -> float:
    """Approximate solar zenith angle (deg) from latitude/date/local solar time.

    Uses Cooper declination and hour angle from local clock hour; longitude /
    equation-of-time corrections are omitted, so this is a proxy feature, not
    an ephemeris. Clamped to [0, 180].
    """
    decl = math.radians(23.45) * math.sin(math.radians(360.0 * (284 + day_of_year) / 365.0))
    lat = math.radians(lat_deg)
    hour_angle = math.radians(15.0 * (hour_local - 12.0))
    cos_z = math.sin(lat) * math.sin(decl) + math.cos(lat) * math.cos(decl) * math.cos(hour_angle)
    cos_z = min(max(cos_z, -1.0), 1.0)
    return math.degrees(math.acos(cos_z))


def clear_sky_irradiance_wm2(lat_deg: float, day_of_year: int, hour_local: float) -> float:
    """Clear-sky global horizontal irradiance proxy (W/m2), Hottel-style."""
    zen = solar_zenith_deg(lat_deg, day_of_year, hour_local)
    cos_z = math.cos(math.radians(zen))
    if cos_z <= 0:
        return 0.0
    # Extraterrestrial ~1361 W/m2 with eccentricity correction; clear-sky
    # transmittance falls with air mass.
    ecc = 1.0 + 0.033 * math.cos(math.radians(360.0 * day_of_year / 365.0))
    air_mass = 1.0 / max(cos_z, 0.05)
    transmittance = 0.75 ** (air_mass**0.678)
    return 1361.0 * ecc * cos_z * transmittance


def globe_temperature_dimiceli(
    temp_c: float,
    rh_pct: float,
    wind_ms: float,
    solar_wm2: float,
    direct_fraction: float,
    zenith_deg: float,
) -> float:
    """Black-globe temperature (C), Dimiceli & Piltz linearised balance.

    Tg = (B + C*Ta + 7,680,000) / (C + 256,000)
    B  = S*(fdb/(4*sigma*cos z) + 1.2*fdif/sigma) + eps_a*Ta_K^4  (scaled form)
    C  = 0.315*u^0.58 / 5.3865e-8, u in m/hour; eps_a = 0.575*ea^(1/7)
    Temperatures in the B/C form are handled exactly as in the source paper's
    worked formulation (Ta in C in the linearised terms, Kelvin in radiation).
    At night (S ~ 0) the globe relaxes toward air temperature.
    """
    if solar_wm2 <= 1.0:
        return temp_c
    fdb = min(max(direct_fraction, 0.0), 1.0)
    fdif = 1.0 - fdb
    cos_z = max(math.cos(math.radians(min(zenith_deg, 89.0))), 0.05)
    ea = vapor_pressure_hpa(temp_c, rh_pct)
    eps_a = 0.575 * (max(ea, 0.01) ** (1.0 / 7.0))
    ta_k = temp_c + 273.15
    b = solar_wm2 * (fdb / (4.0 * SIGMA * cos_z) + 1.2 * fdif / SIGMA) + eps_a * ta_k**4
    u_mh = max(wind_ms, 0.45) * 3600.0  # authors examined >= ~1 mph
    c = 0.315 * u_mh**0.58 / 5.3865e-8
    tg = (b + c * temp_c + 7_680_000.0) / (c + 256_000.0)
    # Physical guardrails: globe cannot be colder than air in sun by much,
    # and field globes rarely exceed air by more than ~35 C.
    return min(max(tg, temp_c - 2.0), temp_c + 35.0)


def reference_wbgt(
    temp_c: float,
    rh_pct: float,
    wind_ms: float,
    solar_wm2: float,
    direct_fraction: float,
    zenith_deg: float,
) -> dict:
    tw = wet_bulb_stull(temp_c, rh_pct)
    tg = globe_temperature_dimiceli(temp_c, rh_pct, wind_ms, solar_wm2, direct_fraction, zenith_deg)
    wbgt = 0.7 * tw + 0.2 * tg + 0.1 * temp_c
    return {"wbgt_c": wbgt, "wet_bulb_c": tw, "globe_c": tg}


def simplified_wbgt_abm(temp_c: float, rh_pct: float) -> float:
    """Australian Bureau of Meteorology simplified WBGT (T/RH only baseline)."""
    e = vapor_pressure_hpa(temp_c, rh_pct)
    return 0.567 * temp_c + 0.393 * e + 3.94


def shade_wbgt_baseline(temp_c: float, rh_pct: float) -> float:
    """WBGT if the globe is (wrongly, in sun) assumed to sit at air temperature."""
    tw = wet_bulb_stull(temp_c, rh_pct)
    return 0.7 * tw + 0.3 * temp_c
