#!/usr/bin/env python3
"""Fetch Open-Meteo archive hourly data (CC BY 4.0) for the 16 study cities.
Raw data is not bundled in the repo; this script reproduces the cache."""
import argparse, os, urllib.parse, urllib.request

CITIES = {"Doha": (25.2854, 51.5310), "Dubai": (25.2048, 55.2708), "Riyadh": (24.7136, 46.6753),
          "Jeddah": (21.4858, 39.1925), "Kuwait_City": (29.3759, 47.9774), "Muscat": (23.5880, 58.3829),
          "Aden": (12.7855, 45.0187), "Sanaa": (15.3694, 44.1910), "Cairo": (30.0444, 31.2357),
          "Baghdad": (33.3152, 44.3661), "Karachi": (24.8608, 67.0011), "Delhi": (28.6139, 77.2090),
          "Dhaka": (23.8103, 90.4125), "Bangkok": (13.7563, 100.5018), "Phoenix": (33.4484, -112.0740),
          "Seville": (37.3891, -5.9845)}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="data-cache")
    args = ap.parse_args(); os.makedirs(args.out, exist_ok=True)
    for name, (lat, lon) in CITIES.items():
        fn = os.path.join(args.out, name + ".json")
        if os.path.exists(fn):
            print(name, "cached"); continue
        q = urllib.parse.urlencode(dict(
            latitude=lat, longitude=lon, start_date="2019-01-01", end_date="2025-12-31",
            hourly="temperature_2m,relative_humidity_2m,dew_point_2m,wind_speed_10m,"
                   "shortwave_radiation,direct_radiation,diffuse_radiation,surface_pressure,cloud_cover",
            timezone="auto", wind_speed_unit="ms"))
        print(name, flush=True)
        with urllib.request.urlopen("https://archive-api.open-meteo.com/v1/archive?" + q, timeout=120) as r:
            open(fn, "wb").write(r.read())
