# Operations, safety case, and limits

## Safety posture
- Decisions use the conformal upper90 WBGT bound, not the mean. Coverage is measured
  on held-out cities/years in docs/evaluation.json, including the danger zone
  (reference WBGT >= 28 C).
- Reference WBGT is a physics estimate (Stull wet-bulb + Dimiceli-Piltz globe) from
  reanalysis variables, not instrument truth. The natural wet-bulb approximation can
  understate instrument WBGT in strong sun / low wind; the upper bound and screening
  criteria are the mitigations, and reports say "screening estimate only".
- Missing hours are treated as no-work. Out-of-envelope inputs are flagged.
- Clothing adjustment is never summed across layers. Vapour-barrier coveralls (+11 C)
  effectively stop work, which is the correct screening outcome; encapsulating suits
  need physiological monitoring, not this tool.
- Symptoms override the plan, always, in both languages in every report.

## Threat / misuse model
- An employer could use the optimizer to squeeze minutes. Mitigations: the bound is
  conservative, rest/hydration/acclimatization are hard constraints, stop hours are
  printed on the supervisor sheet workers can see, and the audit JSON records inputs
  by hash so a plan can be checked after an incident.
- No personal data, no location tracking, no network calls at inference. CSV in,
  files out. That is deliberate for low-connectivity sites and worker privacy.

## Operations
- Zero-dependency Python (>=3.9); CI on 3.10-3.12; deterministic inference.
- Model retraining: scripts/fetch_data.py + scripts/train.py (numpy only for training).
- Versioning: model coefficients and conformal quantiles ship in data/model.json with
  provenance; jurisdiction packs are data with "verify current notice" labels.
- Rollback: pin a release; plans record tool inputs by SHA-256 for reproducibility.
- Support/SLA sketch for a hosted tier: jurisdiction-pack review each May before the
  Gulf summer season, 2-business-day response, incident review if a plan is disputed.
- Roadmap by customer value: (1) instrument-calibration mode (fit a site offset from a
  week of real WBGT readings), (2) forecast-API ingestion, (3) more jurisdiction packs,
  (4) Urdu/Hindi/Bengali supervisor sheets for Gulf workforces, (5) multi-crew planner.
  Deferred deliberately: wearable/physiological monitoring (medical-device territory),
  and any claim of legal compliance certification.
