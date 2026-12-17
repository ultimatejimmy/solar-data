#!/usr/bin/env python3
"""Merge a one-time backfill of daily production into data/enphase_daily.csv.

Usage: merge_backfill.py <enphase_backfill.csv> <data_dir>

The backfill comes from home-assistant/backfill.js (Home Assistant's long-term statistics).
Only days that aren't already recorded, and that come before the nightly upload's own
starting point, are added; nightly data always wins.

Outages: when Home Assistant missed days, they show up as missing dates or 0 kWh, then one
day with the catch-up total. That total is spread evenly over the missed days and marked
estimated (est=1). The first day is dropped (it starts whenever the integration was set up).
Anything still implausible is dropped and reported.
"""
import csv, json, os, sys
from datetime import date, timedelta

PEAK_KWH = 110   # more than this system makes on its best day: a catch-up after an outage


def main(src, data_dir):
    with open(src, newline="", encoding="utf-8") as f:
        new = [(r["date"], float(r["production_kwh"])) for r in csv.DictReader(f) if r.get("production_kwh")]
    path = os.path.join(data_dir, "enphase_daily.csv")
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    have = {r["date"] for r in rows}
    last = json.load(open(os.path.join(data_dir, "enphase_last.json"), encoding="utf-8"))
    limit = date.fromisoformat(last["day"])
    days = sorted((date.fromisoformat(d), v) for d, v in new)[1:]   # drop the partial first day
    out, dropped = [], []                                               # out: [date, kWh, est]
    for i, (d, v) in enumerate(days):
        span = [d - timedelta(days=k) for k in range(1, (d - days[i - 1][0]).days)][::-1] if i else []
        # A catch-up (more than a day's maximum) also absorbs the zero days just before it. Zeros
        # followed by a normal day are left alone: those are real, e.g. panels under snow.
        if v > PEAK_KWH:
            while out and out[-1][1] == 0 and not out[-1][2]:
                span.insert(0, out.pop()[0])
        span.append(d)
        each = v / len(span)
        if not 0 <= each <= PEAK_KWH:
            dropped.append((d.isoformat(), v))
            continue
        out += [[x, each, len(span) > 1] for x in span]
    added = [{"date": x.isoformat(), "production_kwh": f"{v:.3f}".rstrip("0").rstrip("."), "est": "1" if e else "0"}
             for x, v, e in out if x.isoformat() not in have and x <= limit]
    rows = sorted(rows + added, key=lambda r: r["date"])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "production_kwh", "est"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Added {len(added)} days" + (f" ({added[0]['date']} to {added[-1]['date']})" if added else ""))
    for d, v in dropped:
        print(f"Dropped {d}: {v} kWh looks like a counter glitch")
    est = [r["date"] for r in added if r["est"] == "1"]
    if est:
        print(f"Spread over outages (estimated): {', '.join(est)}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
