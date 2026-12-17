#!/usr/bin/env python3
"""Merge a one-time backfill of daily production into data/enphase_daily.csv.

Usage: merge_backfill.py <enphase_backfill.csv> <data_dir>

The backfill comes from home-assistant/backfill.js (Home Assistant's long-term statistics).
Only days that aren't already recorded, and that come before the nightly upload's own
starting point, are added; nightly data always wins. Implausible days (negative, or more
than MAX_KWH) are dropped and reported, since a counter reset shows up as one huge day.
"""
import csv, json, os, sys
from datetime import date

MAX_KWH = 200   # far above what this system can make in a day


def main(src, data_dir):
    with open(src, newline="", encoding="utf-8") as f:
        new = [(r["date"], float(r["production_kwh"])) for r in csv.DictReader(f) if r.get("production_kwh")]
    path = os.path.join(data_dir, "enphase_daily.csv")
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    have = {r["date"] for r in rows}
    last = json.load(open(os.path.join(data_dir, "enphase_last.json"), encoding="utf-8"))
    limit = date.fromisoformat(last["day"])
    added, dropped = [], []
    for d, v in new:
        date.fromisoformat(d)   # raises on a malformed date
        if d in have or date.fromisoformat(d) > limit:
            continue
        if not 0 <= v <= MAX_KWH:
            dropped.append((d, v))
            continue
        added.append({"date": d, "production_kwh": f"{v:.3f}".rstrip("0").rstrip("."), "est": "0"})
    rows = sorted(rows + added, key=lambda r: r["date"])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "production_kwh", "est"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Added {len(added)} days" + (f" ({added[0]['date']} to {added[-1]['date']})" if added else ""))
    for d, v in dropped:
        print(f"Dropped {d}: {v} kWh looks like a counter glitch")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
