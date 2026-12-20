# ADR 0002 — Split-conformal upper bound for decisions
Status: accepted, 2026-12-20.
Context: planning on the mean estimate under-protects on hot-tail days; a
fixed +X °C fudge is uncalibrated and unauditable.
Decision: split-conformal upper80/upper90 from a dedicated calibration
split (70,866 rows); optimizer plans on upper90. Consequences: coverage is
measurable and its shortfall on unseen cities (86.7%/83.5% vs nominal 90%)
is disclosed in docs/evaluation.json instead of hidden. Screening criteria
gate on top of the bound.
