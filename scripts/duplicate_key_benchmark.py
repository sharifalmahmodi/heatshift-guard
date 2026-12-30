"""Duplicate-key benchmark (0.8.0 slice): do duplicate keys/columns at
the input doors silently overwrite the first value?

Pre-registered bars (stated before the fix, measured first on 0.7.0):
  B1  CSV duplicate header columns are refused by column name.
      csv.DictReader is last-wins: a file whose first temp_c column
      reads 48 C / 60% RH all day and whose second reads 25 C planned
      as the calm day in 0.7.0 (hour-13 upper90 23.71 C instead of
      43.55 C, 615 work minutes, audit exit 0). Grid: duplicate
      temp_c, rh_pct, hour, time, wind_ms and an unknown column;
      CLI plan and audit on the duplicate-temp_c file exit 3.
  B2  Gate scenario JSON duplicate keys are refused by key name at
      load (InputContractError), CLI gate exit 3: duplicate 'bound'
      inside params, duplicate top-level 'params'/'hours', duplicate
      'wbgt_upper90_c' and duplicate 'hour' inside an hour row.
      json.load is last-wins, so in 0.7.0 an hour row carrying
      wbgt_upper90_c 38.0 then 24.4 loaded as 24.4 and the gate
      passed both sides at 615 work minutes.
  B3  Model artifact JSON duplicate keys are refused by key name at
      load: duplicate 'sha256' (zeroed first), 'trained_on' (fake
      first), 'reference', and a truncated first 'coef' inside
      variants.cheap. In 0.7.0 the collapsed dict validated and the
      embedded checksum verified, so the file on disk was not the
      artifact that was validated. (0.7.0 load_model() took no path;
      the before column reproduces its body -- bare json.load +
      validate_model -- and is labelled as such. From 0.8.0 the real
      load_model(path) door is exercised.)
  B4  Non-standard JSON constants (NaN/Infinity/-Infinity, which
      Python's json accepts but strict JSON forbids) are refused at
      parse naming the constant: NaN in a non-selected bound field
      (wbgt_mean_c while planning on upper90 -- accepted and gate-
      passed in 0.7.0), Infinity earliest_start, -Infinity
      acclim_day, NaN as a model coefficient token.
  B5  Controls unchanged: shipped Aden/Doha plan lines byte-identical
      to 0.7.0, shipped gate pair identical-pass / regressed-fail,
      estimate control identical, a valid CSV with one extra unknown
      column still accepted with identical readings, shipped scenario
      files and model artifact still load.

Writes docs/duplicate-key.json and prints one line per bar.
Exit 0 iff every bar passes.
"""
import inspect
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from heatshift.cli import _hours_from_csv  # noqa: E402
from heatshift.gate import compare_scenarios, load_scenario  # noqa: E402
from heatshift.model import estimate_wbgt, load_model, validate_model  # noqa: E402
from heatshift.optimizer import InputContractError  # noqa: E402

TMP = os.path.join(tempfile.gettempdir(), "heatshift-dupkey")
os.makedirs(TMP, exist_ok=True)
ENV = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}


