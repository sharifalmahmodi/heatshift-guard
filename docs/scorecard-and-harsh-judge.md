# Scorecard vs previous flagship + harsh-judge review

Baseline: Wuduh 70/100 (impact 14, novelty 11, depth 14, measurement 11,
production/security 7, presentation/adoption/livelihood 6, impression 7).

## HeatShift Guard (self-scored, evidence-linked)
- Impact 17/20 — 2.4B workers exposed (ILO 2024); Arab states 83.6%;
  payer pain is regulatory + injury + lost hours. Docked: no deployment yet.
- Novelty/gap 12/15 — combination gap within searched sources (cheap-input
  ML + conformal bound + optimizer + Arabic sheet); each ingredient exists.
- Depth 16/20 — physics, features, model, policy, optimizer, report, CLI,
  Action; ADRs; failure modes. Docked: compact model, no instrument data.
- Measurement/global comparison 13/15 — held-out cities + LOCO + baselines
  on shared inputs + 960-day policy backtest. Docked: coverage below
  nominal (86.7%/83.5% vs 90%), reference is physics-estimated.
- Production/security 8/10 — zero deps, offline, deterministic, audit hash,
  22 tests, CI matrix, SECURITY/CONTRIBUTING. Docked: no release/pilot yet.
- Presentation/adoption/livelihood 8/10 — English README, Arabic RTL sheet,
  named payer, price anchors, open-core model. Docked: no customers/revenue.
- Acceptance impression 8/10 — global problem, honest limits, reproducible.
Total: 82/100. Beats Wuduh (70) overall and clearly in impact, measurement,
and livelihood/presentation; no regression in depth/measurement/security.

## Harsh-judge review (pre-publish)
1. "Your WBGT is not measured." True — disclosed everywhere; screening only.
2. "Coverage misses nominal." True — printed; screening gates on top.
3. "Optimizer buys safety with minutes." True — backtest states both sides.
4. "Jurisdiction packs may be stale." Mitigated: verify-notice labels, citations.
5. "No users." True — pilot is next step, not claimed.
Verdict: publishable as v0.1.0 screening tool with limits front-page;
NOT a compliance or medical claim. Gate: PASS for publish under those claims.
