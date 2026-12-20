# CLI reference

Install: `pip install .` (Python ≥ 3.9, zero runtime dependencies).
All commands run offline and are deterministic.

## `heatshift estimate`
Single-hour WBGT estimate as JSON.
`--temp` °C, `--rh` %, `--hour` 0–23, `--lat`, `--date YYYY-MM-DD`,
optional `--wind` m/s (selects the +wind model variant).
Output: mean, upper80, upper90, wet-bulb, simplified-formula comparison,
variant, out-of-envelope flag, nominal conformal coverage.

## `heatshift plan <csv>`
Full shift plan. CSV columns: `time,temp_c,rh_pct[,wind_ms]` (hourly).
Options: `--lat` (required), `--jurisdiction generic|qatar|uae|saudi`,
`--workload light|moderate|heavy|very_heavy`, `--clothing`, acclimatization
day, `--site` label, `--html` supervisor sheet path, `--json` audit path.
Missing hours are no-work. Exit code 0 on a produced plan.

## `heatshift audit <csv>`
Same inputs as `plan`; intended for CI/planning gates (see `action.yml`):
fails when the planned shift contains stop-work heat hours.

## `heatshift model-info`
Prints model provenance: training cities/years, splits, variant metrics,
and the reference-WBGT disclosure. Use it to verify which model produced
a plan.

## Plan JSON (audit) fields
`tool`, `meta` (site/date/lat), `inputs_sha256`, `plan` (blocks, span,
work/rest minutes, peak effective WBGT, hydration, bound used, workload,
clothing adjustment, jurisdiction, per-hour slots with reasons).
Additive-only within a major version.
