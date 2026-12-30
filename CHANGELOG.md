# Changelog

All notable changes to HeatShift Guard. Format follows Keep a Changelog;
versioning is semantic. Dates are real release dates — history is never
backdated.

## [0.8.0] - 2026-12-30
### Fixed
- Duplicate-key contract: every input door was last-wins on duplicates.
  Measured live on 0.7.0 (`scripts/duplicate_key_benchmark.py`, bars
  pre-registered in the script): a CSV whose first `temp_c` column read
  48 °C / 60% RH all day and whose second read 25 °C planned as the
  calm day (hour-13 upper-90 23.71 °C instead of 43.55 °C, 615 work
  minutes, `audit` exit 0) because `csv.DictReader` overwrites earlier
  columns; duplicate columns accepted 6/6. Gate scenario JSON duplicate
  keys accepted 5/5 — an hour row carrying `wbgt_upper90_c` 38.0 then
  24.4 loaded as 24.4 and passed both sides at 615 work minutes.
  Model artifact duplicate keys accepted 4/4 — a zeroed first `sha256`
  key was overwritten by the second, so the file on disk was not the
  artifact that was validated. Non-standard JSON constants: `NaN` in a
  non-selected bound field was accepted and gate-passed. Now: duplicate
  CSV columns are refused by column name, and scenario/model JSON is
  parsed strictly (`heatshift.strictjson.loads_json_strict`) refusing
  duplicate keys at any depth and `NaN`/`Infinity`/`-Infinity` tokens
  by name; CLI exit 3. `load_model()` gains an optional explicit path
  (fresh load, never cached) so audits can exercise the real door.
  Fixed path: CSV duplicates refused 6/6 (plan/audit exit 3), gate
  duplicates 5/5 (CLI gate exit 3), model duplicates 4/4, constants
  4/4; controls unchanged (shipped Aden/Doha plan lines byte-identical,
  shipped gate pair outcomes unchanged, estimate control identical, one
  extra unknown CSV column still accepted).
### Declared breaking / losses
- Files with duplicate columns/keys that previously loaded silently —
  including identical-value duplicates — now refuse by name; remove the
  repeated column/key. Near-duplicate names differing only by case or
  surrounding whitespace are still distinct columns/keys (exact-name
  lookup only), and rows carrying more fields than the header are still
  tolerated with the extras ignored — both declared residuals, not
  silently fixed. Dict-based APIs (`validate_model`, `compare_scenarios`,
  `plan_day`) are unchanged: a dict cannot carry duplicates. Headline
  metrics unchanged, not re-run. Evidence: `docs/duplicate-key.json`,
  rerun `scripts/duplicate_key_benchmark.py`.

## [0.7.0] - 2026-12-29
### Fixed
- Gate contract: the 0.6.0 CI gate validated scenario params but not
  its own. Measured live on 0.6.0 (`scripts/gate_contract_benchmark.py`,
  bars pre-registered in the script): on a mild constant-WBGT day
  (upper90 24.4 °C, exposure 0 both sides) advancing `acclim_day` 1->5
  raised planned work 132->615 min and flipping `new_worker`
  true->false raised it 132->330 min, and the gate **passed** both —
  only outright ramp removal (day->none) was named. NaN/inf gate
  thresholds were silently accepted (disabling the quantitative
  checks; CLI `--max-exposure-increase-pct nan` parsed fine), string
  thresholds crashed unnamed, `allow_protective_change="false"` was
  truthy, and a heat-exposure increase from a zero baseline
  (0->114.0 degree-min, peak 24.9->25.4 °C) passed because the
  relative check was skipped at baseline 0. Now: any effective
  acclimatization-cap increase on the same calendar day fails by name
  (`acclimatization ramp weakened (cap 20%->100%: ...)`), invalid
  thresholds/flag are refused by field name (`InputContractError`,
  CLI exit 3), and any exposure increase from a zero baseline fails.
  Fixed path: ramp weakenings named 4/4, invalid values refused 18/18,
  CLI nan/inf exit 3, zero-baseline case fails; controls unchanged
  (identical and ramp-strengthening scenarios pass, shipped identical
  pair passes, shipped regressed pair still fails).
