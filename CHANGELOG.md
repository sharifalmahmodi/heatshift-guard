# Changelog

All notable changes to HeatShift Guard. Format follows Keep a Changelog;
versioning is semantic. Dates are real release dates — history is never
backdated.

## [Unreleased]
### Added
- Presence minutes, work density, and a low-work-density warning in plan
  JSON/HTML: a safe plan that keeps a crew present 11 h for 255 productive
  minutes now says so, instead of hiding the cost inside the span.
### Fixed
- Arabic supervisor section now carries `dir="rtl"` (was CSS-only), so
  screen readers and bidi handling are correct; regression test added by
  the existing report test that caught it.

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
