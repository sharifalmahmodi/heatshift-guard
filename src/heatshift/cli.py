"""HeatShift CLI: estimate | plan | audit | model-info. Zero dependencies."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import date

from .gate import compare_scenarios, load_scenario
from .model import estimate_wbgt, load_model
from .optimizer import InputContractError, plan_day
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
    """Parse one day of hourly readings. Identity is strict (0.3.0):
    duplicate hours, multi-date files, sub-hourly timestamps and
    fractional hours are refused by name — never silently collapsed,
    because a cooler duplicate could erase a dangerous hour. Header
    identity is strict too (0.8.0): duplicate columns are refused by
    name, because DictReader is last-wins and a calm second temp_c
    column silently overwrote a 48 C first column in 0.7.0."""
    hours, meta_date, seen = [], None, set()
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames or []
        seen_cols, dup_cols = set(), []
        for col in fields:
            if col in seen_cols and col not in dup_cols:
                dup_cols.append(col)
            seen_cols.add(col)
        if dup_cols:
            raise ValueError(
                f"CSV duplicate column(s) {dup_cols}: each column may "
                "appear once; a repeated column would silently "
                "overwrite the earlier readings")
        for col in ("temp_c", "rh_pct"):
            if col not in fields:
                raise ValueError(f"CSV missing required column {col!r}")
        if not ({"time", "timestamp", "hour"} & set(fields)):
            raise ValueError("CSV needs a 'time'/'timestamp' or 'hour' column")
        for lineno, row in enumerate(reader, start=2):
            ts = row.get("time") or row.get("timestamp") or ""
            if ts and "T" in ts:
                d = date.fromisoformat(ts[:10])
                clock = ts[11:]
                parts = clock.split(":")
                hour = int(parts[0])
                minute = int(parts[1]) if len(parts) > 1 else 0
                second = int(float(parts[2])) if len(parts) > 2 else 0
                if minute or second:
                    raise ValueError(
                        f"line {lineno}: sub-hourly timestamp {ts!r}; "
                        "one reading per whole hour")
                if meta_date is not None and d != meta_date:
                    raise ValueError(
                        f"line {lineno}: date {d} differs from {meta_date}; "
                        "one day per file")
                meta_date = d
            else:
                raw = float(row["hour"])
                if raw != int(raw):
                    raise ValueError(f"line {lineno}: fractional hour {raw!r}")
                hour = int(raw)
                d = meta_date or date.today()
            if not 0 <= hour <= 23:
                raise ValueError(f"line {lineno}: hour {hour} outside [0, 23]")
            if hour in seen:
                raise ValueError(
                    f"line {lineno}: duplicate hour {hour}; duplicates are "
                    "refused, never silently overwritten")
            seen.add(hour)
            try:
                temp = float(row["temp_c"]); rh = float(row["rh_pct"])
                wind = float(row["wind_ms"]) if row.get("wind_ms") else None
            except (TypeError, ValueError):
                raise ValueError(f"line {lineno}: non-numeric temp_c/rh_pct/wind_ms")
            est = estimate_wbgt(temp, rh, hour, d.timetuple().tm_yday, lat, wind)
            hours.append({"hour": hour, **est})
    if not hours:
        raise ValueError("CSV has no data rows")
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

    p = sub.add_parser("gate", help="CI gate: fail if candidate scenario weakens "
                                     "heat protection vs baseline on identical hours")
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--max-exposure-increase-pct", type=float, default=2.0)
    p.add_argument("--max-peak-increase-c", type=float, default=0.5)
    p.add_argument("--max-stop-hours-increase", type=int, default=0)
    p.add_argument("--allow-protective-change", action="store_true",
                   help="do not fail on named protective weakenings (bound/workload/"
                        "acclimatization/clothing/jurisdiction/ramp)")
    p.add_argument("--format", choices=["text", "json"], default="text")

    sub.add_parser("model-info", help="print model provenance and evaluation summary")

    args = ap.parse_args(argv)
    try:
        return _run(args)
    except (InputContractError, ValueError) as exc:
        print(f"heatshift: refused: {exc}", file=sys.stderr)
        return 3


def _run(args):

    if args.cmd == "estimate":
        d = date.fromisoformat(args.date) if args.date else date.today()
        est = estimate_wbgt(args.temp, args.rh, args.hour, d.timetuple().tm_yday,
                            args.lat, args.wind)
        print(json.dumps(est, indent=2))
        return 0

    if args.cmd == "gate":
        bh, bp = load_scenario(args.baseline)
        ch, cp = load_scenario(args.candidate)
        result = compare_scenarios(
            bh, bp, ch, cp,
            max_exposure_increase_pct=args.max_exposure_increase_pct,
            max_peak_increase_c=args.max_peak_increase_c,
            max_stop_hours_increase=args.max_stop_hours_increase,
            allow_protective_change=args.allow_protective_change)
        if args.format == "json":
            print(json.dumps(result, indent=2))
        else:
            b, c = result["baseline"], result["candidate"]
            print(f"heatshift gate: work {b['work_minutes']:.0f}->{c['work_minutes']:.0f} min, "
                  f"exposure {b['heat_exposure_degree_minutes_above25']:.1f}->"
                  f"{c['heat_exposure_degree_minutes_above25']:.1f} degree-min, "
                  f"peak {b['peak_wbgt_eff_c']}->{c['peak_wbgt_eff_c']}C, "
                  f"stop hours {b['stop_work_hours']}->{c['stop_work_hours']}")
            for v in result["violations"]:
                print(f"  VIOLATION: {v}")
            print("GATE PASS" if result["passed"] else "GATE FAIL")
        return 0 if result["passed"] else 1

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
    meta = {"site": args.site, "date": d.isoformat(), "lat": args.lat,
            "model_sha256": load_model()["sha256"]}
    with open(args.csv, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    record = audit_record(plan, meta, sha,
                          model_sha256=meta["model_sha256"])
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
