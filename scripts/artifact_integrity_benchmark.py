"""Artifact-contract benchmark (0.4.0): 26 one-field mutations of model.json.

Legacy column is a labelled in-script reproduction of the 0.3.0 scoring
path (bare json.load, zip-truncated predict, envelope .get defaults,
regime fallback to global quantiles, silent cheap_wind -> cheap fallback).
It was matched against a live measurement on the unmodified 0.3.0 code
before the fix (22/26 silently scored, 9 harmful, 4 unnamed crashes on
the Doha example below). Fixed column is the real 0.4.0 path: the mutated
artifact is injected as the cached model and estimate_wbgt must refuse it
by field name (schema) or by embedded sha256 (checksum).

Offline, standard library only. Writes docs/artifact-integrity.json.
"""
import copy
import json
import math
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

import heatshift.model as M  # noqa: E402
from heatshift.features import base_features, expand, wind_features  # noqa: E402
from heatshift.physics import wet_bulb_stull  # noqa: E402

# Hottest hour of examples/doha-july-day.csv: 2025-07-30T14:00,
# temp 48.3 C, rh 9%, wind 4.99 m/s, lat 25.28, doy 211.
CTX = {"no_wind": dict(temp_c=48.3, rh_pct=9, hour=14, day_of_year=211,
                       lat_deg=25.28, wind_ms=None),
       "wind": dict(temp_c=48.3, rh_pct=9, hour=14, day_of_year=211,
                    lat_deg=25.28, wind_ms=4.99)}


def legacy_estimate(model, temp_c, rh_pct, hour, day_of_year, lat_deg,
                    wind_ms=None):
    """0.3.0 scoring path, reproduced verbatim in behaviour (labelled)."""
    feats = base_features(temp_c, rh_pct, hour, day_of_year, lat_deg)
    if wind_ms is not None and "cheap_wind" in model["variants"]:
        variant = model["variants"]["cheap_wind"]
        feats = feats + wind_features(temp_c, rh_pct, hour, day_of_year,
                                      lat_deg, wind_ms)
        name = "cheap_wind"
    else:
        variant = model["variants"]["cheap"]
        name = "cheap"
    mean = sum(c * v for c, v in zip(variant["coef"], expand(feats)))
    tw = wet_bulb_stull(temp_c, rh_pct)
    envelope = variant.get("envelope", {})
    out_of_envelope = not (
        envelope.get("temp_min", -10) <= temp_c <= envelope.get("temp_max", 55)
        and envelope.get("rh_min", 0) <= rh_pct <= envelope.get("rh_max", 100))
    mean = min(max(mean, tw - 1.0), temp_c + 12.0)
    q = variant["conformal_residual_quantiles"]
    regimes = variant.get("conformal_by_regime")
    if regimes:
        rn = "pred_lt25" if mean < 25 else "pred_25_28" if mean < 28 \
            else "pred_ge28"
        q = regimes[rn]
    return {"mean": round(mean, 2), "upper80": round(mean + q["q80"], 2),
            "upper90": round(mean + q["q90"], 2), "variant": name,
            "out_of_envelope": out_of_envelope}


def mutations():
    def cheap(m):
        return m["variants"]["cheap"]

    def wind(m):
        return m["variants"]["cheap_wind"]

    return {
        "coef_truncated_cheap": lambda m: cheap(m).__setitem__(
            "coef", cheap(m)["coef"][:100]),
        "coef_extended_cheap": lambda m: cheap(m).__setitem__(
            "coef", cheap(m)["coef"] + [5.0] * 10),
        "coef_intercept_negated_cheap": lambda m: cheap(m)["coef"].__setitem__(
            0, -cheap(m)["coef"][0]),
        "coef_nan_cheap": lambda m: cheap(m)["coef"].__setitem__(1, float("nan")),
        "coef_string_cheap": lambda m: cheap(m)["coef"].__setitem__(1, "0.35"),
        "coef_truncated_cheap_wind": lambda m: wind(m).__setitem__(
            "coef", wind(m)["coef"][:100]),
        "coef_intercept_negated_cheap_wind": lambda m: wind(m)["coef"].__setitem__(
            0, -wind(m)["coef"][0]),
        "q90_negative_global_cheap": lambda m: cheap(m)[
            "conformal_residual_quantiles"].__setitem__("q90", -0.685),
        "q90_zero_regime_ge28_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].__setitem__("q90", 0),
        "q90_negative_regime_ge28_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].__setitem__("q90", -0.729),
        "q80_gt_q90_regime_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].__setitem__("q80", 1.5),
        "q90_nan_regime_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].__setitem__("q90", float("nan")),
        "q90_missing_regime_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].pop("q90"),
        "regime_table_missing_cheap": lambda m: cheap(m).pop("conformal_by_regime"),
        "regime_ge28_missing_cheap": lambda m: cheap(m)[
            "conformal_by_regime"].pop("pred_ge28"),
        "regime_n_conf_zero_cheap": lambda m: cheap(m)[
            "conformal_by_regime"]["pred_ge28"].__setitem__("n_conf", 0),
        "envelope_missing_cheap": lambda m: cheap(m).pop("envelope"),
        "envelope_inverted_cheap": lambda m: cheap(m)["envelope"].update(
            temp_min=55, temp_max=20),
        "variants_missing_cheap_wind": lambda m: m["variants"].pop("cheap_wind"),
        "variants_missing_cheap": lambda m: m["variants"].pop("cheap"),
        "unknown_top_key": lambda m: m.__setitem__("extra_key", 1),
        "unknown_variant_key_cheap": lambda m: cheap(m).__setitem__("extra_key", 1),
        "trained_on_missing": lambda m: m.pop("trained_on"),
        "reference_missing": lambda m: m.pop("reference"),
        "sha256_tampered": lambda m: m.__setitem__("sha256", "0" * 64),
        "coef_tampered_schema_valid": lambda m: cheap(m)["coef"].__setitem__(
            1, cheap(m)["coef"][1] - 0.05),
    }


