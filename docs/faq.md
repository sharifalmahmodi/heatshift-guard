# FAQ and objections

**"Why not just buy a WBGT instrument?"**
Do, if you can — per crew, calibrated, and actually carried. HeatShift is
for the crews who don't have one today: subcontractors, agriculture,
informal work. It also plans tomorrow's shift tonight, which an
instrument reading at 13:00 cannot.

**"Is this legal compliance?"**
No. It is a screening and planning aid. Jurisdiction packs encode rules as
checked on the date in the pack; verify the current official notice, and
follow your site programme and local law.

**"Your upper bound misses its nominal 90% coverage on new cities."**
Correct, and disclosed: 86.9% (cheap) / 84.2% (+wind) on held-out cities,
75.7% / 85.0% in the danger zone (0.2.0 safety-floored bound; see
`docs/conformal-bound.json`). That is why ACGIH screening criteria
gate allocations on top of the bound, and why instrument-calibration mode
(fit a site offset from a week of real readings) is roadmap item one.

**"The reference isn't instrument truth."**
Correct. It is Stull wet-bulb + Dimiceli–Piltz globe physics over
ERA5-based reanalysis, because no open instrument dataset spans these
climates. The model learns cheap-input → that reference; reports say
"screening estimate only" in English and Arabic.

**"Will employers use the optimizer to squeeze minutes?"**
The bound is conservative, rest/hydration/acclimatization are hard
constraints, stop hours print on the sheet workers see, and the audit JSON
hashes inputs so a plan can be checked after an incident. The backtest
also shows the honest trade: far fewer violation-minutes, fewer planned
work-minutes than a fixed shift.

**"Why is the safety core free?"**
Charging for the stop rule would be wrong. Revenue, if any, comes from
hosted multi-site alerts, audit retention, and jurisdiction-pack updates —
prepared, not launched; no customers are claimed.

**"What about Urdu/Hindi/Bengali sheets?"**
Roadmap item four, after instrument calibration and forecast ingestion.
Arabic ships first because the most-exposed workforce in the data is in
the Arab states (83.6%, ILO 2024).
