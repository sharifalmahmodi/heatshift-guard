# Algorithm provenance — what is standard, what is adapted, what is original here

This document was added after publication to state provenance precisely. It
changes no claim or number in the README; every figure below is from
`docs/evaluation.json`, produced by the shipped training/evaluation script on
real weather data. The reference WBGT is physics-estimated (Dimiceli-style
globe model), **not** instrument truth — that limit applies to every number
here and is why field validation against a WBGT instrument is on the roadmap.

## Provenance table

| Component | Source | What was changed here |
|---|---|---|
| Wet-bulb temperature | Stull (2011) empirical formula, as-is | Nothing |
| Solar zenith / clear-sky irradiance | Standard solar-geometry approximations, as-is | Nothing |
| Globe temperature / reference WBGT | Dimiceli-style energy-balance approximation | Used as the training reference; disclosed as estimated, not measured |
| Simplified WBGT (Australian Bureau of Meteorology) | Published formula, as-is | Kept only as a baseline to beat |
| ACGIH screening criteria, clothing adjustments, acclimatization ramp, jurisdiction midday bans | Published occupational-health rules, as-is | Encoded as hard constraints, never relaxed by the optimizer |
| Ridge regression on physics-informed features | Standard method, **adapted** (below) | Physics features + physical floor/ceiling + envelope flag |
| Split-conformal upper bounds | Standard conformal prediction, **adapted** (below) | Regime-conditional quantiles by predicted-WBGT band |
| Shift search (contiguous + split blocks, lexicographic objective) | **Original combination in this project** (below) | — |

No component is claimed as a world-first invention. The contribution is the
measured combination under a specific constraint set: cheap inputs only
(temperature, humidity, hour, date, latitude; wind optional), offline,
zero-dependency, decisions taken against an uncertainty bound rather than a
point estimate, and jurisdiction/ACGIH rules as hard constraints.

## Adapted algorithm 1 — physics-feature ridge WBGT estimator

**Original:** plain ridge regression, and separately the published simplified
WBGT formula. **Adaptation:** features are not raw inputs but physics
quantities (Stull wet-bulb, vapor pressure, dew point, solar zenith,
clear-sky irradiance, hour/day harmonics and interactions); the prediction is
clamped to a physical envelope (`wet_bulb − 1 °C ≤ WBGT ≤ air_temp + 12 °C`)
and flagged `out_of_envelope` outside the training range instead of silently
extrapolating.

**Before/after, identical held-out rows** (Aden, Baghdad, Dhaka, Seville —
cities never trained on; n = 151,690 hours):

| Estimator | MAE (°C) | RMSE (°C) | Bias (°C) |
|---|---|---|---|
| Simplified WBGT (ABM formula, unmodified) | 3.472 | 3.729 | +3.405 |
| Shade baseline (globe = air temperature) | 1.458 | 1.966 | −1.458 |
| HeatShift cheap inputs (T/RH/hour/date/lat) | **0.692** | 0.956 | +0.136 |
| HeatShift cheap + wind | **0.261** | 0.488 | −0.045 |

Where the adaptation does **not** win: in the danger zone (reference
WBGT ≥ 28 °C, n = 37,224) cheap-input MAE rises to 0.878 °C with −0.203 °C
bias — it under-reads exactly when it matters most, which is why planning
uses the conformal upper bound, not the mean. Leave-one-city-out cheap MAE
averages 0.585 °C but reaches 0.950 °C (Bangkok): transfer is good, not
uniform.

## Adapted algorithm 2 — regime-conditional split-conformal bound

**Original:** split-conformal prediction with one global residual quantile.
**Adaptation:** residual quantiles are calibrated separately in three
predicted-WBGT regimes (< 25, 25–28, ≥ 28 °C), because errors grow with heat
and a global quantile under-covers the danger zone.

**Honest coverage:** nominal 90% upper bound covers 86.7% (cheap) / 83.5%
(cheap+wind) on held-out cities, and only 74.9% / 84.8% in the danger zone.
That shortfall is printed in the evaluation, not hidden: the bound is a
safety margin with measured coverage, not a guarantee. Closing this gap
(local recalibration per site) is roadmap work.

## Original combination — conformal-bound lexicographic shift search

**Problem:** choose tomorrow's work span(s) to maximise productive minutes
without ever planning work that the safety rules forbid, when the WBGT input
itself is an estimate with known error. Fixed-clock midday bans (the status
quo in Gulf states) ignore humidity and hour-by-hour conditions: they stop
safe mornings and permit dangerous humid evenings.

**Formulation:** exhaustive search over candidate layouts — one contiguous
block, or a split shift of two blocks (each ≥ 3 h, gap ≥ 2 h, total presence
fixed) — within the allowed day window. Each hour's allocation is decided
against the conformal **upper90** WBGT plus clothing adjustment, under hard
constraints in order: (1) jurisdiction ban and WBGT stop rule, (2) ACGIH
screening allocation for workload/acclimatization, (3) acclimatization ramp
cap, (4) at most 2 consecutive full-work hours. Missing hours are treated as
no-work (unknown = unsafe). Objective is lexicographic: maximise capped work
minutes, then minimise heat exposure `Σ minutes × max(WBGT_eff − 25, 0)`,
then prefer a single block, then earliest start.

**Complexity:** O(S² · H) candidate layouts for start positions S and span H
hours — trivially fast for a day plan (hundreds of candidates), exact rather
than heuristic, so the returned plan is provably the best under the stated
constraints and bound. Edge cases: all hours banned/above screening → zero
work minutes with per-hour reasons, never a relaxed constraint; unknown
hours inside a span contribute zero.

**Measured comparison** (960 held-out-city days, Jun–Sep 2024–2025, moderate
workload, Qatar rules; violation = planned work minutes above the screening
allocation under reference WBGT):

| Policy | Work min/day | Violation min/day | Days with any violation |
|---|---|---|---|
| Fixed 06:00–14:00 | 470.3 | 284.3 | 100.0% |
| Fixed midday-ban split | 526.8 | 144.6 | 85.7% |
| HeatShift optimizer (upper90) | 342.1 | **19.7** | 24.8% |

The tradeoff is explicit: the optimizer buys a 7–14× reduction in violation
minutes with fewer planned work minutes. It does not dominate on both axes,
and no claim says it does. Residual violations come from bound under-coverage
(above) — the known failure mode, quantified rather than denied.

## Defense summary (for Sharif)

"HeatShift does not invent WBGT physics or safety limits — it encodes the
published ones as hard constraints. What I built is the decision layer that
was missing for cheap-input settings: a physics-feature estimator that cuts
held-out-city error from 3.47 °C (the standard simplified formula) to
0.69 °C, a regime-conditional conformal bound whose real coverage I publish
including where it falls short, and an exact lexicographic search that plans
against that bound — cutting violation minutes from 284 to 20 per day in
backtest, at an honestly stated cost in work minutes. The reference is
physics-estimated, not instrument-measured; that is the first field
validation step."

Built with AI assistance, directed and reviewed by Sharif Al-Mahmodi; every
number above is reproducible from `docs/evaluation.json` and the shipped
scripts.
