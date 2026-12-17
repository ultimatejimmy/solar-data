#!/usr/bin/env python3
"""Download daily weather history from Open-Meteo and write monthly totals.

Usage: update_weather.py <monthly.csv> [<daily.csv>]
Location comes from the WEATHER_LAT and WEATHER_LON environment variables.
Keep them rounded to one decimal place: about 10 km, which is plenty for
weather and keeps the public repo from pointing at a house.

Columns: month, sun_kwh_m2 (solar energy reaching the ground, summed over the
month), sunshine_h, snow_in, temp_f (mean), days (days of data in the month;
the latest month is usually partial). The optional daily file has date, sun_kwh_m2, snow_in,
temp_f for every day (used to compare each day's output with what its sunlight allowed).
Exits non-zero and writes nothing on error.
"""
import csv, json, os, sys, urllib.error, urllib.parse, urllib.request
from collections import OrderedDict
from datetime import date, timedelta

START = "2022-11-01"   # a month before the first bill


def main(out_path, daily_path=None):
    lat, lon = os.environ.get("WEATHER_LAT"), os.environ.get("WEATHER_LON")
    if not lat or not lon:
        sys.exit("Set WEATHER_LAT and WEATHER_LON")
    end = date.today() - timedelta(days=1)   # recent days come from a model and may be revised; refetched every run
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "start_date": START, "end_date": end.isoformat(),
        "daily": "shortwave_radiation_sum,sunshine_duration,snowfall_sum,temperature_2m_mean",
        "temperature_unit": "fahrenheit", "precipitation_unit": "inch", "timezone": "America/Chicago",
    })
    req = urllib.request.Request("https://archive-api.open-meteo.com/v1/archive?" + q,
                                 headers={"User-Agent": "solar-dashboard"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Open-Meteo HTTP {e.code}: {e.read()[:300]!r}")
    if d.get("error") or "daily" not in d:
        sys.exit(f"Open-Meteo error: {d.get('reason', d)}")
    dl = d["daily"]
    months, daily = OrderedDict(), []
    for i, day in enumerate(dl["time"]):
        rad = dl["shortwave_radiation_sum"][i]
        if rad is None:          # not yet in the archive
            continue
        m = months.setdefault(day[:7], {"rad": 0.0, "sun": 0.0, "snow": 0.0, "temp": [], "days": 0})
        m["rad"] += rad                                  # MJ/m2
        m["sun"] += (dl["sunshine_duration"][i] or 0)    # seconds
        m["snow"] += (dl["snowfall_sum"][i] or 0)        # inches
        if dl["temperature_2m_mean"][i] is not None:
            m["temp"].append(dl["temperature_2m_mean"][i])
        m["days"] += 1
        t = dl["temperature_2m_mean"][i]
        daily.append([day, round(rad / 3.6, 2), round(dl["snowfall_sum"][i] or 0, 2), "" if t is None else round(t, 1)])
    if len(months) < 24:
        sys.exit(f"Only {len(months)} months of weather returned")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["month", "sun_kwh_m2", "sunshine_h", "snow_in", "temp_f", "days"])
        for k, m in months.items():
            t = sum(m["temp"]) / len(m["temp"]) if m["temp"] else ""
            w.writerow([k, round(m["rad"] / 3.6, 1), round(m["sun"] / 3600, 1), round(m["snow"], 1),
                        round(t, 1) if t != "" else "", m["days"]])
    if daily_path:
        with open(daily_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["date", "sun_kwh_m2", "snow_in", "temp_f"])
            w.writerows(daily)
    print(f"Wrote {len(months)} months of weather, {next(iter(months))} to {k}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
