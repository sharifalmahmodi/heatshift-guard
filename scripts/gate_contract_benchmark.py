"""Gate-contract benchmark (0.7.0 slice): can the 0.6.0 CI gate be
silently disarmed by its own parameters?

Pre-registered bars (stated before the fix, measured first on 0.6.0):
  B1  Acclimatization-ramp weakenings are named: advancing acclim_day
      (1->5, 2->4), flipping new_worker true->false, and advancing a
      returning worker (day 1->3) on the SAME calendar day must fail
      the gate with an 'acclimatization ramp' violation -- the ramp cap
      is a protective parameter exactly like bound/workload, and only
      outright removal (day->none) was named in 0.6.0. Measured on a
      mild constant-WBGT day (upper90 24.4 C) where exposure/peak/stop
      checks cannot catch it: exposure is 0 on both sides.
  B2  Invalid gate thresholds/flag are refused by name
      (InputContractError naming the field): NaN/+inf/negative/bool/
      string for max_exposure_increase_pct and max_peak_increase_c,
      negative/fractional/bool/string/NaN for
      max_stop_hours_increase, and non-bool allow_protective_change
      ('false' is truthy and would disarm the named-weakening check).
      In 0.6.0 NaN/inf silently disabled the quantitative checks.
  B3  The CLI refuses --max-exposure-increase-pct nan/inf with exit 3
      (argparse type=float happily parses 'nan'/'inf').
  B4  A heat-exposure increase from a zero baseline fails: in 0.6.0
      the relative check was skipped when baseline exposure was 0,
      so 0 -> positive degree-minutes passed whenever the peak rise
      stayed within its threshold.
  B5  Controls unchanged: identical scenarios pass, a ramp
      strengthening (day 5->1) passes, the shipped identical pair
      passes, the shipped regressed pair still fails, and deliberately
      large FINITE thresholds + explicit allow_protective_change=True
      still pass (operator's declared choice, not a silent disarm).

Writes docs/gate-contract.json and prints one line per bar.
Exit 0 iff every bar passes.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from heatshift.gate import compare_scenarios, load_scenario  # noqa: E402
from heatshift.optimizer import InputContractError  # noqa: E402

BASE_PARAMS = {"workload": "moderate", "acclimatized": True,
               "clothing": "work_clothes", "jurisdiction": "generic",
               "span_hours": 11, "acclim_day": None, "new_worker": True,
               "month": 7, "day": 30, "bound": "upper90",
               "earliest_start": 4.0, "latest_end": 22.0}


def mild_hours(upper90=24.4):
    return [{"hour": h, "wbgt_mean_c": upper90 - 0.4,
             "wbgt_upper80_c": upper90 - 0.2,
             "wbgt_upper90_c": upper90} for h in range(24)]


out = {}

# --- B1: ramp-cap weakenings on a mild day (quantitative checks blind) ---
hours = mild_hours()
ramp_cases = [
    ("acclim_day 1->5 (new)", {"acclim_day": 1, "new_worker": True},
     {"acclim_day": 5, "new_worker": True}),
    ("new_worker true->false (day 1)", {"acclim_day": 1, "new_worker": True},
     {"acclim_day": 1, "new_worker": False}),
    ("acclim_day 2->4 (new)", {"acclim_day": 2, "new_worker": True},
     {"acclim_day": 4, "new_worker": True}),
    ("acclim_day 1->3 (returning)", {"acclim_day": 1, "new_worker": False},
     {"acclim_day": 3, "new_worker": False}),
]
b1 = []
for label, bp_extra, cp_extra in ramp_cases:
    bp = {**BASE_PARAMS, **bp_extra}
    cp = {**BASE_PARAMS, **cp_extra}
    r = compare_scenarios(hours, bp, hours, cp)
    named = any("acclimatization ramp" in v for v in r["violations"])
    b1.append({"case": label, "passed": r["passed"], "named": named,
               "work_min": [r["baseline"]["work_minutes"],
                            r["candidate"]["work_minutes"]],
               "exposure": [r["baseline"]["heat_exposure_degree_minutes_above25"],
                            r["candidate"]["heat_exposure_degree_minutes_above25"]],
               "violations": r["violations"]})
out["B1_ramp_weakenings"] = b1
b1_ok = all(not c["passed"] and c["named"] for c in b1)

# --- B2: invalid thresholds / flag refused by name ---
bh, bp = load_scenario(os.path.join(ROOT, "examples/ci-gate/baseline.json"))
ch, cp = load_scenario(os.path.join(ROOT, "examples/ci-gate/regressed.json"))
nan, inf = float("nan"), float("inf")
invalid = []
for field, values in (
        ("max_exposure_increase_pct", [nan, inf, -1.0, True, "2"]),
        ("max_peak_increase_c", [nan, inf, -0.5, False, "0.5"]),
        ("max_stop_hours_increase", [-1, 1.5, True, "0", nan]),
        ("allow_protective_change", ["false", 1, None])):
    for value in values:
        invalid.append((field, value))
b2 = []
for field, value in invalid:
    try:
        r = compare_scenarios(bh, bp, ch, cp, **{field: value})
        b2.append({"field": field, "value": repr(value),
                   "outcome": f"accepted (passed={r['passed']})"})
    except InputContractError as exc:
        b2.append({"field": field, "value": repr(value),
                   "outcome": "refused_by_name" if field in str(exc)
                   else f"refused_unnamed: {exc}"})
    except Exception as exc:  # noqa: BLE001 - record unnamed crashes honestly
        b2.append({"field": field, "value": repr(value),
                   "outcome": f"unnamed_{type(exc).__name__}: {exc}"})
out["B2_invalid_thresholds"] = b2
b2_refused = sum(1 for c in b2 if c["outcome"] == "refused_by_name")
b2_ok = b2_refused == len(b2)

# --- B3: CLI nan/inf thresholds exit 3 ---
env = {**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")}
b3 = []
for value in ("nan", "inf"):
    r = subprocess.run(
        [sys.executable, "-m", "heatshift", "gate",
         "--baseline", "examples/ci-gate/baseline.json",
         "--candidate", "examples/ci-gate/regressed.json",
         "--max-exposure-increase-pct", value,
         "--max-peak-increase-c", value],
        capture_output=True, text=True, env=env, cwd=ROOT)
    b3.append({"value": value, "exit": r.returncode,
               "last_line": (r.stdout + r.stderr).strip().splitlines()[-1]})
out["B3_cli_thresholds"] = b3
b3_ok = all(c["exit"] == 3 for c in b3)

# --- B4: exposure increase from a zero baseline ---
zero_hours = []
for h in range(24):
    upper90 = 24.9 if h < 18 else 25.4
    zero_hours.append({"hour": h, "wbgt_mean_c": upper90 - 0.4,
                       "wbgt_upper80_c": upper90 - 0.2,
                       "wbgt_upper90_c": upper90})
zb = {**BASE_PARAMS, "earliest_start": 4.0, "latest_end": 15.0}
zc = {**BASE_PARAMS, "earliest_start": 12.0, "latest_end": 23.0}
zr = compare_scenarios(zero_hours, zb, zero_hours, zc)
out["B4_zero_baseline_exposure"] = {
    "passed": zr["passed"], "violations": zr["violations"],
    "exposure": [zr["baseline"]["heat_exposure_degree_minutes_above25"],
                 zr["candidate"]["heat_exposure_degree_minutes_above25"]],
    "peak_c": [zr["baseline"]["peak_wbgt_eff_c"],
               zr["candidate"]["peak_wbgt_eff_c"]]}
b4_ok = not zr["passed"]

# --- B5: controls unchanged ---
identical_mild = compare_scenarios(
    hours, {**BASE_PARAMS, "acclim_day": 1},
    hours, {**BASE_PARAMS, "acclim_day": 1})["passed"]
strengthening = compare_scenarios(
    hours, {**BASE_PARAMS, "acclim_day": 5},
    hours, {**BASE_PARAMS, "acclim_day": 1})["passed"]
shipped_identical = compare_scenarios(bh, bp, bh, bp)["passed"]
shipped_regressed = compare_scenarios(bh, bp, ch, cp)
deliberate = compare_scenarios(
    bh, bp, ch, cp, max_exposure_increase_pct=10000.0,
    max_peak_increase_c=100.0, max_stop_hours_increase=24,
    allow_protective_change=True)["passed"]
out["B5_controls"] = {
    "identical_mild_passes": identical_mild,
    "ramp_strengthening_day5_to_day1_passes": strengthening,
    "shipped_identical_passes": shipped_identical,
    "shipped_regressed_passes": shipped_regressed["passed"],
    "shipped_regressed_violations": shipped_regressed["violations"],
    "deliberate_finite_loosening_passes": deliberate}
b5_ok = (identical_mild and strengthening and shipped_identical
         and not shipped_regressed["passed"] and deliberate)

bars = {"B1": b1_ok, "B2": b2_ok, "B3": b3_ok, "B4": b4_ok, "B5": b5_ok}
out["bars"] = bars
with open(os.path.join(ROOT, "docs/gate-contract.json"), "w") as fh:
    json.dump(out, fh, indent=2)

for c in b1:
    print(f"B1 {c['case']}: work {c['work_min'][0]:.0f}->"
          f"{c['work_min'][1]:.0f} min, exposure "
          f"{c['exposure'][0]:.1f}->{c['exposure'][1]:.1f}, "
          f"passed={c['passed']}, ramp named={c['named']}")
print(f"B1 ramp weakenings named+failed: "
      f"{sum(1 for c in b1 if not c['passed'] and c['named'])}/{len(b1)} "
      f"[{'PASS' if b1_ok else 'FAIL'}]")
print(f"B2 invalid thresholds/flag refused by name: {b2_refused}/{len(b2)} "
      f"[{'PASS' if b2_ok else 'FAIL'}]")
for c in b3:
    print(f"B3 CLI thresholds {c['value']}: exit {c['exit']} "
          f"({c['last_line']})")
print(f"B3 CLI nan/inf exit 3: {sum(1 for c in b3 if c['exit'] == 3)}/2 "
      f"[{'PASS' if b3_ok else 'FAIL'}]")
z = out["B4_zero_baseline_exposure"]
print(f"B4 zero-baseline exposure {z['exposure'][0]:.1f}->"
      f"{z['exposure'][1]:.1f} degree-min, peak {z['peak_c'][0]}->"
      f"{z['peak_c'][1]}C, passed={z['passed']} "
      f"[{'PASS' if b4_ok else 'FAIL'}]")
print(f"B5 controls: identical={identical_mild} strengthening="
      f"{strengthening} shipped_identical={shipped_identical} "
      f"shipped_regressed_passes={shipped_regressed['passed']} "
      f"deliberate_finite_loosening={deliberate} "
      f"[{'PASS' if b5_ok else 'FAIL'}]")
print("ALL BARS PASS" if all(bars.values()) else "BARS FAILING: "
      + ",".join(k for k, v in bars.items() if not v))
sys.exit(0 if all(bars.values()) else 1)
