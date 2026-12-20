# Architecture

```
CSV (hour,temp_c,rh_pct[,wind_ms]) + site lat + policy choices
        │
        ▼
features.py ── solar geometry, cyclic hour/day encodings, interactions
        │
        ▼
model.py ───── compact regression → WBGT mean + conformal upper80/upper90
        │        (coefficients + quantiles: data/model.json, with provenance)
        ▼
policy.py ──── ACGIH screening allocation, clothing adjustment,
        │        acclimatization ramp, hydration cap, jurisdiction pack
        ▼
optimizer.py ─ span / split-shift search; hard constraints never traded
        │
        ▼
report.py ──── English + Arabic RTL supervisor sheet, audit JSON (input hash)
cli.py ─────── estimate | plan | audit | model-info
physics.py ─── Stull wet-bulb, Dimiceli–Piltz globe (reference + baselines)
```

## Design choices and trade-offs
- **Zero runtime dependencies, stdlib only.** Sites with poor connectivity
  and locked-down laptops can run it; the cost is a compact model instead
  of gradient boosting. Measured cost is acceptable: held-out-city MAE
  0.69 °C cheap / 0.26 °C with wind, vs 3.47 °C for the simplified formula
  crews actually use. See `docs/adr/0001-compact-model.md`.
- **Conformal bound, not a safety fudge factor.** The margin is calibrated
  on a dedicated split and its coverage is measured on unseen cities/years
  — including the shortfall below nominal, which is disclosed rather than
  tuned away. See `docs/adr/0002-conformal-bound.md`.
- **Physics-estimated reference, disclosed.** No open instrument-WBGT
  dataset spans 16 hot climates; ERA5-based reanalysis + published globe
  physics is the honest substitute, and every report says "screening
  estimate only". See `docs/adr/0003-reference-wbgt.md`.
- **Policy as data.** Jurisdiction packs and screening tables are data
  with citations, so a rule change is a reviewed data diff, not a code
  rewrite. Compatibility: plan JSON is additive-only within a major
  version; removed/renamed fields require a major bump and a migration
  note in the CHANGELOG.
- **Deterministic, offline, no personal data.** Same input → same plan,
  replayable from the audit hash after an incident.

## Failure modes handled
Missing hours → no-work. Out-of-envelope T/RH/latitude → flagged in output.
Vapour-barrier clothing (+11 °C) → effectively stops work, correctly.
Symptoms-override warning printed in both languages on every sheet.