### Declared breaking / losses
- Same-day ramp advances that previously passed the gate now fail it
  unless `--allow-protective-change` is given explicitly; NaN/inf/
  negative/string thresholds that were accepted (or crashed) now exit
  3. Deliberately large *finite* thresholds plus explicit
  `--allow-protective-change` still pass — that remains the operator's
  declared choice, not a silent disarm. Headline metrics unchanged,
  not re-run. Evidence: `docs/gate-contract.json`, rerun
  `scripts/gate_contract_benchmark.py`.

## [0.6.0] - 2026-12-27
### Added
- CI heat-safety gate: `heatshift gate --baseline --candidate` plans both
  scenarios on identical hours and exits 1 naming protective weakenings
  (bound/workload/acclimatization/clothing/jurisdiction/ramp) and
  exposure/peak/stop-hour regressions; refusals exit 3 by name. Measured
  live on 0.5.0: weakening bound/workload/jurisdiction on the Doha example
  raised work 255->465 min, erased stop hours, audit still exited 0.
  Composite action gate mode + CI heat-gate job. Evidence:
  `docs/ci-gate.json`, rerun `scripts/ci_gate_benchmark.py`.

## [0.5.0] - 2026-12-26
### Fixed
- Plan-parameter contract: schedule parameters were trusted while hour
  identity (0.3.0) and the model artifact (0.4.0) were validated.
  Measured live on 0.4.0 with 28 invalid values (Doha example + mild
  26 °C upper-90 day, Qatar rules): 21/28 silently accepted, 12
  harmful, 6 unnamed crashes. Worst: `acclim_day=0` removed the
  acclimatization ramp (615 vs 132 work minutes), `month=13` disabled
  the Qatar fixed-clock ban (285 work minutes in midday ban slots),
  `acclimatized="false"` selected acclimatized limits (615 vs 495),
  `earliest_start=-1` stretched Doha to 465 work minutes (clean 255),
  empty `hours` produced a zero-work sheet. All schedule parameters
  are now validated by field name (`InputContractError`, CLI exit 3):
  acclim_day None or int >= 1 (also in `acclimatization_cap`), real
  calendar month/day (Feb 29 valid), whole-hour feasible
  earliest/latest window, real booleans, non-empty hours list.
  Fixed path refuses 28/28; clean controls identical; headline
  metrics unchanged, not re-run. Evidence: `docs/plan-parameter.json`,
  rerun `scripts/plan_parameter_benchmark.py`.

## [0.4.0] - 2026-12-25
### Fixed
- Model artifact contract: `load_model()` was a bare `json.load` and
  `_predict` zip-truncated coefficient lists, so a corrupted
  `model.json` scored silently. Measured live on 0.3.0 with 26
  one-field mutations on the Doha example's hottest hour
  (2025-07-30 14:00, clean upper90 32.85 °C cheap / 32.50 °C +wind):
  22/26 silently scored, 9 harmful (upper90 drop ≥ 0.3 °C, upper90
  below the mean, non-finite, or upper80 > upper90), 4 unnamed
  crashes. Worst: negated cheap intercept read upper90 24.70 °C,
  negative regime q90 put the bound below the mean (31.40 < 32.12),
  truncated coefficients dropped upper90 to 30.70 °C, and a missing
  `cheap_wind` variant silently fell back to `cheap`. The whole
  artifact is now validated by field name (`ModelContractError`, CLI
  exit 3) — exact variant/key sets, exact coefficient lengths
  (190/253), finite coefficients, quantiles ≥ 0 with q90 ≥ q80 in
  global and regime tables, envelope bounds, provenance strings — plus
  an embedded sha256 over the canonical artifact that catches
  schema-valid-but-wrong values. Fixed path refuses 26/26 (schema 22 +
  checksum 4; neither claimed to do the other's job). Estimate results,
  the audit record, `model-info`, and the HTML sheet now carry the
  model fingerprint (`a66310242ed22549…`). Model values unchanged —
  only the `sha256` field was added to `model.json`, verified against
  the 0.3.0 copy; clean estimates identical; headline metrics
  unchanged, not re-run. Evidence: `docs/artifact-integrity.json`,
  rerun `scripts/artifact_integrity_benchmark.py`.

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