def _clean_num(v):
    return "NaN" if isinstance(v, float) and math.isnan(v) else v


def _sanitize(obj):
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    return _clean_num(obj)


def legacy_score(model):
    out = {}
    for ctx, kw in CTX.items():
        try:
            out[ctx] = legacy_estimate(model, **kw)
        except Exception as exc:
            out[ctx] = {"crash": f"{type(exc).__name__}: {exc}"}
    return out


def harmful(res, clean):
    if "crash" in res:
        return False
    u90, u80, mean = res["upper90"], res["upper80"], res["mean"]
    return (not math.isfinite(u90)) or u90 < mean or u80 > u90 \
        or (clean["upper90"] - u90) >= 0.3


def fixed_score(model):
    """Real 0.4.0 path: inject as cached model, estimate must refuse."""
    M._MODEL = model
    try:
        r = M.estimate_wbgt(**CTX["no_wind"])
        return {"refused": False, "upper90": r["wbgt_upper90_c"]}
    except M.ModelContractError as exc:
        msg = str(exc)
        return {"refused": True,
                "by": "checksum" if "checksum mismatch" in msg else "schema",
                "error": msg}
    finally:
        M._MODEL = None


def main():
    base = M.load_model()
    clean_legacy = legacy_score(copy.deepcopy(base))
    M._MODEL = None
    clean_fixed = {}
    for ctx, kw in CTX.items():
        r = M.estimate_wbgt(**kw)
        clean_fixed[ctx] = {"mean": r["wbgt_mean_c"],
                            "upper80": r["wbgt_upper80_c"],
                            "upper90": r["wbgt_upper90_c"],
                            "variant": r["variant"],
                            "out_of_envelope": r["out_of_envelope"]}
    assert clean_fixed == clean_legacy, (clean_fixed, clean_legacy)

    rows = []
    for name, fn in mutations().items():
        m = copy.deepcopy(base)
        fn(m)
        leg = legacy_score(m)
        crashed = any("crash" in r for r in leg.values())
        harm = any(harmful(leg[c], clean_legacy[c]) for c in CTX)
        fixed = fixed_score(m)
        rows.append({"mutation": name,
                     "legacy": {"contexts": _sanitize(leg),
                                "silently_scored": not crashed,
                                "harmful": harm,
                                "unnamed_crash": crashed},
                     "fixed": fixed})

    result = {
        "benchmark": "artifact-contract 0.4.0: 26 one-field mutations of "
                     "model.json, each scored no-wind (cheap) and with "
                     "wind (cheap_wind)",
        "legacy_column": "labelled in-script reproduction of the 0.3.0 "
                         "scoring path; matched to a live measurement on "
                         "unmodified 0.3.0 code before the fix",
        "harmful_definition": "upper90 drop >= 0.3 C vs clean, or "
                              "upper90 < mean, or upper90 non-finite, or "
                              "upper80 > upper90 (either context)",
        "example": "examples/doha-july-day.csv hottest hour "
                   "2025-07-30T14:00 temp 48.3C rh 9% wind 4.99 m/s "
                   "lat 25.28 doy 211",
        "model_sha256": base["sha256"],
        "model_fingerprint": base["sha256"][:16],
        "clean": clean_fixed,
        "clean_identical_legacy_vs_fixed": True,
        "legacy_silently_scored": sum(r["legacy"]["silently_scored"]
                                      for r in rows),
        "legacy_harmful": sum(r["legacy"]["harmful"] for r in rows),
        "legacy_unnamed_crashes": sum(r["legacy"]["unnamed_crash"]
                                      for r in rows),
        "fixed_refused_total": sum(r["fixed"]["refused"] for r in rows),
        "fixed_schema_refused": sum(r["fixed"].get("by") == "schema"
                                    for r in rows),
        "fixed_checksum_refused": sum(r["fixed"].get("by") == "checksum"
                                      for r in rows),
        "rows": rows,
    }
    out = os.path.join(ROOT, "docs", "artifact-integrity.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    print(f"clean no_wind mean={clean_fixed['no_wind']['mean']} "
          f"upper90={clean_fixed['no_wind']['upper90']} | "
          f"wind mean={clean_fixed['wind']['mean']} "
          f"upper90={clean_fixed['wind']['upper90']}")
    print(f"legacy 0.3.0 silently scored {result['legacy_silently_scored']}/26, "
          f"harmful {result['legacy_harmful']}, "
          f"unnamed crashes {result['legacy_unnamed_crashes']}")
    print(f"fixed 0.4.0 refused {result['fixed_refused_total']}/26 by field "
          f"name (schema {result['fixed_schema_refused']} + checksum "
          f"{result['fixed_checksum_refused']})")
    print(f"model fingerprint {result['model_fingerprint']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
