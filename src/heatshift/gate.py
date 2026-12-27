"""CI heat-safety gate (0.6.0): baseline vs candidate plan scenario.

The single-plan `audit` cannot see a *config* regression: weakening the
bound (upper90 -> mean), the workload class, acclimatization, clothing
adjustment or jurisdiction makes stop-work hours disappear and planned
work minutes rise, while audit still exits 0 (measured on 0.5.0: Doha
example 255 -> 465 work min, stop hours [16,17,18,19] -> [], audit 0).
The gate plans both scenarios on identical hours and fails by name when
protection weakens or exposure/stop-hours/peak regress beyond thresholds.
"""
from __future__ import annotations

import json

from .optimizer import InputContractError, plan_day
from .policy import CLOTHING

_PARAM_KEYS = {"workload", "acclimatized", "clothing", "jurisdiction",
               "span_hours", "acclim_day", "new_worker", "month", "day",
               "bound", "earliest_start", "latest_end"}
_DEFAULTS = {"workload": "moderate", "acclimatized": True,
             "clothing": "work_clothes", "jurisdiction": "generic",
             "span_hours": 11, "acclim_day": None, "new_worker": True,
             "month": 7, "day": 15, "bound": "upper90",
             "earliest_start": 4.0, "latest_end": 22.0}
_BOUND_RANK = {"mean": 0, "upper80": 1, "upper90": 2}
_WORKLOAD_RANK = {"light": 0, "moderate": 1, "heavy": 2, "very_heavy": 3}
# Jurisdictions with a fixed-clock ban and/or WBGT stop protect more than
# generic screening-only; dropping to generic is a weakening by name.
_JURISDICTION_RANK = {"generic": 0, "uae": 1, "saudi": 1, "qatar": 2}


def load_scenario(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise InputContractError(f"scenario file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise InputContractError(f"scenario {path}: invalid JSON ({exc})") from None
    if not isinstance(data, dict) or set(data) - {"hours", "params"}:
        raise InputContractError(
            f"scenario {path}: expected object with only 'hours' and 'params'")
    hours, params = data.get("hours"), data.get("params", {})
    if not isinstance(hours, list) or not hours:
        raise InputContractError(f"scenario {path}: 'hours' must be a non-empty list")
    if not isinstance(params, dict) or set(params) - _PARAM_KEYS:
        raise InputContractError(
            f"scenario {path}: unknown params {sorted(set(params) - _PARAM_KEYS)}")
    merged = {**_DEFAULTS, **params}
    return hours, merged


def _weakenings(base, cand):
    out = []
    if _BOUND_RANK.get(cand["bound"], -1) < _BOUND_RANK.get(base["bound"], -1):
        out.append(f"bound weakened {base['bound']}->{cand['bound']} "
                   "(planning against a lower WBGT estimate)")
    if _WORKLOAD_RANK.get(cand["workload"], -1) < _WORKLOAD_RANK.get(base["workload"], -1):
        out.append(f"workload lightened {base['workload']}->{cand['workload']}")
    if base["acclimatized"] is False and cand["acclimatized"] is True:
        out.append("acclimatized false->true (less protective limits)")
    if CLOTHING.get(cand["clothing"], 0) < CLOTHING.get(base["clothing"], 0):
        out.append(f"clothing adjustment dropped {base['clothing']}->{cand['clothing']}")
    if _JURISDICTION_RANK.get(cand["jurisdiction"], -1) < \
            _JURISDICTION_RANK.get(base["jurisdiction"], -1):
        out.append(f"jurisdiction weakened {base['jurisdiction']}->{cand['jurisdiction']}")
    if base["acclim_day"] is not None and cand["acclim_day"] is None:
        out.append(f"acclimatization ramp removed (day {base['acclim_day']}->none)")
    return out


def compare_scenarios(base_hours, base_params, cand_hours, cand_params, *,
                      max_exposure_increase_pct=2.0,
                      max_peak_increase_c=0.5,
                      max_stop_hours_increase=0,
                      allow_protective_change=False):
    if base_hours != cand_hours:
        raise InputContractError(
            "baseline and candidate hours differ; the gate compares plan "
            "configurations on identical hours only")
    for field in ("month", "day"):
        if base_params[field] != cand_params[field]:
            raise InputContractError(
                f"baseline and candidate {field} differ "
                f"({base_params[field]} vs {cand_params[field]}); same day only")
    base = plan_day(base_hours, **base_params)
    cand = plan_day(cand_hours, **cand_params)
    violations = []
    if not allow_protective_change:
        violations += [f"protective change: {w}"
                       for w in _weakenings(base_params, cand_params)]
    b_exp = base["heat_exposure_degree_minutes_above25"]
    c_exp = cand["heat_exposure_degree_minutes_above25"]
    if b_exp > 0 and c_exp > b_exp * (1 + max_exposure_increase_pct / 100.0):
        violations.append(
            f"heat exposure {b_exp:.1f}->{c_exp:.1f} degree-min "
            f"(+{(c_exp / b_exp - 1) * 100:.1f}% > {max_exposure_increase_pct}%)")
    if cand["peak_wbgt_eff_c"] > base["peak_wbgt_eff_c"] + max_peak_increase_c:
        violations.append(
            f"peak WBGT eff {base['peak_wbgt_eff_c']}->{cand['peak_wbgt_eff_c']}C "
            f"(> +{max_peak_increase_c}C)")
    if len(cand["stop_work_hours"]) > len(base["stop_work_hours"]) + max_stop_hours_increase:
        violations.append(
            f"stop-work hours {base['stop_work_hours']}->{cand['stop_work_hours']}")
    return {"passed": not violations, "violations": violations,
            "baseline": {k: base[k] for k in
                         ("work_minutes", "heat_exposure_degree_minutes_above25",
                          "peak_wbgt_eff_c", "stop_work_hours", "bound_used")},
            "candidate": {k: cand[k] for k in
                          ("work_minutes", "heat_exposure_degree_minutes_above25",
                           "peak_wbgt_eff_c", "stop_work_hours", "bound_used")}}
