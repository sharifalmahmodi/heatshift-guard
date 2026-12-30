# Benchmarks — rerun them yourself

Every number in the README comes from `docs/evaluation.json`, produced by
the shipped scripts on Open-Meteo archive data (ERA5-based, CC BY 4.0).
Nothing is hand-typed from a notebook.

## Rerun

```bash
python scripts/fetch_data.py      # downloads hourly archive data, 16 cities
python scripts/train.py           # refits, rewrites model.json + evaluation.json
python -m unittest discover -s tests -v
heatshift plan examples/doha-july-day.csv --lat 25.28 --jurisdiction qatar
```

## What is compared, on shared inputs

| Method | Held-out-city MAE | Danger-zone MAE (ref ≥ 28 °C) | Upper-90 coverage |
|---|---|---|---|
| HeatShift cheap (T/RH/time/lat) | 0.69 °C | 0.88 | 86.9% |
| HeatShift cheap + wind | 0.26 °C | 0.23 | 84.2% |
| Simplified WBGT (Australian BOM) | 3.47 °C | 3.22 | — (bias +3.4 °C) |
| Shade assumption (globe = air) | 1.46 °C | 2.37 | — (bias −1.46 °C, unsafe) |

Held-out cities (Aden, Baghdad, Dhaka, Seville) were never trained on;
leave-one-city-out mean MAE is 0.585 °C, worst city 0.95 °C (Bangkok).
Policy backtest: 960 held-out-city days, Jun–Sep 2024–2025, moderate
workload, Qatar rules — optimizer 19.7 violation-min/day at 342 work-min
vs fixed 06:00–14:00 at 284.3 and fixed midday-ban split at 144.6.

## Contract benchmarks (input-integrity slices)

Each depth slice ships a rerunnable benchmark with pre-registered bars
and a committed JSON result: `scripts/conformal_benchmark.py`,
`hour_identity_benchmark.py`, `artifact_integrity_benchmark.py`,
`plan_parameter_benchmark.py`, `ci_gate_benchmark.py`,
`gate_contract_benchmark.py`, and (0.8.0)
`duplicate_key_benchmark.py` -> `docs/duplicate-key.json`: duplicate
CSV columns / JSON keys and `NaN`/`Infinity` tokens refused by name at
the CSV, gate-scenario and model-artifact doors (measured on 0.7.0:
duplicate `temp_c` column erased a 48 °C day to a calm 25 °C plan,
615 work minutes, audit exit 0; after: refused 6/6 + 5/5 + 4/4 + 4/4,
controls byte-identical). Headline metrics above were not re-run for
0.8.0.

## Honest limits

- Reference WBGT is a physics estimate (Stull wet-bulb + Dimiceli–Piltz
  globe) from reanalysis variables, **not instrument truth**. A field
  study against a calibrated WBGT instrument is the decisive next
  evaluation and is not claimed as done.
- Nominal 90% upper-bound coverage is not fully achieved on unseen
  cities (86.9% / 84.2%). Screening criteria gate the plan on top of the
  bound for exactly this reason.
- Presence cost is reported (`presence_minutes`, `work_density`,
  low-density warning): safety bought with idle presence is visible.
