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
| HeatShift cheap (T/RH/time/lat) | 0.69 °C | 0.88 | 86.7% |
| HeatShift cheap + wind | 0.26 °C | 0.23 | 83.5% |
| Simplified WBGT (Australian BOM) | 3.47 °C | 3.22 | — (bias +3.4 °C) |
| Shade assumption (globe = air) | 1.46 °C | 2.37 | — (bias −1.46 °C, unsafe) |

Held-out cities (Aden, Baghdad, Dhaka, Seville) were never trained on;
leave-one-city-out mean MAE is 0.585 °C, worst city 0.95 °C (Bangkok).
Policy backtest: 960 held-out-city days, Jun–Sep 2024–2025, moderate
workload, Qatar rules — optimizer 19.7 violation-min/day at 342 work-min
vs fixed 06:00–14:00 at 284.3 and fixed midday-ban split at 144.6.

## Honest limits

- Reference WBGT is a physics estimate (Stull wet-bulb + Dimiceli–Piltz
  globe) from reanalysis variables, **not instrument truth**. A field
  study against a calibrated WBGT instrument is the decisive next
  evaluation and is not claimed as done.
- Nominal 90% upper-bound coverage is not fully achieved on unseen
  cities (86.7% / 83.5%). Screening criteria gate the plan on top of the
  bound for exactly this reason.
- Presence cost is reported (`presence_minutes`, `work_density`,
  low-density warning): safety bought with idle presence is visible.
