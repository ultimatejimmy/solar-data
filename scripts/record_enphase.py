#!/usr/bin/env python3
"""Record a nightly Enphase snapshot sent by Home Assistant.

Usage: record_enphase.py <event.json> <data_dir>

The event is a GitHub repository_dispatch payload whose client_payload holds
lifetime counters read just after midnight (see home-assistant/solar_dashboard.yaml):

  {"time": "2026-12-17T00:05:00-06:00",       # when HA read the counters (local time)
   "production": 51234.5,                      # kWh, lifetime, whole system
   "consumption": 61234.5, "import": ..., "export": ...,   # kWh, lifetime; null without CTs
   "panels": {"<serial>": 1234.5, ...}}        # kWh, lifetime, per microinverter

What gets written (and so becomes public), on purpose:
  enphase_daily.csv   date, production_kwh, est   one row per day (est=1: spread over a gap)
  panels_daily.csv    date, then one kWh column per panel (named by the end of its serial)
  enphase_months.csv  the lifetime counters as of the FIRST snapshot of each month only.
                      Consumption is never stored at daily resolution: git keeps every
                      commit, and daily consumption shows when nobody is home.
  enphase_last.json   the latest production and panel counters (needed for the next diff)
Exits non-zero and writes nothing if the payload looks wrong.
"""
import csv, json, os, sys
from datetime import date, datetime, timedelta


def labels(serials):
    """Name panels by the last 4 digits of their serial: enough to find one in the Enphase
    app, without publishing full serial numbers. Uses 6 digits if 4 would collide."""
    serials = [str(s) for s in serials]
    n = 4 if len({s[-4:] for s in serials}) == len(serials) else 6
    return {s: "…" + s[-n:] for s in serials}


def num(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v == v else None   # drop NaN


def read_csv(path):
    if not os.path.exists(path):
        return [], []
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        rows = list(r)
    return (rows[0], rows[1:]) if rows else ([], [])


def write_csv(path, header, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    os.replace(tmp, path)


def fmt(v):
    return "" if v is None else f"{v:.3f}".rstrip("0").rstrip(".")


def main(event_path, data_dir):
    with open(event_path, encoding="utf-8") as f:
        p = json.load(f).get("client_payload") or {}
    try:
        t = datetime.fromisoformat(p["time"])
    except (KeyError, TypeError, ValueError):
        sys.exit("Payload has no valid 'time'")
    prod = num(p.get("production"))
    if prod is None or prod <= 0:
        sys.exit(f"Payload has no valid lifetime production: {p.get('production')!r}")
    raw = p.get("panels") or {}
    names = labels(raw)
    panels = {names[str(k)]: num(v) for k, v in raw.items()}
    panels = {k: v for k, v in panels.items() if v is not None and v > 0}
    last_path = os.path.join(data_dir, "enphase_last.json")
    last = json.load(open(last_path, encoding="utf-8")) if os.path.exists(last_path) else None
    # The nightly run (00:05) closes the day before. Anything else is a manual test run: it only
    # sets a starting point if there is none yet, and the next nightly run starts counting from
    # there without filing a partial day.
    if not t.hour < 4:
        if last and not last.get("partial"):
            print(f"Not a nightly snapshot ({t.isoformat()}); ignored")
            return
        os.makedirs(data_dir, exist_ok=True)
        with open(last_path, "w", encoding="utf-8") as f:
            json.dump({"day": t.date().isoformat(), "partial": True, "production": prod, "panels": panels},
                      f, indent=0, sort_keys=True)
            f.write("\n")
        print(f"Manual run at {t.isoformat()}: saved as the starting point for tonight's snapshot")
        return
    day = (t - timedelta(hours=4)).date()
    if last and last.get("partial"):
        last = dict(last, day=(day - timedelta(days=1)).isoformat(), production=prod, panels=panels)   # start fresh: no rows tonight
        skip_rows = True
    else:
        skip_rows = False
    if last and not skip_rows and date.fromisoformat(last["day"]) >= day:
        print(f"Already have {last['day']}; nothing to do")
        return

    # Daily production: the counter difference, spread evenly over any missed days.
    dh, drows = read_csv(os.path.join(data_dir, "enphase_daily.csv"))
    dh = dh or ["date", "production_kwh", "est"]
    if last and not skip_rows:
        gap = (day - date.fromisoformat(last["day"])).days
        diff = prod - last["production"]
        if diff < 0 or diff > 300 * gap:       # counter reset or a bad read: start over
            print(f"Production counter jumped ({last['production']} -> {prod}); skipping {day}")
        else:
            for i in range(gap):
                d = date.fromisoformat(last["day"]) + timedelta(days=i + 1)
                drows.append([d.isoformat(), fmt(diff / gap), "1" if gap > 1 else "0"])

    # Daily output per panel, same idea. New or replaced panels get a new column.
    ph, prows = read_csv(os.path.join(data_dir, "panels_daily.csv"))
    cols = ph[1:] if ph else []
    if last and panels and not skip_rows:
        gap = (day - date.fromisoformat(last["day"])).days
        today = {}
        for k, v in panels.items():
            before = (last.get("panels") or {}).get(k)
            if before is not None and 0 <= v - before <= 5 * gap:   # one panel: at most ~5 kWh a day
                today[k] = (v - before) / gap
        for k in sorted(today):
            if k not in cols:
                cols.append(k)
                prows = [r + [""] for r in prows]
        for i in range(gap):
            d = date.fromisoformat(last["day"]) + timedelta(days=i + 1)
            prows.append([d.isoformat()] + [fmt(today.get(k)) for k in cols])

    # Monthly marks: only the first snapshot of each month.
    mh, mrows = read_csv(os.path.join(data_dir, "enphase_months.csv"))
    mh = mh or ["date", "production", "consumption", "import", "export"]
    month = (day + timedelta(days=1)).isoformat()[:7]   # the month this snapshot opens
    mark = [(day + timedelta(days=1)).isoformat(), fmt(prod), fmt(num(p.get("consumption"))),
            fmt(num(p.get("import"))), fmt(num(p.get("export")))]
    # If this month's mark predates the import/export sensors, replace it once with a complete one,
    # so the first full period doesn't have to wait for next month.
    if mrows and mrows[-1][0][:7] == month and (mrows[-1][3] == "" or mrows[-1][4] == "") and mark[3] and mark[4]:
        mrows[-1] = mark
    elif not any(r[0][:7] == month for r in mrows):
        mrows.append([(day + timedelta(days=1)).isoformat(), fmt(prod),
                      fmt(num(p.get("consumption"))), fmt(num(p.get("import"))), fmt(num(p.get("export")))])

    os.makedirs(data_dir, exist_ok=True)
    write_csv(os.path.join(data_dir, "enphase_daily.csv"), dh, drows)
    if cols:
        write_csv(os.path.join(data_dir, "panels_daily.csv"), ["date"] + cols, prows)
    write_csv(os.path.join(data_dir, "enphase_months.csv"), mh, mrows)
    with open(last_path, "w", encoding="utf-8") as f:
        json.dump({"day": day.isoformat(), "production": prod, "panels": panels}, f, indent=0, sort_keys=True)
        f.write("\n")
    print(f"Starting point set after a manual run; counting from {day + timedelta(days=1)}" if skip_rows
          else f"Recorded {day}: {len(panels)} panels")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
