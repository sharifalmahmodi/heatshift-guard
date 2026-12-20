# Contributing

HeatShift Guard is safety-adjacent software. Contributions are welcome;
the bar is evidence.

## Ground rules
- **No claim without a measurement.** Model or policy changes must update
  `docs/evaluation.json` via `scripts/train.py` and state held-out numbers,
  including where they get worse.
- **Safety constraints are hard.** Rest, hydration, acclimatization, and
  stop rules are never optimizer trade-offs. A PR that weakens them needs
  a cited standard (ACGIH/ISO/NIOSH/national regulation), not an opinion.
- **Offline tests.** The suite must pass with no network:
  `python -m unittest discover -s tests -v`.
- **Zero runtime dependencies** is a feature for low-connectivity sites;
  training-time numpy is the only exception.
- **Jurisdiction packs** cite the official instrument (decree/decision
  number and date) and carry a "verify current notice" label.
- **Translations** of the supervisor sheet must keep the symptoms-override
  warning verbatim in meaning; native-speaker review required.

## Workflow
1. Open an issue describing the problem and evidence first for anything
   touching policy thresholds.
2. Branch, change, add/adjust tests, update CHANGELOG under Unreleased.
3. PR description: what changed, measured effect, what you did not test.

## Code of conduct
See `CODE_OF_CONDUCT.md`. Support expectations: `docs/operations-and-safety.md`.
