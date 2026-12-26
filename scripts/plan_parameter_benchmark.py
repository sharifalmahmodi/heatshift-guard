"""Plan-parameter contract benchmark (0.5.0): 28 invalid schedule values.

Legacy column was measured LIVE on the unmodified 0.4.0 code on
2026-12-26 before the fix (Doha example day, Qatar rules, plus a mild
26 C upper-90 day where the ban/ramp are the only blockers) and is
recorded verbatim below; it is not re-run, because the fixed code
refuses these inputs. Fixed column runs the real current plan_day and
must refuse every case by field name. Clean controls must be unchanged.

Offline, standard library only. Writes docs/plan-parameter.json.
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from heatshift.cli import _hours_from_csv  # noqa: E402
from heatshift.optimizer import InputContractError, plan_day  # noqa: E402

MILD = [{"hour": h, "wbgt_mean_c": 25.0, "wbgt_upper80_c": 25.5,
         "wbgt_upper90_c": 26.0} for h in range(24)]

# name -> (kwargs, legacy outcome measured live on 0.4.0, harmful)
CASES = {
    "acclim_day=0": ({"acclim_day": 0},
                     "plan 615 work min on mild day (ramp removed; day 1 = 132)", True),
    "acclim_day=-1": ({"acclim_day": -1}, "plan, ramp removed", True),
    "acclim_day=2.5": ({"acclim_day": 2.5},
                       "plan capped at 330 (fractional ramp day)", True),
    "acclim_day=True": ({"acclim_day": True}, "plan as day 1", False),
    "acclim_day='1'": ({"acclim_day": "1"}, "unnamed TypeError", False),
    "acclim_day=nan": ({"acclim_day": float("nan")}, "plan, ramp removed", True),
    "month=13": ({"month": 13},
                 "plan with 285 work min in midday ban slots (clean: 60 in the 15:00 edge slot)", True),
    "month=0": ({"month": 0}, "plan, ban disabled", True),
    "month=7.5": ({"month": 7.5}, "plan, ban disabled", True),
    "month=True": ({"month": True}, "plan as January, ban disabled", True),
    "month='7'": ({"month": "7"}, "unnamed TypeError", False),
    "day=0": ({"day": 0}, "plan accepted", False),
    "day=32": ({"day": 32}, "plan accepted (July 32)", False),
    "month=2,day=30": ({"month": 2, "day": 30}, "plan accepted (Feb 30)", False),
    "day='30'": ({"day": "30"}, "unnamed TypeError", False),
    "earliest_start=-1": ({"earliest_start": -1},
                          "Doha plan 465 work min from 00:00 (clean 255)", True),
    "earliest_start=24": ({"earliest_start": 24},
                          "unnamed TypeError (best is None)", False),
    "earliest_start=4.9": ({"earliest_start": 4.9}, "plan, truncated to 4", False),
    "earliest_start='4'": ({"earliest_start": "4"}, "plan, string coerced", False),
    "latest_end=25": ({"latest_end": 25},
                      "Doha plan 315 work min to 24:00 (clean 255)", True),
    "latest_end=22.9": ({"latest_end": 22.9}, "plan, truncated to 22", False),
    "window_20_22_span11": ({"earliest_start": 20, "latest_end": 22},
                            "unnamed TypeError (best is None)", False),
    "acclimatized='false'": ({"acclimatized": "false"},
                             "plan 615 work min (truthy string; False = 495)", True),
    "acclimatized=0": ({"acclimatized": 0}, "plan as unacclimatized", False),
    "new_worker='false'": ({"new_worker": "false", "acclim_day": 1},
                           "plan 132 (truthy string; returning ramp = 330)", False),
    "hours=[]": ({"_hours": []}, "zero-work plan sheet produced", True),
    "hours=None": ({"_hours": None}, "unnamed TypeError", False),
    "hours='x'": ({"_hours": "x"}, "refused, but as an hour-field error", False),
}


def main():
    doha, _ = _hours_from_csv(
        os.path.join(ROOT, "examples", "doha-july-day.csv"), 25.28)
    clean_doha = plan_day(doha, jurisdiction="qatar", month=7, day=30)
    clean_mild = plan_day(MILD, jurisdiction="qatar", month=7, day=30)
    controls = {
        "doha_qatar_work_minutes": clean_doha["work_minutes"],
        "doha_span": [clean_doha["start_hour"], clean_doha["end_hour"]],
        "mild_qatar_work_minutes": clean_mild["work_minutes"],
        "feb29_valid": plan_day(MILD, month=2, day=29)["work_minutes"] > 0,
        "acclim_day_30_valid": plan_day(
            MILD, acclim_day=30, month=7, day=30)["work_minutes"] > 0,
        "full_window_valid": plan_day(
            MILD, earliest_start=0, latest_end=24,
            month=7, day=30)["work_minutes"] > 0,
    }
    rows, refused = {}, 0
    for name, (kw, legacy, harmful) in CASES.items():
        kw = dict(kw)
        hours = kw.pop("_hours", MILD)
        args = {"jurisdiction": "qatar", "month": 7, "day": 30}
        args.update(kw)
        try:
            plan_day(hours, **args)
            fixed = "ACCEPTED (contract failure)"
        except InputContractError as exc:
            refused += 1
            fixed = f"refused: {exc}"
        rows[name] = {"legacy_0_4_0_measured_live": legacy,
                      "harmful": harmful, "fixed": fixed}
        print(f"{name:24s} legacy: {legacy}  ->  {fixed[:90]}")
    summary = {
        "cases": len(CASES), "refused_by_name": refused,
        "legacy_silently_accepted": 21, "legacy_unnamed_crashes": 6,
        "legacy_harmful": sum(1 for v in CASES.values() if v[2]),
        "controls": controls,
    }
    print(json.dumps(summary, indent=2))
    out = {"benchmark": "plan-parameter contract (0.5.0)",
           "legacy_note": "legacy outcomes measured live on unmodified "
                          "0.4.0, 2026-12-26, before the fix; recorded, "
                          "not re-run",
           "summary": summary, "cases": rows}
    path = os.path.join(ROOT, "docs", "plan-parameter.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    assert refused == len(CASES), "every invalid case must be refused"
    assert controls["doha_qatar_work_minutes"] == 255.0
    assert controls["mild_qatar_work_minutes"] == 615.0
    print("wrote", path)


if __name__ == "__main__":
    main()
