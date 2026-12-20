# Security policy

## Scope
HeatShift Guard runs fully offline: CSV in, files out, no network calls at
inference, no personal data, no location tracking, zero runtime
dependencies. The main risks are therefore (a) unsafe output from crafted
or erroneous inputs, and (b) supply-chain integrity of releases.

## Reporting
Report vulnerabilities privately to the maintainer (email on the GitHub
profile) with a reproducing input file. Please do not open a public issue
for anything that could make a plan less safe than stated. Expect an
acknowledgement within 7 days; safety-relevant fixes ship as patch
releases with a CHANGELOG entry naming the failure mode.

## Hardening already in place
- Missing hours are no-work; out-of-envelope inputs are flagged.
- Clothing adjustments are never summed across layers.
- Audit JSON records the input SHA-256 so a disputed plan can be replayed.
- Decisions use the conformal upper bound, not the mean estimate.
