#!/usr/bin/env python3
"""Train HeatShift cheap-input WBGT estimators and evaluate honestly.

Data: Open-Meteo archive (ERA5-based, CC BY 4.0) hourly 2019-2025 for 16
hot-climate cities, cached as JSON in --data-dir (see scripts/fetch_data.py).
Reference WBGT is computed from full variables (physics.reference_wbgt);
it is a physics estimate, not instrument truth, and is labelled as such.

Splits (no leakage of the decision rule into training):
  train      12 cities, 2019-2023
  conformal  same 12 cities, 2024 (residual quantiles only)
  test_time  same 12 cities, 2025
  test_city  4 held-out cities (Aden, Baghdad, Dhaka, Seville), 2019-2025
Also: leave-one-city-out over the 12 training cities (2019-2023), ablations,
and a policy backtest (optimizer vs fixed-clock policies) on held-out cities
in Jun-Sep 2024-2025, decided on predicted upper90, scored on reference.
Only daytime working hours 03:00-22:00 with temp >= 20 C are scored, because
that is the decision envelope; night/cold hours would flatter the metrics.
"""
import argparse, json, math, os, sys
from datetime import datetime

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from heatshift.features import base_features, expand, wind_features
from heatshift.physics import reference_wbgt, shade_wbgt_baseline, simplified_wbgt_abm, solar_zenith_deg
from heatshift.optimizer import plan_day
from heatshift.policy import allowed_fraction

CITIES = {  # name: (lat, lon)
    "Doha": (25.2854, 51.5310), "Dubai": (25.2048, 55.2708), "Riyadh": (24.7136, 46.6753),
    "Jeddah": (21.4858, 39.1925), "Kuwait_City": (29.3759, 47.9774), "Muscat": (23.5880, 58.3829),
    "Aden": (12.7855, 45.0187), "Sanaa": (15.3694, 44.1910), "Cairo": (30.0444, 31.2357),
    "Baghdad": (33.3152, 44.3661), "Karachi": (24.8608, 67.0011), "Delhi": (28.6139, 77.2090),
    "Dhaka": (23.8103, 90.4125), "Bangkok": (13.7563, 100.5018), "Phoenix": (33.4484, -112.0740),
    "Seville": (37.3891, -5.9845),
}
HELD_OUT = ["Aden", "Baghdad", "Dhaka", "Seville"]
TRAIN_CITIES = [c for c in CITIES if c not in HELD_OUT]


