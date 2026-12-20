# ADR 0001 — Compact regression over gradient boosting
Status: accepted, 2026-12-20.
Context: runtime must be zero-dependency and offline for low-connectivity
sites; a GBM would need a runtime library or a large exported tree dump.
Decision: compact regression on physics-informed features; coefficients in
data/model.json. Consequences: held-out-city MAE 0.69 °C cheap / 0.26 °C
+wind — far better than the simplified formula (3.47 °C) crews use, likely
worse than a tuned GBM. Revisit if a stdlib-only tree evaluator with
auditable size beats it on held-out cities, measured, not assumed.
