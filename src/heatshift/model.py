"""Cheap-input WBGT estimator: ridge regression on physics-informed features.

Two variants ship in data/model.json: `cheap` (T/RH/time/date/latitude) and
`cheap_wind` (+ wind speed). Each carries split-conformal residual quantiles
calibrated on a held-out year, so planning uses an upper bound with stated
coverage instead of a point estimate. Pure standard library at inference.

Artifact contract (0.4.0): the whole model.json is validated by field name
before any estimate is scored, and an embedded sha256 (over the canonical
JSON of the artifact without the sha256 field) catches schema-valid-but-
wrong values. Before 0.4.0 a truncated coefficient list was silently
zip-truncated, a negative regime q90 put the safety bound below the mean,
and a missing cheap_wind variant silently fell back to cheap — measured
22/26 one-field mutations silently scored, 9 harmful, on the Doha example
(docs/artifact-integrity.json).
"""
from __future__ import annotations

import hashlib
import json
import math
import os

from .features import FEATURE_NAMES, WIND_FEATURES, base_features, expand, wind_features
from .physics import simplified_wbgt_abm, wet_bulb_stull
from .strictjson import loads_json_strict

_MODEL = None

# Exact coefficient lengths: expand() of 18 base features -> 190;
# expand() of 18 + 3 wind features -> 253.
_EXPECTED_COEF_LEN = {
    "cheap": len(expand([0.0] * len(FEATURE_NAMES))),
    "cheap_wind": len(expand([0.0] * (len(FEATURE_NAMES) + len(WIND_FEATURES)))),
}
_REGIME_BANDS = {"pred_lt25", "pred_25_28", "pred_ge28"}


class ModelContractError(ValueError):
    """model.json violates the artifact contract; message names the field."""


def _fail(field, problem):
    raise ModelContractError(f"model artifact contract: {field} {problem}")


def _exact_keys(obj, expected, field):
    if not isinstance(obj, dict):
        _fail(field, f"must be an object, got {type(obj).__name__}")
    keys = set(obj)
    if keys != expected:
        missing = sorted(expected - keys)
        unknown = sorted(keys - expected)
        parts = []
        if missing:
            parts.append(f"missing {missing}")
        if unknown:
            parts.append(f"unknown {unknown}")
        _fail(field, "keys must be exactly "
              f"{sorted(expected)} ({'; '.join(parts)})")


def _finite_number(value, field):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        _fail(field, f"must be a finite number, got {value!r}")
    return value


def _check_quantiles(q, field, extra_keys=frozenset()):
    _exact_keys(q, {"q80", "q90"} | set(extra_keys), field)
    q80 = _finite_number(q["q80"], f"{field}.q80")
    q90 = _finite_number(q["q90"], f"{field}.q90")
    if q80 < 0:
        _fail(f"{field}.q80", f"must be >= 0, got {q80!r}")
    if q90 < 0:
        _fail(f"{field}.q90",
              f"must be >= 0 (a negative q90 puts the safety bound below "
              f"the mean), got {q90!r}")
    if q90 < q80:
        _fail(f"{field}.q90", f"must be >= q80 ({q80!r}), got {q90!r}")


