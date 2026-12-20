"""Shift optimizer: choose the contiguous work span and per-hour work/rest
allocation that maximises productive minutes under a safety ceiling.

Decisions are made against the conformal *upper* WBGT bound (plus clothing
adjustment), never the mean estimate. Constraints, in order:
  1. jurisdiction fixed-clock ban and WBGT stop rule (hard);
  2. ACGIH screening allocation for workload/acclimatization (hard);
  3. acclimatization ramp cap on total exposure (hard);
  4. at most 2 consecutive full-work hours without a rest break (hard);
  5. maximise work minutes, then minimise heat exposure, then earliest start.
"""
from __future__ import annotations

from .policy import CLOTHING, JURISDICTIONS, acclimatization_cap, allowed_fraction, hydration_litres, in_ban


def plan_day(hours, *, workload="moderate", acclimatized=True, clothing="work_clothes",
             jurisdiction="generic", span_hours=11, earliest_start=4.0, latest_end=22.0,
             acclim_day=None, new_worker=True, month=7, day=15, bound="upper90"):
    """hours: list of dicts with hour (float), wbgt_mean_c, wbgt_upper80/90_c.
    Returns the best plan dict. Hours need not be contiguous in the input;
    missing hours inside a span are treated as no-work (unknown = unsafe)."""
    by_hour = {int(h["hour"]): h for h in hours}
    key = {"mean": "wbgt_mean_c", "upper80": "wbgt_upper80_c", "upper90": "wbgt_upper90_c"}[bound]
    cloth = CLOTHING[clothing]
    stop = JURISDICTIONS[jurisdiction]["wbgt_stop_c"]

    def hour_allocation(h):
        row = by_hour.get(h)
        if row is None:
            return 0.0, None, "no_data"
        wbgt_eff = row[key] + cloth
        if in_ban(jurisdiction, month, day, h + 0.5):
            return 0.0, wbgt_eff, "jurisdiction_ban"
        if stop is not None and row[key] > stop:
            return 0.0, wbgt_eff, "wbgt_stop"
        alloc = allowed_fraction(wbgt_eff, workload, acclimatized)
        return alloc, wbgt_eff, ("ok" if alloc > 0 else "above_screening")

    def evaluate(blocks):
        slots, work_min, exposure = [], 0.0, 0.0
        for (bstart, blen) in blocks:
            consecutive_full = 0
            for h in range(bstart, bstart + blen):
                alloc, wbgt_eff, reason = hour_allocation(h)
                if alloc >= 1.0 and consecutive_full >= 2:
                    alloc, reason = 0.75, "mandatory_break"
                consecutive_full = consecutive_full + 1 if alloc >= 1.0 else 0
                minutes = alloc * 60.0
                work_min += minutes
                if wbgt_eff is not None:
                    exposure += minutes * max(wbgt_eff - 25.0, 0.0)
                slots.append({"hour": h, "work_fraction": alloc, "work_minutes": minutes,
                              "wbgt_eff_c": None if wbgt_eff is None else round(wbgt_eff, 2),
                              "reason": reason})
        return slots, work_min, exposure

    cap = acclimatization_cap(acclim_day, new_worker) if acclim_day else 1.0
    best = None
    lo, hi = int(earliest_start), int(latest_end)
    candidates = []
    for start in range(lo, hi - span_hours + 1):
        candidates.append([(start, span_hours)])
    # Split shifts (standard Gulf practice): two blocks, gap >= 2 h,
    # total presence = span_hours, each block >= 3 h.
    for len1 in range(3, span_hours - 2):
        len2 = span_hours - len1
        if len2 < 3:
            continue
        for start1 in range(lo, hi):
            for start2 in range(start1 + len1 + 2, hi - len2 + 1):
                candidates.append([(start1, len1), (start2, len2)])
    for blocks in candidates:
        slots, work_min, exposure = evaluate(blocks)
        capped = min(work_min, cap * span_hours * 60.0)
        # Prefer more work, then less exposure, then single block, then early.
        score = (capped, -exposure, -len(blocks), -blocks[0][0])
        if best is None or score > best[0]:
            best = (score, blocks, slots, work_min, capped, exposure)

    _, blocks, slots, work_min, capped, exposure = best
    start = blocks[0][0]
    end = blocks[-1][0] + blocks[-1][1]
    if capped < work_min:
        # Trim from the hottest slots first to honour the ramp cap.
        excess = work_min - capped
        for slot in sorted(slots, key=lambda s: -(s["wbgt_eff_c"] or 0)):
            if excess <= 0:
                break
            cut = min(slot["work_minutes"], excess)
            slot["work_minutes"] -= cut
            slot["work_fraction"] = slot["work_minutes"] / 60.0
            slot["reason"] = "acclimatization_ramp"
            excess -= cut
        work_min = capped
    peak = max((s["wbgt_eff_c"] or 0) for s in slots)
    presence = span_hours * 60.0
    density = round(work_min / presence, 3) if presence else 0.0
    warnings = []
    if density < 0.5:
        warnings.append(
            "low_work_density: under half of presence time is productive work; "
            "consider a shorter span, split-shift transport/lodging cost, or "
            "rescheduling non-urgent tasks — safety limits are not relaxed to fix this")
    zero_blocks = [b for b in blocks
                   if all(s["work_minutes"] == 0 for s in slots
                          if b[0] <= s["hour"] < b[0] + b[1])]
    if zero_blocks:
        warnings.append("zero_work_block_present: a presence block yields no work")
    return {
        "start_hour": start,
        "end_hour": end,
        "blocks": [{"start_hour": b, "end_hour": b + l} for b, l in blocks],
        "span_hours": span_hours,
        "work_minutes": round(work_min, 1),
        "rest_minutes": round(span_hours * 60 - work_min, 1),
        "presence_minutes": int(presence),
        "work_density": density,
        "warnings": warnings,
        "peak_wbgt_eff_c": round(peak, 2),
        "heat_exposure_degree_minutes_above25": round(exposure, 1),
        "hydration_litres_per_worker": hydration_litres(work_min, peak),
        "bound_used": bound,
        "workload": workload,
        "acclimatized": acclimatized,
        "clothing": clothing,
        "clothing_adjustment_c": cloth,
        "jurisdiction": jurisdiction,
        "slots": slots,
        "stop_work_hours": [s["hour"] for s in slots if s["reason"] in ("wbgt_stop", "above_screening")],
    }
