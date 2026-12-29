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

## `heatshift gate --baseline <json> --candidate <json>`
CI gate (0.6.0): plans both scenarios (identical `hours`, plan `params`
may differ, same month/day) and exits 1 naming protective weakenings
(bound, workload, acclimatization, clothing, jurisdiction, ramp —
including any effective acclimatization-cap increase, 0.7.0) plus
exposure/peak/stop-hour regressions beyond `--max-exposure-increase-pct`
(default 2), `--max-peak-increase-c` (0.5) and
`--max-stop-hours-increase` (0). Any heat-exposure increase from a zero
baseline fails (0.7.0). `--allow-protective-change` opts out of the
named-weakening check; `--format json` for machines. Refusals exit 3
by name, including non-finite/negative thresholds (0.7.0: `nan`/`inf`
previously disabled the quantitative checks silently).

## `heatshift model-info`
Prints model provenance: training cities/years, splits, variant metrics,
and the reference-WBGT disclosure. Use it to verify which model produced
a plan.

## Plan JSON (audit) fields
`tool`, `meta` (site/date/lat), `inputs_sha256`, `plan` (blocks, span,
work/rest minutes, peak effective WBGT, hydration, bound used, workload,
clothing adjustment, jurisdiction, per-hour slots with reasons).
Additive-only within a major version.
