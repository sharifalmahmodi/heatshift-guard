#!/usr/bin/env python3
"""Reproduce docs/conformal-bound.json: global vs regime-only vs
safety-floored regime conformal bounds, shipped coefficients, no refit.

Usage: python scripts/conformal_benchmark.py --data-dir <cached Open-Meteo JSON dir>
Data: scripts/fetch_data.py. Reference WBGT is a physics estimate, not
instrument truth. Splits identical to scripts/train.py.
"""
import argparse, json, os, sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from train import CITIES, HELD_OUT, TRAIN_CITIES, design, load_city  # noqa: E402

BANDS = [("pred_lt25", -99, 25), ("pred_25_28", 25, 28), ("pred_ge28", 28, 99)]


def band_of(p):
    return "pred_lt25" if p < 25 else "pred_25_28" if p < 28 else "pred_ge28"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    here = os.path.dirname(__file__)
    model = json.load(open(os.path.join(here, "..", "src", "heatshift", "data", "model.json")))
    rows = {c: load_city(args.data_dir, c) for c in CITIES}
    conf = [r for c in TRAIN_CITIES for r in rows[c] if r["year"] == 2024]
    splits = {"heldout_cities": [r for c in HELD_OUT for r in rows[c]],
              "test_time_2025": [r for c in TRAIN_CITIES for r in rows[c] if r["year"] == 2025]}
    for name, with_wind in [("cheap", False), ("cheap_wind", True)]:
        var = model["variants"][name]
        coef = np.array(var["coef"]); g = var["conformal_residual_quantiles"]
        pred_conf = design(conf, with_wind) @ coef
        resid = np.array([r["ref"] for r in conf]) - pred_conf
        regime, floored = {}, {}
        for rn, lo, hi in BANDS:
            m = (pred_conf >= lo) & (pred_conf < hi)
            regime[rn] = {"q80": round(float(np.quantile(resid[m], 0.80)), 3),
                          "q90": round(float(np.quantile(resid[m], 0.90)), 3)}
            floored[rn] = {"q80": max(g["q80"], regime[rn]["q80"]),
                           "q90": max(g["q90"], regime[rn]["q90"])}
        print(name, "global", g, "regime", regime, "floored", floored)
        assert floored == {k: {"q80": v["q80"], "q90": v["q90"]}
                           for k, v in var["conformal_by_regime"].items()}, \
            "shipped regimes do not match recomputation"
        for sname, srows in splits.items():
            y = np.array([r["ref"] for r in srows]); p = design(srows, with_wind) @ coef
            dz = y >= 28
            for label, qmap in [("global", None), ("regime_only", regime), ("floored", floored)]:
                q90 = (np.full(len(y), g["q90"]) if qmap is None
                       else np.array([qmap[band_of(v)]["q90"] for v in p]))
                print(f"  {sname} {label}: upper90 {np.mean(y <= p + q90):.4f} "
                      f"danger {np.mean(y[dz] <= p[dz] + q90[dz]):.4f} "
                      f"mean_q90 {q90.mean():.3f}")


if __name__ == "__main__":
    main()
