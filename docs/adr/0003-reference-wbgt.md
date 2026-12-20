# ADR 0003 — Physics-estimated reference WBGT, disclosed
Status: accepted, 2026-12-20.
Context: no open instrument-WBGT dataset covers 16 hot climates over
2019-2025; waiting for one means shipping nothing to exposed crews.
Decision: reference = Stull (2011) wet-bulb + Dimiceli-Piltz globe energy
balance over ERA5-based Open-Meteo variables (CC BY 4.0). Every report and
the README state "screening estimate only", in English and Arabic.
Consequences: absolute accuracy vs instruments is unproven; relative
comparisons (variants, baselines, policy backtest) are valid on shared
inputs. Instrument-calibration mode is roadmap item one.
