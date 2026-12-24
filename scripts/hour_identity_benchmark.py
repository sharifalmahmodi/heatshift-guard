"""Hour-identity benchmark (0.3.0): legacy duplicate-hour collapse vs refusal.

Legacy behaviour is reproduced inline (dict keyed by int(hour), last row
wins — the pre-0.3.0 plan_day) on the two real example days, then the
shipped code is shown refusing the same corrupted inputs by name.
Writes docs/hour-identity.json. Rerun: python3 scripts/hour_identity_benchmark.py
"""
import copy, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from heatshift.cli import _hours_from_csv
from heatshift.optimizer import InputContractError, plan_day
from heatshift.policy import allowed_fraction

def legacy_work_minutes(hours):
    by_hour = {int(h["hour"]): h for h in hours}  # pre-0.3.0 collapse
    return sum(allowed_fraction(by_hour[h]["wbgt_upper90_c"], "moderate", True) * 60
               for h in sorted(by_hour))

out = {"days": []}
for f, lat in [("examples/doha-july-day.csv", 25.28), ("examples/aden-july-day.csv", 12.78)]:
    hours, d = _hours_from_csv(f, lat)
    base = plan_day(hours)
    hot = max(hours, key=lambda h: h["wbgt_upper90_c"])
    dup = copy.deepcopy(hot)
    for k in dup:
        if k.startswith("wbgt"):
            dup[k] -= 8.0  # cooler duplicate of the hottest hour, appended last
    legacy_dup = legacy_work_minutes(hours + [dup])
    legacy_clean = legacy_work_minutes(hours)
    try:
        plan_day(hours + [dup]); refusal = None
    except InputContractError as exc:
        refusal = str(exc)
    out["days"].append({
        "file": f, "date": str(d), "hottest_hour": hot["hour"],
        "hottest_upper90_c": hot["wbgt_upper90_c"],
        "clean_plan_work_minutes": base["work_minutes"],
        "clean_stop_work_hours": base["stop_work_hours"],
        "legacy_all_hours_work_clean": legacy_clean,
        "legacy_all_hours_work_cooler_duplicate": legacy_dup,
        "legacy_extra_work_minutes_from_duplicate": legacy_dup - legacy_clean,
        "shipped_refusal": refusal})
    print(out["days"][-1])
with open("docs/hour-identity.json", "w") as fh:
    json.dump(out, fh, indent=2)
print("wrote docs/hour-identity.json")
