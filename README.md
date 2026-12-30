# HeatShift Guard

[![CI](https://github.com/sharifalmahmodi/heatshift-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/sharifalmahmodi/heatshift-guard/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Plan the shift around the heat you can measure cheaply — not around a fixed clock.**

2.4 billion workers are exposed to excessive heat (ILO, 2024); in the Arab
states it is 83.6% of the workforce. Gulf midday bans are fixed-clock rules:
they stop safe work on mild mornings and miss dangerous humid evenings.
WBGT instruments exist, but informal, agricultural, and subcontracted crews
rarely have one. HeatShift Guard closes that gap offline:

1. **Estimates WBGT** from temperature, humidity, hour, date, and latitude
   (wind optional) — inputs a $20 sensor or a weather printout already gives.
2. **Plans against a conformal upper bound**, not the mean, with measured
   coverage on held-out cities and years.
3. **Optimizes the shift** — span, split shifts, work/rest allocation —
   under ACGIH screening criteria, clothing adjustments, acclimatization
   ramps, and jurisdiction stop rules (Qatar, UAE, Saudi, generic).
4. **Emits a supervisor sheet** in English + Arabic RTL that can be posted
   on site, plus an audit JSON with the input SHA-256.

> **Screening estimate only.** WBGT here is estimated, not measured with a
> WBGT instrument. The reference used for training/evaluation is a physics
> estimate (Stull wet-bulb + Dimiceli–Piltz globe) from ERA5-based
> Open-Meteo variables — disclosed in every report. Follow your site
> heat-stress programme and local law; stop work for any worker with
> symptoms regardless of this plan.

## Measured results (held-out, real data)

Trained on hourly Open-Meteo archive data (ERA5-based, CC BY 4.0),
2019–2025, 16 hot-climate cities; 347,014 train / 70,866 conformal /
70,798 time-test (2025) / 151,690 held-out-city rows
(Aden, Baghdad, Dhaka, Seville never trained on). Full numbers:
[`docs/evaluation.json`](docs/evaluation.json).

| Variant (held-out cities) | MAE | RMSE | Danger-zone MAE (ref ≥ 28 °C) | Upper-90 coverage |
|---|---|---|---|---|
| Cheap (T/RH/time/lat) | **0.69 °C** | 0.96 | 0.88 | 86.9% (75.7% in danger zone) |
| Cheap + wind | **0.26 °C** | 0.49 | 0.23 | 84.2% (85.0% in danger zone) |
| Simplified WBGT (Australian BOM formula) | 3.47 °C | 3.73 | 3.22 | — (bias +3.4 °C) |
| Shade assumption (globe = air) | 1.46 °C | 1.97 | 2.37 | — (bias −1.46 °C, unsafe direction) |

Leave-one-city-out (cheap variant): mean MAE **0.585 °C**, worst city
0.95 °C (Bangkok). Honest limit: nominal 90% upper-bound coverage is not
fully achieved on unseen cities (86.9% / 84.2%); that shortfall is printed
in the evaluation, not hidden, and is why screening criteria — not the
bound alone — gate the plan.

**Policy backtest** (held-out cities, Jun–Sep 2024–2025, 960 days,
moderate workload, Qatar rules): the optimizer's plan averaged
**19.7 violation-minutes/day** (24.8% of days with any violation) at
342 work-minutes, versus a fixed 06:00–14:00 shift at
**284.3 violation-minutes/day** (100% of days) and a fixed midday-ban
split at **144.6** (85.7%). Safety is bought with fewer planned minutes —
that trade-off is stated, not spun.

## Screenshots (rendered from actual CLI output)

![Safe shift plan for a Doha July day under Qatar rules](docs/screenshots/01-plan-overview.png)
![Held-out-city measured metrics vs baselines](docs/screenshots/02-measured-metrics.png)
![Policy backtest vs fixed-clock bans](docs/screenshots/03-policy-backtest.png)
![Safety-floored conformal bound coverage, global vs regime-only vs floored](docs/screenshots/04-conformal-bound.png)
![Hour-identity contract: cooler duplicate of hottest hour refused (0.3.0)](docs/screenshots/05-hour-identity.png)
![Artifact contract: 26 corrupted-model mutations refused by name (0.4.0)](docs/screenshots/06-artifact-contract.png)
![Plan-parameter contract: 28 invalid schedule values refused by name (0.5.0)](docs/screenshots/07-plan-parameter.png)
![CI heat-safety gate: weakened bound/workload/jurisdiction fails by name (0.6.0)](docs/screenshots/08-ci-gate.png)
![Gate contract: ramp weakenings named, NaN/inf thresholds refused, zero-baseline exposure fails (0.7.0; PIL rendering of real benchmark output)](docs/screenshots/09-gate-contract.png)
![Duplicate-key contract: duplicate CSV columns and JSON keys refused by name at every input door (0.8.0; PIL rendering of real benchmark output)](docs/screenshots/10-duplicate-key.png)

## 0.8.0 — duplicate-key contract

Every input door was last-wins on duplicates. Measured live on 0.7.0
with pre-registered bars (`scripts/duplicate_key_benchmark.py`): a CSV
whose first `temp_c` column read 48 °C / 60% RH all day and whose second
read 25 °C planned as the calm day — hour-13 upper-90 **23.71 °C instead
of 43.55 °C**, 615 work minutes, `audit` exit 0 — because
`csv.DictReader` silently overwrites earlier columns (duplicate columns
accepted 6/6). Gate scenario JSON duplicate keys were accepted 5/5: an
hour row carrying `wbgt_upper90_c` 38.0 then 24.4 loaded as 24.4 and
passed both sides at 615 work minutes. Model artifact duplicate keys
were accepted 4/4: a zeroed first `sha256` key was overwritten by the
second, so the file on disk was not the artifact that was validated.
And `NaN` in a non-selected bound field was accepted and gate-passed.
0.8.0 refuses duplicate CSV columns by column name and parses
scenario/model JSON strictly (`heatshift.strictjson.loads_json_strict`):
duplicate keys at any depth and `NaN`/`Infinity`/`-Infinity` tokens
refused by name, CLI exit 3; `load_model()` gains an optional explicit
path for audits. After: CSV duplicates refused 6/6 (plan/audit exit 3),
gate duplicates 5/5 (CLI gate exit 3), model duplicates 4/4, constants
4/4; controls unchanged (shipped Aden/Doha plan lines byte-identical,
shipped gate pair outcomes unchanged, estimate control identical, one
extra unknown CSV column still accepted). Declared residuals:
identical-value duplicates are refused too; near-duplicate names
differing only by case/whitespace remain distinct; rows with more
fields than the header are still tolerated with extras ignored;
dict-based APIs unchanged. Headline metrics unchanged, not re-run.
Evidence: [`docs/duplicate-key.json`](docs/duplicate-key.json), rerun
`scripts/duplicate_key_benchmark.py`. Screenshot above is a PIL
rendering of that benchmark's real output.

## 0.7.0 — gate contract

The 0.6.0 gate validated scenario params but not its own. Measured
live on 0.6.0 with pre-registered bars
(`scripts/gate_contract_benchmark.py`): on a mild constant-WBGT day
(upper90 24.4 °C, heat exposure 0 on both sides, so the quantitative
checks are blind) advancing `acclim_day` 1->5 raised planned work
**132->615 minutes** and flipping `new_worker` true->false raised it
132->330 — and the gate **passed** both, because only outright ramp
removal was named. NaN/inf thresholds were silently accepted
(`--max-exposure-increase-pct nan` parses and disables the check),
string thresholds crashed unnamed, `allow_protective_change="false"`
was truthy, and an exposure increase from a zero baseline
(0->114.0 degree-min, peak 24.9->25.4 °C) passed. 0.7.0 names any
effective acclimatization-cap increase on the same calendar day
(`acclimatization ramp weakened (cap 20%->100%: ...)`), refuses
invalid thresholds/flag by field name (CLI exit 3), and fails any
exposure increase from a zero baseline. After: ramp weakenings named
4/4, invalid values refused 18/18, CLI nan/inf exit 3, zero-baseline
case fails; controls unchanged (identical and ramp-strengthening
scenarios pass, shipped pair outcomes unchanged). Declared loss:
same-day ramp advances now fail the gate unless
`--allow-protective-change` is explicit, and deliberately large
*finite* thresholds remain the operator's choice. Headline metrics
unchanged, not re-run. Evidence:
[`docs/gate-contract.json`](docs/gate-contract.json), rerun
`scripts/gate_contract_benchmark.py`. Screenshot above is a PIL
rendering of that benchmark's real output.

## 0.6.0 — CI heat-safety gate

The single-plan `audit` cannot see a *config* regression. Measured live on
0.5.0 with the Doha example: weakening bound `upper90->mean`, workload
`moderate->light` and jurisdiction `qatar->generic` raised planned work
255->465 minutes, erased stop-work hours [16,17,18,19], and `audit` still
exited 0 — the danger was defined away, not removed. `heatshift gate
--baseline --candidate` plans both scenarios (JSON: identical `hours`,
plan `params` may differ) and exits 1 naming each protective weakening
(bound, workload, acclimatization, clothing, jurisdiction, ramp) plus
exposure/peak/stop-hour regressions beyond thresholds
(`--max-exposure-increase-pct 2`, `--max-peak-increase-c 0.5`,
`--max-stop-hours-increase 0`; `--allow-protective-change` opts out of the
named-weakening check, `--format json` for machines); refusals exit 3 by
name (different hours/day, unknown params, missing file). On the shipped
fixtures (`examples/ci-gate/`, hours estimated from the real Doha example
day): identical passes (exit 0); regressed fails (exit 1) with three named
weakenings and heat exposure 443.4->1548.5 degree-min (+249.2%). The
composite action gains gate mode (`baseline:`/`candidate:` inputs, audit
mode unchanged) and CI runs the shipped action on the passing pair and
asserts the regressed pair exits 1. Residual, declared: a policy gate over
one day scenario; thresholds are the operator's choice. Headline metrics
unchanged, not re-run. Evidence: [`docs/ci-gate.json`](docs/ci-gate.json),
rerun `scripts/ci_gate_benchmark.py`.

## 0.4.0 — model artifact contract

A safety bound is only as good as the artifact behind it. Before 0.4.0,
`load_model()` was a bare `json.load`: a truncated coefficient list was
silently zip-truncated, conformal quantiles were unchecked (a negative
regime q90 puts the upper-90 bound **below** the mean), a missing
`cheap_wind` variant silently fell back to `cheap`, and nothing bound a
plan to the model that produced it. Measured live on 0.3.0 with 26
one-field mutations of `model.json`, scored on the Doha example's
hottest hour (2025-07-30 14:00, 48.3 °C; clean mean/upper90
32.12/32.85 °C cheap, 32.26/32.50 °C +wind): **22/26 silently scored,
9 harmful** (upper90 drop ≥ 0.3 °C, upper90 below the mean, non-finite,
or upper80 > upper90), **4 unnamed crashes**. Worst cases: negated
cheap intercept → upper90 24.70 °C; negative regime q90 → upper90
31.40 °C, below the 32.12 °C mean; truncated coefficients → 30.70 °C;
schema-valid coefficient tamper → 30.44 °C. Declared non-harmful
silences include the missing-regime-table fallback to global quantiles
(upper90 32.81 °C, −0.04) and a negative *global* q90 having no effect
while the regime table is present.

0.4.0 validates the whole artifact by field name before any estimate
(`ModelContractError`, CLI exit 3): exact variant/key sets, exact
coefficient lengths (190/253), finite coefficients, quantiles ≥ 0 with
q90 ≥ q80 (global and per-regime), envelope bounds, provenance strings,
no unknown keys — plus an embedded sha256 over the canonical artifact
for schema-valid-but-wrong values. The fixed path refuses **26/26**
(schema 22 + checksum 4; neither claimed to do the other's job).
Estimate results, the audit JSON, `model-info`, and the HTML sheet now
carry the model fingerprint (`a66310242ed22549…`). Model values are
unchanged — only the `sha256` field was added, verified against the
0.3.0 artifact; clean estimates are identical and headline metrics are
unchanged (not re-run). Evidence: [`docs/artifact-integrity.json`](docs/artifact-integrity.json),
rerun `scripts/artifact_integrity_benchmark.py` (legacy column is a
labelled reproduction of the 0.3.0 scoring path, matched to the live
pre-fix measurement).

## 0.5.0 — plan-parameter contract

Hour identity (0.3.0) and the model artifact (0.4.0) were validated;
the schedule parameters were not. Measured live on unmodified 0.4.0
with 28 invalid values (Doha example day plus a mild 26 °C upper-90
day where the ban and ramp are the only blockers): **21/28 silently
accepted, 12 harmful, 6 unnamed crashes**. Worst: `acclim_day=0`
removed the acclimatization ramp entirely (615 work minutes on the
mild day vs 132 on ramp day 1), `month=13` disabled Qatar's
fixed-clock ban (285 work minutes scheduled in midday ban slots),
`acclimatized="false"` — a truthy string — selected the acclimatized
limits (615 vs 495 minutes), `earliest_start=-1` stretched the Doha
plan to 465 work minutes from midnight (clean 255), and empty
`hours` produced a zero-work plan sheet instead of a refusal.

0.5.0 validates every schedule parameter by field name
(`InputContractError`, CLI exit 3): `acclim_day` is `None` or an
integer ≥ 1 (also enforced in `acclimatization_cap` itself),
month/day must form a real calendar date (Feb 29 stays valid),
`earliest_start`/`latest_end` are whole hours in [0, 24] forming a
window that fits the span, `acclimatized`/`new_worker` must be real
booleans, and `hours` must be a non-empty list. The fixed path
refuses **28/28**; clean controls are unchanged (Doha/Qatar 255 work
minutes, span 04:00–22:00; mild day 615). Headline MAE/coverage/
backtest are unchanged (declared, not re-run). Declared residuals:
unknown extra keys in hour dicts are still ignored, and `estimate()`
physical ranges are a separate contract. Evidence:
[`docs/plan-parameter.json`](docs/plan-parameter.json), rerun
`scripts/plan_parameter_benchmark.py` (legacy outcomes were measured
live pre-fix and are recorded in the script, not re-run).

## Quick start

Zero runtime dependencies. Python ≥ 3.9.

```bash
pip install .
heatshift estimate --temp 42 --rh 38 --hour 13 --lat 25.28 --date 2025-07-15
heatshift plan examples/doha-july-day.csv --lat 25.28 --jurisdiction qatar \
  --site "Doha site" --html plan.html --json plan.json
heatshift audit examples/aden-july-day.csv --lat 12.79 --jurisdiction generic
heatshift model-info
```

Input CSV: hourly rows `time,temp_c,rh_pct[,wind_ms]`, one day per file,
one reading per whole hour — duplicate hours, multi-date files and
sub-hourly timestamps are refused by name (CLI exit 3), never silently
collapsed: under 0.2.0 a cooler duplicate of the hottest hour added
+30/+45 planned work minutes on the Doha/Aden example days
(`docs/hour-identity.json`). Missing hours are treated as no-work. Out-of-envelope inputs are flagged, never silently
extrapolated.

## How it works

- **Physics** (`physics.py`): Stull (2011) wet-bulb, solar geometry from
  latitude/date/hour, Dimiceli–Piltz globe energy balance → reference WBGT.
- **Model** (`features.py`, `model.py`): compact regression on cheap inputs
  with split-conformal upper bounds; coefficients + quantiles ship in
  `data/model.json` with provenance. Retrain: `scripts/fetch_data.py`,
  `scripts/train.py` (numpy only, training-time).
- **Policy** (`policy.py`): ACGIH screening allocations by workload and
  acclimatization, clothing adjustment values (never summed across layers),
  hydration caps, jurisdiction packs as data with "verify current notice"
  labels.
- **Optimizer** (`optimizer.py`): searches shift spans (including split
  shifts) maximizing productive minutes subject to hard constraints —
  rest, hydration, acclimatization, and stop rules are never traded away.
- **Report** (`report.py`): English + Arabic RTL supervisor sheet and
  audit JSON (input hash, bound used, per-hour reasons).

Algorithm provenance (standard vs adapted vs original, with before/after):
[`docs/algorithms.md`](docs/algorithms.md) ·
Architecture and trade-offs: [`docs/architecture.md`](docs/architecture.md) ·
Decisions: [`docs/adr/`](docs/adr/) · CLI reference:
[`docs/cli-reference.md`](docs/cli-reference.md) · Prior art & market:
[`docs/prior-art-and-market.md`](docs/prior-art-and-market.md) ·
Operations & safety case:
[`docs/operations-and-safety.md`](docs/operations-and-safety.md) ·
FAQ & objections: [`docs/faq.md`](docs/faq.md) · Benchmarks & rerunning them: [`docs/benchmarks.md`](docs/benchmarks.md) · Support: [`SUPPORT.md`](SUPPORT.md)

## Who this is for

HSE managers in construction, logistics, agriculture, and facilities in hot
regions; labour-inspection and insurer risk teams; NGOs running
cash-for-work in hot climates. The safety math is free and open-source —
charging for the stop rule would be wrong. A hosted multi-site tier
(alerts, audit retention, jurisdiction-pack updates) is the prepared
revenue model; no customers or revenue are claimed. See the market doc.

## Development

```bash
python -m unittest discover -s tests -v   # 38 offline tests, no network
```

CI runs Python 3.10–3.12 plus estimate/plan/model-info smoke tests.
Contributing: [`CONTRIBUTING.md`](CONTRIBUTING.md) · Security:
[`SECURITY.md`](SECURITY.md) · Changelog: [`CHANGELOG.md`](CHANGELOG.md)

## Disclosure

Built with substantial AI assistance, directed and reviewed by the author.
Every performance claim above is reproducible from `docs/evaluation.json`
and the shipped scripts; limits are stated where the numbers fall short.
MIT licensed.
