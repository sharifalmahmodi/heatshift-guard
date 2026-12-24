# Changelog

All notable changes to HeatShift Guard. Format follows Keep a Changelog;
versioning is semantic. Dates are real release dates — history is never
backdated.

## [0.3.0] - 2026-12-25
### Fixed
- Hour-identity contract: duplicate hours, multi-date CSVs, sub-hourly
  timestamps (`13:30`) and fractional hours were silently collapsed by
  dict keying (last row wins) — appending a cooler duplicate of the
  hottest hour added +30 planned work minutes on the Doha example day
  and +45 on Aden, shifting stop-work hours. All are now refused by
  name (CLI exit 3), as are non-finite readings, RH outside [0, 100],
  negative wind, and unknown workload/clothing/jurisdiction/bound.
  Clean example plans are unchanged; no model change. Evidence:
  `docs/hour-identity.json`, rerun `scripts/hour_identity_benchmark.py`.

## [0.2.0] - 2026-12-23
### Added
- Presence minutes, work density, and a low-work-density warning in plan
  JSON/HTML: a safe plan that keeps a crew present 11 h for 255 productive
  minutes now says so, instead of hiding the cost inside the span.
- Safety-floored regime-conditional conformal bound: regime quantiles by
  predicted-WBGT band now ship in `model.json`, floored at the global
  quantile so the bound is never narrower than 0.1.0 anywhere. Held-out-city
  upper-90 coverage 86.7% → 86.9% (cheap, danger zone 74.9% → 75.7%) and
  83.5% → 84.2% (+wind, danger 84.8% → 85.0%) at ~0.01 °C mean width cost.
  The unfloored regime bound was measured and rejected (it worsened +wind
  danger-zone coverage to 83.0%). Full table: `docs/conformal-bound.json`,
  rerun `scripts/conformal_benchmark.py`.
### Fixed
- Arabic supervisor section now carries `dir="rtl"` (was CSS-only), so
  screen readers and bidi handling are correct; regression test added by
  the existing report test that caught it.
- Docs claimed a regime-conditional bound while `model.json` shipped only
  global quantiles; artefact and docs now match, with regression tests.

## [0.1.0] - 2026-12-20
### Added
- Cheap-input WBGT estimator (T/RH/hour/date/latitude, optional wind) with
  split-conformal upper80/upper90 bounds; coefficients and provenance in
  `src/heatshift/data/model.json`.
- Evaluation on Open-Meteo archive data (16 cities, 2019–2025):
  held-out-city MAE 0.69 °C (cheap) / 0.26 °C (+wind); leave-one-city-out
  mean 0.585 °C; policy backtest vs fixed-clock bans over 960 days.
  Full record in `docs/evaluation.json`.
- Shift optimizer: span and split-shift search under ACGIH screening,
  clothing adjustments, acclimatization ramp, hydration caps, and
  jurisdiction packs (generic, Qatar, UAE, Saudi).
- English + Arabic RTL supervisor HTML sheet; audit JSON with input
  SHA-256; `estimate`, `plan`, `audit`, `model-info` CLI; GitHub Action.
- 22 offline unit tests; CI on Python 3.10–3.12.

### Known limits (0.1.0)
- Reference WBGT is a physics estimate from reanalysis, not instrument
  truth. Nominal 90% upper-bound coverage reaches 86.7% (cheap) / 83.5%
  (+wind) on held-out cities — below nominal, disclosed in evaluation.
- Jurisdiction packs encode rules as checked 2026-12-20; verify the
  current official notice before relying on them.
