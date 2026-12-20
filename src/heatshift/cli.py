"""HeatShift CLI: estimate | plan | audit | model-info. Zero dependencies."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import date

from .model import estimate_wbgt, load_model
from .optimizer import plan_day
from .policy import CLOTHING, JURISDICTIONS, WORKLOAD_EXAMPLES
from .report import audit_record, plan_to_csv, render_html


def _add_plan_args(p):
    p.add_argument("--workload", choices=list(WORKLOAD_EXAMPLES), default="moderate")
    p.add_argument("--unacclimatized", action="store_true")
    p.add_argument("--clothing", choices=list(CLOTHING), default="work_clothes")
    p.add_argument("--jurisdiction", choices=list(JURISDICTIONS), default="generic")
    p.add_argument("--span-hours", type=int, default=11)
    p.add_argument("--acclim-day", type=int, default=None,
                   help="day number in acclimatization ramp (1-based)")
    p.add_argument("--returning-worker", action="store_true")
    p.add_argument("--bound", choices=["mean", "upper80", "upper90"], default="upper90")


def _hours_from_csv(path, lat):
    hours, meta_date = [], None
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            # Accept either ISO timestamp or bare hour column.
            ts = row.get("time") or row.get("timestamp") or ""
            if ts and "T" in ts:
                d = date.fromisoformat(ts[:10])
                hour = int(ts[11:13])
                meta_date = d
            else:
                hour = int(float(row["hour"]))
                d = meta_date or date.today()
            est = estimate_wbgt(float(row["temp_c"]), float(row["rh_pct"]), hour,
                                d.timetuple().tm_yday, lat,
                                float(row["wind_ms"]) if row.get("wind_ms") else None)
            hours.append({"hour": hour, **est})
    return hours, meta_date


def main(argv=None):
    ap = argparse.ArgumentParser(prog="heatshift", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("estimate", help="estimate WBGT from cheap inputs")
    p.add_argument("--temp", type=float, required=True)
    p.add_argument("--rh", type=float, required=True)
    p.add_argument("--hour", type=float, default=13)
    p.add_argument("--lat", type=float, default=25.28)
    p.add_argument("--date", default=None)
    p.add_argument("--wind", type=float, default=None)

    p = sub.add_parser("plan", help="plan a safe shift from an hourly CSV")
    p.add_argument("csv")
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--site", default="site")
    p.add_argument("--html", default=None)
    p.add_argument("--json", default=None)
    p.add_argument("--csv-out", default=None)
    _add_plan_args(p)

    p = sub.add_parser("audit", help="like plan, but exit 2 if any stop-work hour "
                                     "falls inside the recommended span (CI gate)")
    p.add_argument("csv")
    p.add_argument("--lat", type=float, required=True)
    p.add_argument("--site", default="site")
    p.add_argument("--html", default=None)
    p.add_argument("--json", default=None)
    _add_plan_args(p)

    sub.add_parser("model-info", help="print model provenance and evaluation summary")

    args = ap.parse_args(argv)

    if args.cmd == "estimate":
        d = date.fromisoformat(args.date) if args.date else date.today()
        est = estimate_wbgt(args.temp, args.rh, args.hour, d.timetuple().tm_yday,
                            args.lat, args.wind)
        print(json.dumps(est, indent=2))
        return 0

    if args.cmd == "model-info":
        model = load_model()
        print(json.dumps({k: v for k, v in model.items() if k != "variants"}, indent=2))
        for name, v in model["variants"].items():
            print(name, "coefficients:", len(v["coef"]),
                  "conformal:", v["conformal_residual_quantiles"])
        return 0

    hours, meta_date = _hours_from_csv(args.csv, args.lat)
    d = meta_date or date.today()
    plan = plan_day(hours, workload=args.workload, acclimatized=not args.unacclimatized,
                    clothing=args.clothing, jurisdiction=args.jurisdiction,
                    span_hours=args.span_hours, acclim_day=args.acclim_day,
                    new_worker=not args.returning_worker, month=d.month, day=d.day,
                    bound=args.bound)
    meta = {"site": args.site, "date": d.isoformat(), "lat": args.lat}
    with open(args.csv, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    record = audit_record(plan, meta, sha)
    print(f"HeatShift plan {meta['site']} {meta['date']}: "
          f"{plan['start_hour']:02d}:00-{plan['end_hour']:02d}:00 span, "
          f"{plan['work_minutes']:.0f} work min, peak WBGT eff upper "
          f"{plan['peak_wbgt_eff_c']}C, water {plan['hydration_litres_per_worker']}L/worker, "
          f"stop hours {plan['stop_work_hours']}")
    if getattr(args, "html", None):
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(render_html(plan, meta))
    if getattr(args, "json", None):
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=2)
    if getattr(args, "csv_out", None):
        with open(args.csv_out, "w", encoding="utf-8") as fh:
            fh.write(plan_to_csv(plan))
    if args.cmd == "audit" and plan["stop_work_hours"]:
        print("AUDIT FAIL: stop-work hours inside span", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