def load_city(data_dir, name):
    with open(os.path.join(data_dir, name + ".json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    h = raw["hourly"]
    lat = CITIES[name][0]
    rows = []
    for i, t in enumerate(h["time"]):
        temp, rh = h["temperature_2m"][i], h["relative_humidity_2m"][i]
        wind, solar = h["wind_speed_10m"][i], h["shortwave_radiation"][i]
        if None in (temp, rh, wind, solar):
            continue
        dt = datetime.fromisoformat(t)
        if not (3 <= dt.hour <= 22) or temp < 20:
            continue
        direct = h["direct_radiation"][i] or 0.0
        diffuse = h["diffuse_radiation"][i] or 0.0
        fdb = direct / solar if solar > 1 else 0.0
        zen = solar_zenith_deg(lat, dt.timetuple().tm_yday, dt.hour)
        ref = reference_wbgt(temp, rh, wind, solar, fdb, zen)["wbgt_c"]
        rows.append(dict(city=name, year=dt.year, month=dt.month, day=dt.day, hour=dt.hour,
                         doy=dt.timetuple().tm_yday, temp=temp, rh=rh, wind=wind, solar=solar,
                         lat=lat, ref=ref, date=t[:10],
                         feat=base_features(temp, rh, dt.hour, dt.timetuple().tm_yday, lat),
                         feat_wind=base_features(temp, rh, dt.hour, dt.timetuple().tm_yday, lat)
                         + wind_features(temp, rh, dt.hour, dt.timetuple().tm_yday, lat, wind)))
    return rows


def design(rows, with_wind):
    F = np.array([r["feat_wind"] if with_wind else r["feat"] for r in rows], dtype=float)
    n, d = F.shape
    iu = np.triu_indices(d)
    quad = (F[:, iu[0]] * F[:, iu[1]]) / 10.0
    return np.hstack([np.ones((n, 1)), F, quad])


def ridge_fit(X, y, lam=30.0, w=None):
    # Standardise non-intercept columns for conditioning; fold back after.
    mu, sd = X.mean(0), X.std(0)
    mu[0], sd[0] = 0.0, 1.0
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    if w is not None:
        sw = np.sqrt(w)
        Z, y = Z * sw[:, None], y * sw
    A = Z.T @ Z + lam * np.eye(Z.shape[1])
    A[0, 0] -= lam
    w = np.linalg.solve(A, Z.T @ y)
    coef = w / sd
    coef[0] = w[0] - float(np.sum(w[1:] * mu[1:] / sd[1:]))
    return coef


def metrics(y, p):
    err = p - y
    return dict(n=int(len(y)), mae=round(float(np.mean(np.abs(err))), 3),
                rmse=round(float(np.sqrt(np.mean(err**2))), 3),
                bias=round(float(np.mean(err)), 3),
                p90_abs_err=round(float(np.quantile(np.abs(err), 0.9)), 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-model", default="src/heatshift/data/model.json")
    ap.add_argument("--out-eval", default="docs/evaluation.json")
    args = ap.parse_args()

    all_rows = {c: load_city(args.data_dir, c) for c in CITIES}
    train = [r for c in TRAIN_CITIES for r in all_rows[c] if r["year"] <= 2023]
    conf = [r for c in TRAIN_CITIES for r in all_rows[c] if r["year"] == 2024]
    test_time = [r for c in TRAIN_CITIES for r in all_rows[c] if r["year"] == 2025]
    test_city = [r for c in HELD_OUT for r in all_rows[c]]
    print({k: len(v) for k, v in dict(train=train, conf=conf, test_time=test_time, test_city=test_city).items()})

    variants, evaluation = {}, {"splits": {}, "variants": {}}
    for name, with_wind in [("cheap", False), ("cheap_wind", True)]:
        Xtr, ytr = design(train, with_wind), np.array([r["ref"] for r in train])
        coef = ridge_fit(Xtr, ytr, w=np.where(ytr >= 28, 3.0, 1.0))
        pred_conf = design(conf, with_wind) @ coef
        resid_conf = np.array([r["ref"] for r in conf]) - pred_conf
        q80, q90 = float(np.quantile(resid_conf, 0.80)), float(np.quantile(resid_conf, 0.90))
        regimes = {}
        for rname, lo, hi in [("pred_lt25", -99, 25), ("pred_25_28", 25, 28), ("pred_ge28", 28, 99)]:
            m = (pred_conf >= lo) & (pred_conf < hi)
            # Safety floor: regime bound never narrower than the global bound
            # (unfloored regime worsened +wind danger-zone coverage; see
            # docs/conformal-bound.json).
            regimes[rname] = {"q80": round(max(q80, float(np.quantile(resid_conf[m], 0.80))), 3),
                              "q90": round(max(q90, float(np.quantile(resid_conf[m], 0.90))), 3),
                              "n_conf": int(m.sum())}
        variants[name] = {
            "coef": [round(float(c), 6) for c in coef],
            "conformal_residual_quantiles": {"q80": round(q80, 3), "q90": round(q90, 3)},
            "conformal_by_regime": regimes,
            "envelope": {"temp_min": 20, "temp_max": 55, "rh_min": 0, "rh_max": 100},
        }
        ev = {}
        for split, rows in [("test_time_2025", test_time), ("test_heldout_cities", test_city)]:
            y = np.array([r["ref"] for r in rows])
            p = design(rows, with_wind) @ coef
            ev[split] = metrics(y, p)
            q90r = np.array([regimes["pred_lt25" if v < 25 else "pred_25_28" if v < 28 else "pred_ge28"]["q90"] for v in p])
            q80r = np.array([regimes["pred_lt25" if v < 25 else "pred_25_28" if v < 28 else "pred_ge28"]["q80"] for v in p])
            ev[split]["upper90_coverage"] = round(float(np.mean(y <= p + q90r)), 4)
            ev[split]["upper80_coverage"] = round(float(np.mean(y <= p + q80r)), 4)
            # Danger-zone subset: reference WBGT >= 28 (where decisions bite)
            mask = y >= 28
            ev[split]["danger_zone_ref_ge28"] = metrics(y[mask], p[mask])
            ev[split]["danger_zone_upper90_coverage"] = round(float(np.mean(y[mask] <= p[mask] + q90r[mask])), 4)
        evaluation["variants"][name] = ev
        print(name, json.dumps(ev, indent=1))

    # Baselines on the same held-out cities
    for bname, fn in [("simplified_wbgt_abm", lambda r: simplified_wbgt_abm(r["temp"], r["rh"])),
                      ("shade_globe_equals_air", lambda r: shade_wbgt_baseline(r["temp"], r["rh"]))]:
        y = np.array([r["ref"] for r in test_city])
        p = np.array([fn(r) for r in test_city])
        evaluation.setdefault("baselines_heldout_cities", {})[bname] = metrics(y, p)
        mask = y >= 28
        evaluation["baselines_heldout_cities"][bname]["danger_zone"] = metrics(y[mask], p[mask])
    print("baselines", evaluation["baselines_heldout_cities"])

    # Leave-one-city-out (cheap variant, train years)
    loco = {}
    for city in TRAIN_CITIES:
        tr = [r for c in TRAIN_CITIES if c != city for r in all_rows[c] if r["year"] <= 2023]
        te = [r for r in all_rows[city] if r["year"] >= 2024]
        coef = ridge_fit(design(tr, False), np.array([r["ref"] for r in tr]))
        loco[city] = metrics(np.array([r["ref"] for r in te]), design(te, False) @ coef)
    evaluation["leave_one_city_out_cheap"] = loco
    evaluation["loco_mae_mean"] = round(float(np.mean([v["mae"] for v in loco.values()])), 3)
    evaluation["loco_mae_max"] = round(float(np.max([v["mae"] for v in loco.values()])), 3)
    print("LOCO mae mean/max", evaluation["loco_mae_mean"], evaluation["loco_mae_max"])

    # Policy backtest: held-out cities, Jun-Sep 2024-2025, moderate workload.
    # Decisions use predicted upper90 (cheap); scoring uses reference WBGT.
    policies = {"optimizer_upper90_cheap": [], "optimizer_upper90_cheap_wind": [],
                "fixed_06_14": [], "fixed_midday_ban_split": []}
    for city in HELD_OUT:
        by_date = {}
        for r in all_rows[city]:
            if r["year"] >= 2024 and 6 <= r["month"] <= 9:
                by_date.setdefault(r["date"], []).append(r)
        for date, rows in sorted(by_date.items()):
            rows.sort(key=lambda r: r["hour"])
            if len(rows) < 14:
                continue
            def make_hours(with_wind):
                var = variants["cheap_wind" if with_wind else "cheap"]
                pred = design(rows, with_wind) @ np.array(var["coef"])
                reg = var["conformal_by_regime"]
                out = []
                for r, p in zip(rows, pred):
                    rn = "pred_lt25" if p < 25 else "pred_25_28" if p < 28 else "pred_ge28"
                    out.append(dict(hour=r["hour"], wbgt_mean_c=float(p),
                                    wbgt_upper80_c=float(p + reg[rn]["q80"]),
                                    wbgt_upper90_c=float(p + reg[rn]["q90"])))
                return out
            hours = make_hours(False)
            hours_wind = make_hours(True)
            ref_by_hour = {r["hour"]: r["ref"] for r in rows}
            month, day = rows[0]["month"], rows[0]["day"]
            plan = plan_day(hours, workload="moderate", jurisdiction="qatar",
                            month=month, day=day, bound="upper90")
            plan_wind = plan_day(hours_wind, workload="moderate", jurisdiction="qatar",
                                 month=month, day=day, bound="upper90")
            def score(slots):
                # slots: {hour: work_fraction}; violation = worked beyond the
                # allocation the *reference* WBGT supports that hour.
                work = viol = 0.0
                for h, frac in slots.items():
                    if h not in ref_by_hour:
                        continue
                    supported = allowed_fraction(ref_by_hour[h], "moderate", True)
                    if 10 <= h < 15.5:  # Qatar ban window applies to all policies
                        supported = 0.0
                    work += frac * 60
                    viol += max(0.0, frac - supported) * 60
                return work, viol
            policies["optimizer_upper90_cheap"].append(score({s["hour"]: s["work_fraction"] for s in plan["slots"]}))
            policies["optimizer_upper90_cheap_wind"].append(score({s["hour"]: s["work_fraction"] for s in plan_wind["slots"]}))
            policies["fixed_06_14"].append(score({h: 1.0 for h in range(6, 14)}))
            split = {h: 1.0 for h in list(range(5, 10)) + list(range(16, 20))}
            policies["fixed_midday_ban_split"].append(score(split))
    bt = {}
    for name, vals in policies.items():
        arr = np.array(vals)
        bt[name] = dict(days=int(len(arr)),
                        mean_work_minutes=round(float(arr[:, 0].mean()), 1),
                        mean_violation_minutes=round(float(arr[:, 1].mean()), 1),
                        mean_supported_minutes=round(float((arr[:, 0] - arr[:, 1]).mean()), 1),
                        pct_days_any_violation=round(float(np.mean(arr[:, 1] > 0) * 100), 1))
    evaluation["policy_backtest_heldout_cities_jun_sep_2024_2025_moderate_qatar_rules"] = bt
    print("policy backtest", json.dumps(bt, indent=1))

    evaluation["splits"] = dict(train=len(train), conformal=len(conf),
                                test_time=len(test_time), test_city=len(test_city),
                                train_cities=TRAIN_CITIES, held_out_cities=HELD_OUT)
    evaluation["reference_note"] = ("Reference WBGT is a physics estimate (Stull wet-bulb + "
        "Dimiceli-Piltz globe) from ERA5-based Open-Meteo variables, not instrument truth.")
    model = {"variants": variants,
             "trained_on": "Open-Meteo archive hourly 2019-2023, 12 cities; conformal 2024",
             "reference": evaluation["reference_note"]}
    os.makedirs(os.path.dirname(args.out_model), exist_ok=True)
    with open(args.out_model, "w", encoding="utf-8") as fh:
        json.dump(model, fh)
    os.makedirs(os.path.dirname(args.out_eval), exist_ok=True)
    with open(args.out_eval, "w", encoding="utf-8") as fh:
        json.dump(evaluation, fh, indent=2)
    print("wrote", args.out_model, args.out_eval)


if __name__ == "__main__":
    main()