def write(name, text):
    path = os.path.join(TMP, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def cli(*args):
    r = subprocess.run([sys.executable, "-m", "heatshift", *args],
                       capture_output=True, text=True, env=ENV, cwd=ROOT)
    lines = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode, lines[-1] if lines else ""


out = {}

# --- B1: CSV duplicate header columns ---
csv_cases = [
    ("temp_c", "hour,temp_c,rh_pct,temp_c\n"
     + "".join(f"{h},48,60,25\n" for h in range(24))),
    ("rh_pct", "hour,temp_c,rh_pct,rh_pct\n"
     + "".join(f"{h},40,90,10\n" for h in range(24))),
    ("hour", "hour,temp_c,rh_pct,hour\n"
     + "".join(f"{h},48,60,{h}\n" for h in range(24))),
    ("time", "time,temp_c,rh_pct,time\n"
     + "".join(f"2026-07-15T{h:02d}:00,48,60,2026-07-15T{h:02d}:00\n"
               for h in range(24))),
    ("wind_ms", "hour,temp_c,rh_pct,wind_ms,wind_ms\n"
     + "".join(f"{h},40,50,0.5,8.0\n" for h in range(24))),
    ("note", "hour,temp_c,rh_pct,note,note\n"
     + "".join(f"{h},30,50,a,b\n" for h in range(24))),
]
b1 = []
dup_temp_path = None
for column, text in csv_cases:
    path = write(f"dup_{column}.csv", text)
    if column == "temp_c":
        dup_temp_path = path
    try:
        hours, _ = _hours_from_csv(path, 25.28)
        b1.append({"column": column, "outcome": "accepted_silently",
                   "hour13_upper90_c": hours[13]["wbgt_upper90_c"]})
    except ValueError as exc:
        b1.append({"column": column,
                   "outcome": "refused_by_name" if column in str(exc)
                   else f"refused_unnamed: {exc}"})
hot_path = write("hot.csv", "hour,temp_c,rh_pct\n"
                 + "".join(f"{h},48,60\n" for h in range(24)))
hot_hours, _ = _hours_from_csv(hot_path, 25.28)
plan_exit, plan_line = cli("plan", dup_temp_path, "--lat", "25.28")
audit_exit, _ = cli("audit", dup_temp_path, "--lat", "25.28")
out["B1_csv_duplicate_columns"] = {
    "cases": b1,
    "hot_control_hour13_upper90_c": hot_hours[13]["wbgt_upper90_c"],
    "cli_plan_exit": plan_exit, "cli_plan_last_line": plan_line,
    "cli_audit_exit": audit_exit}
b1_refused = sum(1 for c in b1 if c["outcome"] == "refused_by_name")
b1_ok = b1_refused == len(b1) and plan_exit == 3 and audit_exit == 3

# --- B2: gate scenario duplicate JSON keys ---
baseline_path = os.path.join(ROOT, "examples/ci-gate/baseline.json")
bh, bp = load_scenario(baseline_path)
hours_json = json.dumps(bh)
dup_hour_rows = ",".join(
    '{"hour": %d, "wbgt_mean_c": 24.0, "wbgt_upper80_c": 24.2, '
    '"wbgt_upper90_c": 38.0, "wbgt_upper90_c": 24.4}' % h
    for h in range(24))
same_hour_rows = ",".join(
    '{"hour": %d, "hour": %d, "wbgt_mean_c": 24.0, '
    '"wbgt_upper80_c": 24.2, "wbgt_upper90_c": 24.4}' % (h, h)
    for h in range(24))
gate_cases = [
    ("bound", '{"hours": %s, "params": {"month": 7, "day": 30, '
              '"bound": "upper90", "bound": "mean"}}' % hours_json),
    ("params", '{"hours": %s, "params": {"month": 7, "day": 30, '
               '"bound": "upper90"}, "params": {"month": 7, "day": 30, '
               '"bound": "mean"}}' % hours_json),
    ("hours", '{"hours": %s, "hours": %s, "params": {"month": 7, '
              '"day": 30}}' % (hours_json, hours_json)),
    ("wbgt_upper90_c", '{"hours": [%s], "params": {}}' % dup_hour_rows),
    ("hour", '{"hours": [%s], "params": {}}' % same_hour_rows),
]
b2 = []
dup_bound_path = None
for key, text in gate_cases:
    path = write(f"gate_dup_{key}.json", text)
    if key == "bound":
        dup_bound_path = path
    try:
        ch, cp = load_scenario(path)
        detail = {"bound": cp.get("bound"),
                  "hour13_upper90_c": ch[13].get("wbgt_upper90_c")}
        if key == "wbgt_upper90_c":
            r = compare_scenarios(ch, cp, ch, cp)
            detail["gate_passed_both_sides"] = r["passed"]
            detail["work_minutes"] = r["candidate"]["work_minutes"]
        b2.append({"key": key, "outcome": "accepted_silently", **detail})
    except InputContractError as exc:
        b2.append({"key": key,
                   "outcome": "refused_by_name" if key in str(exc)
                   else f"refused_unnamed: {exc}"})
gate_exit, gate_line = cli("gate", "--baseline", baseline_path,
                           "--candidate", dup_bound_path)
out["B2_gate_duplicate_keys"] = {"cases": b2, "cli_gate_exit": gate_exit,
                                 "cli_gate_last_line": gate_line}
b2_refused = sum(1 for c in b2 if c["outcome"] == "refused_by_name")
b2_ok = b2_refused == len(b2) and gate_exit == 3

# --- B3: model artifact duplicate JSON keys ---
model_text = open(os.path.join(ROOT, "src/heatshift/data/model.json"),
                  encoding="utf-8").read()
model_cases = [
    ("sha256", '{"sha256": "%s", %s' % ("0" * 64, model_text.lstrip()[1:])),
    ("trained_on", '{"trained_on": "FAKE PROVENANCE", %s'
     % model_text.lstrip()[1:]),
    ("reference", '{"reference": "FAKE REFERENCE", %s'
     % model_text.lstrip()[1:]),
    ("coef", model_text.replace('"coef": [', '"coef": [0.0], "coef": [', 1)),
]
load_model_takes_path = "path" in inspect.signature(load_model).parameters
b3 = []
for key, text in model_cases:
    path = write(f"model_dup_{key}.json", text)
    try:
        if load_model_takes_path:
            load_model(path)
        else:  # 0.7.0 door reproduced: bare json.load + validate_model
            with open(path, encoding="utf-8") as fh:
                validate_model(json.load(fh))
        b3.append({"key": key, "outcome": "accepted_silently"})
    except ValueError as exc:
        b3.append({"key": key,
                   "outcome": "refused_by_name" if key in str(exc)
                   else f"refused_unnamed: {exc}"})
out["B3_model_duplicate_keys"] = {
    "door": "load_model(path)" if load_model_takes_path
            else "0.7.0 body reproduced (json.load + validate_model)",
    "cases": b3}
b3_refused = sum(1 for c in b3 if c["outcome"] == "refused_by_name")
b3_ok = b3_refused == len(b3)

# --- B4: non-standard JSON constants ---
const_cases = [
    ("NaN wbgt_mean_c (bound upper90)",
     '{"hours": [{"hour": 13, "wbgt_mean_c": NaN, '
     '"wbgt_upper80_c": 24.2, "wbgt_upper90_c": 24.4}], "params": {}}',
     "scenario"),
    ("Infinity earliest_start",
     '{"hours": %s, "params": {"earliest_start": Infinity}}' % hours_json,
     "scenario"),
    ("-Infinity acclim_day",
     '{"hours": %s, "params": {"acclim_day": -Infinity}}' % hours_json,
     "scenario"),
    ("NaN model coef token",
     re.sub(r'("coef": \[\s*)[-\d.]+', r"\g<1>NaN", model_text, count=1),
     "model"),
]
b4 = []
for label, text, door in const_cases:
    path = write("const_case.json", text)
    try:
        if door == "scenario":
            ch, cp = load_scenario(path)
            r = compare_scenarios(ch, cp, ch, cp)
            b4.append({"case": label, "outcome": "accepted_silently",
                       "gate_passed": r["passed"]})
        elif load_model_takes_path:
            load_model(path)
            b4.append({"case": label, "outcome": "accepted_silently"})
        else:
            with open(path, encoding="utf-8") as fh:
                validate_model(json.load(fh))
            b4.append({"case": label, "outcome": "accepted_silently"})
    except ValueError as exc:
        named = "non-standard" in str(exc) or "constant" in str(exc)
        b4.append({"case": label,
                   "outcome": "refused_naming_constant" if named
                   else f"refused_downstream: {exc}"})
out["B4_nonstandard_constants"] = b4
b4_refused = sum(1 for c in b4 if c["outcome"] == "refused_naming_constant")
b4_ok = b4_refused == len(b4)

# --- B5: controls unchanged (values measured on 0.7.0) ---
_, aden_line = cli("plan", "examples/aden-july-day.csv", "--lat", "12.79")
_, doha_line = cli("plan", "examples/doha-july-day.csv", "--lat", "25.28",
                   "--jurisdiction", "qatar")
ch2, cp2 = load_scenario(os.path.join(ROOT, "examples/ci-gate/regressed.json"))
identical_passes = compare_scenarios(bh, bp, bh, bp)["passed"]
regressed = compare_scenarios(bh, bp, ch2, cp2)
est = estimate_wbgt(48.3, 9, 14, 211, 25.28, 4.99)
extra_col_path = write("extra_col.csv", "hour,temp_c,rh_pct,note\n"
                       + "".join(f"{h},48,60,site-a\n" for h in range(24)))
extra_hours, _ = _hours_from_csv(extra_col_path, 25.28)
out["B5_controls"] = {
    "aden_plan_line": aden_line,
    "doha_plan_line": doha_line,
    "shipped_identical_passes": identical_passes,
    "shipped_regressed_passes": regressed["passed"],
    "shipped_regressed_violations": len(regressed["violations"]),
    "estimate_upper90_c": est["wbgt_upper90_c"],
    "extra_unknown_column_hour13_upper90_c":
        extra_hours[13]["wbgt_upper90_c"],
    "model_sha256_prefix": load_model()["sha256"][:16]}
b5_ok = (
    aden_line == "HeatShift plan site 2025-07-28: 04:00-22:00 span, "
                 "405 work min, peak WBGT eff upper 31.44C, water "
                 "6.75L/worker, stop hours [17]"
    and doha_line == "HeatShift plan site 2025-07-30: 04:00-22:00 span, "
                     "255 work min, peak WBGT eff upper 32.2C, water "
                     "4.25L/worker, stop hours [16, 17, 18, 19]"
    and identical_passes and not regressed["passed"]
    and len(regressed["violations"]) == 4
    and est["wbgt_upper90_c"] == 32.5
    and extra_hours[13]["wbgt_upper90_c"]
        == hot_hours[13]["wbgt_upper90_c"] == 43.55
    and load_model()["sha256"].startswith("a66310242ed22549"))

bars = {"B1": b1_ok, "B2": b2_ok, "B3": b3_ok, "B4": b4_ok, "B5": b5_ok}
out["bars"] = bars
with open(os.path.join(ROOT, "docs/duplicate-key.json"), "w") as fh:
    json.dump(out, fh, indent=2)

print(f"B1 CSV duplicate columns refused by name: {b1_refused}/{len(b1)}, "
      f"CLI plan exit {plan_exit}, audit exit {audit_exit} "
      f"({plan_line}) [{'PASS' if b1_ok else 'FAIL'}]")
print(f"B2 gate duplicate keys refused by name: {b2_refused}/{len(b2)}, "
      f"CLI gate exit {gate_exit} ({gate_line}) "
      f"[{'PASS' if b2_ok else 'FAIL'}]")
print(f"B3 model duplicate keys refused by name: {b3_refused}/{len(b3)} "
      f"via {out['B3_model_duplicate_keys']['door']} "
      f"[{'PASS' if b3_ok else 'FAIL'}]")
print(f"B4 non-standard constants refused naming constant: "
      f"{b4_refused}/{len(b4)} [{'PASS' if b4_ok else 'FAIL'}]")
print(f"B5 controls: aden/doha plan lines identical, shipped gate "
      f"identical={identical_passes} regressed_passes="
      f"{regressed['passed']} violations={len(regressed['violations'])}, "
      f"estimate upper90={est['wbgt_upper90_c']} "
      f"[{'PASS' if b5_ok else 'FAIL'}]")
print("ALL BARS PASS" if all(bars.values()) else "BARS FAILING: "
      + ",".join(k for k, v in bars.items() if not v))
sys.exit(0 if all(bars.values()) else 1)
