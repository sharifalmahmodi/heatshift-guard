"""Occupational heat policy: screening criteria, clothing, acclimatization,
jurisdiction stop rules, hydration.

Screening criteria are the ACGIH heat-stress TLV (acclimatized) / Action
Limit (unacclimatized) grid as republished in public occupational-health
references: highest effective WBGT (C) at which each work allocation within
the hour is supported, by metabolic workload class. These are screening
criteria, not a substitute for a site heat-stress programme or physiological
monitoring; HeatShift says so in every report.
"""
from __future__ import annotations

# allocation -> {workload: (acclimatized, unacclimatized)}; None = not supported
SCREENING = {
    1.00: {"light": (29.5, 27.5), "moderate": (27.5, 25.0), "heavy": (26.0, 22.5), "very_heavy": (None, None)},
    0.75: {"light": (30.5, 29.0), "moderate": (28.5, 26.5), "heavy": (27.5, 24.5), "very_heavy": (None, None)},
    0.50: {"light": (31.5, 30.0), "moderate": (29.5, 28.0), "heavy": (28.5, 26.5), "very_heavy": (27.5, 25.0)},
    0.25: {"light": (32.5, 31.0), "moderate": (31.0, 29.0), "heavy": (30.0, 28.0), "very_heavy": (29.5, 26.5)},
}
ALLOCATIONS = [1.00, 0.75, 0.50, 0.25, 0.0]

# Clothing adjustment values added to WBGT (C). Combinations are NOT additive.
CLOTHING = {
    "work_clothes": 0.0,
    "cloth_coveralls": 0.0,
    "sms_coveralls": 0.5,
    "polyolefin_coveralls": 1.0,
    "double_layer_woven": 3.0,
    "vapour_barrier_coveralls": 11.0,
}

WORKLOAD_EXAMPLES = {
    "light": "sitting/standing, light arm work, occasional walking",
    "moderate": "sustained arm/trunk work, carrying moderate loads, walking 5 km/h",
    "heavy": "intense arm/trunk work, carrying heavy loads, walking 7 km/h",
    "very_heavy": "very intense activity at fast pace, climbing, running",
}

# Jurisdiction packs: fixed-clock outdoor bans + WBGT stop. Dates/hours are
# re-issued by ministries; packs are planning defaults to re-verify locally,
# never legal advice. Qatar: Ministerial Decision 17/2021 (ban 10:00-15:30,
# 1 Jun-15 Sep; stop above WBGT 32.1 C all year).
JURISDICTIONS = {
    "generic": {"ban": None, "wbgt_stop_c": None, "label": "Generic (ACGIH screening only)"},
    "qatar": {"ban": ((6, 1), (9, 15), 10.0, 15.5), "wbgt_stop_c": 32.1,
              "label": "Qatar — Decision 17/2021 (verify current ministry notice)"},
    "uae": {"ban": ((6, 15), (9, 15), 12.5, 15.0), "wbgt_stop_c": None,
            "label": "UAE — midday break (verify current MOHRE notice)"},
    "saudi": {"ban": ((6, 15), (9, 15), 12.0, 15.0), "wbgt_stop_c": None,
              "label": "Saudi Arabia — midday ban (verify current notice)"},
}


def allowed_fraction(wbgt_eff_c, workload="moderate", acclimatized=True):
    """Largest supported work allocation for this effective WBGT."""
    idx = 0 if acclimatized else 1
    for alloc in ALLOCATIONS:
        if alloc == 0.0:
            return 0.0
        limit = SCREENING[alloc][workload][idx]
        if limit is not None and wbgt_eff_c <= limit:
            return alloc
    return 0.0


def acclimatization_cap(day_number, new_worker=True):
    """Max fraction of usual exposure duration during the ramp.

    NIOSH-style gradual exposure: new workers start at 20% on day 1 and add
    20%/day; returning workers ramp 50/60/80/100% over 4 days. day_number is
    1-based; values past the ramp return 1.0.
    """
    if day_number is None:
        return 1.0
    if isinstance(day_number, bool) or not isinstance(day_number, int) \
            or day_number < 1:
        raise ValueError(
            f"acclim_day must be None or an integer >= 1 (1-based ramp "
            f"day), got {day_number!r}")
    if not isinstance(new_worker, bool):
        raise ValueError(f"new_worker must be true or false, got {new_worker!r}")
    if new_worker:
        return min(1.0, 0.20 * day_number)
    ramp = [0.50, 0.60, 0.80, 1.00]
    return ramp[day_number - 1] if day_number <= len(ramp) else 1.0


def in_ban(jurisdiction, month, day, hour_float):
    pack = JURISDICTIONS[jurisdiction]
    if not pack["ban"]:
        return False
    (m1, d1), (m2, d2), h1, h2 = pack["ban"]
    md = month * 100 + day
    if not (m1 * 100 + d1 <= md <= m2 * 100 + d2):
        return False
    return h1 <= hour_float < h2


def hydration_litres(work_minutes, wbgt_eff_c):
    """Planning water need: ~0.75 L/h in heat, capped guidance 1.0 L/h,
    never above ~12 L/shift; electrolytes needed beyond 2 h of sweating."""
    rate = 0.5 if wbgt_eff_c < 28 else (0.75 if wbgt_eff_c < 31 else 1.0)
    return round(min(12.0, rate * work_minutes / 60.0), 2)