def model_sha256(model):
    """sha256 over the canonical JSON of the artifact minus its sha256 field."""
    body = {k: v for k, v in model.items() if k != "sha256"} \
        if isinstance(model, dict) else model
    blob = json.dumps(body, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def validate_model(model):
    """Validate the whole artifact by field name; return it unchanged.

    Schema checks run first; the embedded sha256 is verified last, so a
    schema-valid-but-wrong value is caught by the checksum and reported
    as such. Raises ModelContractError (a ValueError) naming the field.
    """
    _exact_keys(model, {"variants", "trained_on", "reference", "sha256"},
                "model")
    for field in ("trained_on", "reference"):
        if not isinstance(model[field], str) or not model[field].strip():
            _fail(field, "must be a non-empty provenance string")
    _exact_keys(model["variants"], {"cheap", "cheap_wind"}, "variants")
    for name, variant in model["variants"].items():
        vf = f"variants.{name}"
        _exact_keys(variant, {"coef", "conformal_residual_quantiles",
                              "envelope", "conformal_by_regime"}, vf)
        coef = variant["coef"]
        if not isinstance(coef, list):
            _fail(f"{vf}.coef", f"must be a list, got {type(coef).__name__}")
        expected = _EXPECTED_COEF_LEN[name]
        if len(coef) != expected:
            _fail(f"{vf}.coef",
                  f"must have exactly {expected} coefficients "
                  f"(expand of the feature vector), got {len(coef)}")
        for i, c in enumerate(coef):
            _finite_number(c, f"{vf}.coef[{i}]")
        _check_quantiles(variant["conformal_residual_quantiles"],
                         f"{vf}.conformal_residual_quantiles")
        env = variant["envelope"]
        _exact_keys(env, {"temp_min", "temp_max", "rh_min", "rh_max"},
                    f"{vf}.envelope")
        for k in ("temp_min", "temp_max", "rh_min", "rh_max"):
            _finite_number(env[k], f"{vf}.envelope.{k}")
        if not env["temp_min"] < env["temp_max"]:
            _fail(f"{vf}.envelope.temp_min",
                  f"must be < temp_max ({env['temp_max']!r}), "
                  f"got {env['temp_min']!r}")
        if not 0 <= env["rh_min"] < env["rh_max"] <= 100:
            _fail(f"{vf}.envelope.rh_min/rh_max",
                  f"must satisfy 0 <= rh_min < rh_max <= 100, got "
                  f"{env['rh_min']!r}/{env['rh_max']!r}")
        regimes = variant["conformal_by_regime"]
        _exact_keys(regimes, _REGIME_BANDS, f"{vf}.conformal_by_regime")
        for band, q in regimes.items():
            bf = f"{vf}.conformal_by_regime.{band}"
            _check_quantiles(q, bf, extra_keys={"n_conf"})
            n = q["n_conf"]
            if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
                _fail(f"{bf}.n_conf", f"must be a positive int, got {n!r}")
    if not isinstance(model["sha256"], str):
        _fail("sha256", f"must be a hex string, got {model['sha256']!r}")
    actual = model_sha256(model)
    if model["sha256"] != actual:
        _fail("sha256",
              f"checksum mismatch: artifact declares {model['sha256']!r}, "
              f"canonical content hashes to {actual!r} "
              f"(schema-valid-but-wrong or tampered artifact)")
    return model


def load_model(path=None):
    """Load and validate the model artifact.

    Default: the packaged data/model.json, cached. An explicit path
    loads that file fresh (never cached) so audits/tests can exercise
    the real door. Parsing is strict (0.8.0): duplicate keys and
    NaN/Infinity tokens are refused by name -- before, a zeroed first
    'sha256' key was silently overwritten by the second and the file
    on disk was not the artifact that was validated.
    """
    global _MODEL
    if path is not None:
        with open(path, encoding="utf-8") as fh:
            try:
                data = loads_json_strict(fh.read(), what="model artifact")
            except ValueError as exc:
                raise ModelContractError(str(exc)) from None
        return validate_model(data)
    if _MODEL is None:
        path = os.path.join(os.path.dirname(__file__), "data", "model.json")
        _MODEL = load_model(path)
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
    # Validate on every call (cost trivial vs the estimate) so an injected
    # or corrupted cached artifact is refused, never silently scored.
    model = validate_model(load_model())
    feats = base_features(temp_c, rh_pct, hour, day_of_year, lat_deg)
    if wind_ms is not None:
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
    envelope = variant["envelope"]
    out_of_envelope = not (
        envelope["temp_min"] <= temp_c <= envelope["temp_max"]
        and envelope["rh_min"] <= rh_pct <= envelope["rh_max"]
    )
    mean = min(max(mean, tw - 1.0), temp_c + 12.0)
    q = variant["conformal_residual_quantiles"]
    regimes = variant["conformal_by_regime"]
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
        "model_sha256": model["sha256"],
    }
