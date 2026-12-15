#!/usr/bin/env python3
"""Download the public Google Sheet as CSV and write data/solar.csv.

Usage: update_data.py <raw_export.csv> <output.csv>
The workflow downloads the sheet's CSV export first, then runs this to clean it.
Exits non-zero (and writes nothing) if the data fails sanity checks.
"""
import csv, re, sys
from datetime import datetime

HEADER = ["month", "generated_kwh", "consumed_kwh", "net_kwh", "total_cost",
          "saved", "days", "overgen_rate", "retail_rate"]


def num(text):
    """Parse '1,006', '$99.79', '-$6.74', '(6.74)' or '' into a float, or None."""
    t = (text or "").strip()
    if not t:
        return None
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").replace("$", "").replace(",", "").replace(" ", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


def fmt(v):
    if v is None:
        return ""
    return str(int(v)) if float(v).is_integer() else repr(round(v, 8))


def main(raw_path, out_path):
    with open(raw_path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    start = next((i for i, r in enumerate(rows) if r and r[0].strip().lower() == "bill date"), None)
    if start is None:
        sys.exit("Header row 'Bill Date' not found: is the sheet still shared by link?")
    out = []
    for r in rows[start + 1:]:
        r = r + [""] * (9 - len(r))
        try:
            month = datetime.strptime(r[0].strip(), "%b %Y").strftime("%Y-%m")
        except ValueError:
            continue
        gen, con = num(r[1]), num(r[2])
        if gen is None or con is None:   # empty placeholder row for a future month
            continue
        net = num(r[3])
        if net is None:
            net = con - gen
        cost, saved = num(r[4]), num(r[5])
        if cost is None or saved is None:
            sys.exit(f"{month}: missing Total Cost or Amount Saved")
        out.append([month, gen, con, net, cost, saved, num(r[6]), num(r[7]), num(r[8])])
    months = [r[0] for r in out]
    if len(out) < 48 or months[0] != "2022-12":
        sys.exit(f"Unexpected data: {len(out)} rows, first month {months[:1]}")
    if months != sorted(set(months)):
        sys.exit("Months are duplicated or out of order")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for r in out:
            w.writerow([r[0]] + [fmt(v) for v in r[1:]])
    print(f"Wrote {len(out)} rows, {months[0]} to {months[-1]}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
