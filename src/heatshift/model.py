"""Cheap-input WBGT estimator: ridge regression on physics-informed features.

Two variants ship in data/model.json: `cheap` (T/RH/time/date/latitude) and
`cheap_wind` (+ wind speed). Each carries split-conformal residual quantiles
calibrated on a held-out year, so planning uses an upper bound with stated
coverage instead of a point estimate. Pure standard library at inference.
"""
from __future__ import annotations

import json
import math
import os

from .features import base_features, expand, wind_features
from .physics import simplified_wbgt_abm, wet_bulb_stull

_MODEL = None


def load_model():
    global _MODEL
    if _MODEL is None:
        path = os.path.join(os.path.dirname(__file__), "data", "model.json")
        with open(path, encoding="utf-8") as fh:
            _MODEL = json.load(fh)
    return _MODEL


def _predict(coef, feats):
    x = expand(feats)
    return sum(c * v for c, v in zip(coef, x))


def estimate_wbgt(temp_c, rh_pct, hour, day_of_year, lat_deg, wind_ms=None):
    """Return dict with mean estimate and conformal upper bounds (80/90%)."""
    for name, value in (("temp_c", temp_c), ("rh_pct", rh_pct), ("hour", hour),
                        ("day_of_year", day_of_year), ("lat_deg", lat_deg),
                        ("wind_ms", wind_ms)):
        if value is None and name == "wind_ms":
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number, got {value!r}")
    if not 0.0 <= rh_pct <= 100.0:
        raise ValueError(f"rh_pct must be in [0, 100], got {rh_pct!r}")
    if not 0.0 <= hour <= 24.0:
        raise ValueError(f"hour must be in [0, 24], got {hour!r}")
    if not -90.0 <= lat_deg <= 90.0:
        raise ValueError(f"lat_deg must be in [-90, 90], got {lat_deg!r}")
    if wind_ms is not None and wind_ms < 0:
        raise ValueError(f"wind_ms must be >= 0, got {wind_ms!r}")
    model = load_model()
    feats = base_features(temp_c, rh_pct, hour, day_of_year, lat_deg)
    if wind_ms is not None and "cheap_wind" in model["variants"]:
        variant = model["variants"]["cheap_wind"]
        feats = feats + wind_features(temp_c, rh_pct, hour, day_of_year, lat_deg, wind_ms)
        name = "cheap_wind"
    else:
        variant = model["variants"]["cheap"]
        name = "cheap"
    mean = _predict(variant["coef"], feats)
    # Physical floor: WBGT cannot sit far below wet-bulb; cap runaway
    # extrapolation outside the training envelope and flag it.
    tw = wet_bulb_stull(temp_c, rh_pct)
    envelope = variant.get("envelope", {})
    out_of_envelope = not (
        envelope.get("temp_min", -10) <= temp_c <= envelope.get("temp_max", 55)
        and envelope.get("rh_min", 0) <= rh_pct <= envelope.get("rh_max", 100)
    )
    mean = min(max(mean, tw - 1.0), temp_c + 12.0)
    q = variant["conformal_residual_quantiles"]
    regimes = variant.get("conformal_by_regime")
    if regimes:
        rn = "pred_lt25" if mean < 25 else "pred_25_28" if mean < 28 else "pred_ge28"
        q = regimes[rn]
    return {
        "wbgt_mean_c": round(mean, 2),
        "wbgt_upper80_c": round(mean + q["q80"], 2),
        "wbgt_upper90_c": round(mean + q["q90"], 2),
        "wet_bulb_c": round(tw, 2),
        "simplified_wbgt_abm_c": round(simplified_wbgt_abm(temp_c, rh_pct), 2),
        "variant": name,
        "out_of_envelope": out_of_envelope,
        "conformal_coverage_nominal": {"upper80": 0.80, "upper90": 0.90},
    }
