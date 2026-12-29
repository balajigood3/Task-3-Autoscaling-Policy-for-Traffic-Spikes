#!/usr/bin/env python3
"""Check a cleaned planning trace for the Jharokha Tickets (fictional) autoscaling task.

Usage:
    python tools/check_trace.py data/clean_trace.csv

Prints one PASS or FAIL line per check and exits with code 0 only when all pass.
It checks the shape of your file and compares a few facts with the raw export.
It does not clean the data for you. Standard library only (Python 3.9+).
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
FACTS = json.loads((Path(__file__).resolve().parent / "trace-facts.json").read_text(encoding="utf-8"))


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python tools/check_trace.py data/clean_trace.csv")
        return 1
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"FAIL  file not found: {path}")
        return 1
    results = []

    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    header, body = (rows[0] if rows else []), rows[1:]

    results.append((header == ["minute_utc", "requests"], "T1",
                    "header is exactly minute_utc,requests" if header == ["minute_utc", "requests"]
                    else f"header must be exactly minute_utc,requests (found {header})"))

    # T2 continuity
    start = datetime.strptime(FACTS["first_minute_utc"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    msg = None
    times, values = [], []
    for i, r in enumerate(body):
        if len(r) != 2:
            msg = msg or f"line {i + 2} does not have 2 columns"
            continue
        try:
            t = datetime.strptime(r[0], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
        except ValueError:
            msg = msg or f"line {i + 2}: '{r[0]}' is not written like 2026-11-02T00:00Z"
            continue
        expect = start + timedelta(minutes=i)
        if t != expect and msg is None:
            msg = f"line {i + 2}: found {r[0]}, expected {expect:%Y-%m-%dT%H:%MZ} (gap, duplicate, wrong order or wrong time zone)"
        times.append(t)
        values.append(r[1])
    if len(body) != FACTS["rows"] and msg is None:
        msg = f"{len(body)} data rows, expected {FACTS['rows']} (14 days x 1,440 minutes)"
    results.append((msg is None, "T2", msg or f"{FACTS['rows']} rows, one per minute, in order, all UTC"))

    # T3 values
    ints = []
    bad = None
    for i, v in enumerate(values):
        try:
            x = int(v)
            if x < 0:
                bad = bad or f"line {i + 2}: negative value {v}"
            ints.append(x)
        except ValueError:
            bad = bad or f"line {i + 2}: '{v}' is not a whole number"
            ints.append(0)
    results.append((bad is None, "T3", bad or "every requests value is a whole number >= 0"))

    by_time = {t.strftime("%Y-%m-%dT%H:%MZ"): x for t, x in zip(times, ints)}

    # T4 spot checks against the raw export
    wrong = [(m, exp, by_time.get(m)) for m, exp in FACTS["spot_checks"] if by_time.get(m) != exp]
    results.append((not wrong, "T4",
                    f"{len(FACTS['spot_checks'])} spot checks match the raw export" if not wrong else
                    f"{len(wrong)} of {len(FACTS['spot_checks'])} spot checks differ, e.g. {wrong[0][0]} "
                    f"should be {wrong[0][1]}, found {wrong[0][2]}"))

    # T5 filled minutes
    bad_fill = []
    for run in FACTS["filled_runs"]:
        t0 = datetime.strptime(run["from_utc"], "%Y-%m-%dT%H:%MZ")
        for k in range(run["minutes"]):
            key = (t0 + timedelta(minutes=k)).strftime("%Y-%m-%dT%H:%MZ")
            v = by_time.get(key)
            if v is None or not run["low"] <= v <= run["high"]:
                bad_fill.append(key)
    results.append((not bad_fill, "T5",
                    f"all {len(FACTS['filled_runs'])} missing or unknown stretches are filled with plausible values"
                    if not bad_fill else f"{len(bad_fill)} filled minutes look wrong, e.g. {bad_fill[0]} "
                                         f"(compare with the minutes just before and after)"))

    # T6 night spikes
    lo_h, lo_m = map(int, FACTS["night_window_ist"][0].split(":"))
    hi_h, hi_m = map(int, FACTS["night_window_ist"][1].split(":"))
    nights: dict[str, list[int]] = {}
    for t, x in zip(times, ints):
        ist = t.astimezone(IST)
        mins = ist.hour * 60 + ist.minute
        if lo_h * 60 + lo_m <= mins < hi_h * 60 + hi_m:
            nights.setdefault(ist.strftime("%Y-%m-%d"), []).append(x)
    spikes = []
    for day, xs in sorted(nights.items()):
        if len(xs) >= 60:
            med = statistics.median(xs)
            if max(xs) > FACTS["night_spike_factor"] * med:
                spikes.append(f"night of {day} IST (max {max(xs)}, median {int(med)})")
    results.append((not spikes, "T6",
                    "no unexplained night-time spikes" if not spikes else
                    "night-time traffic that customers did not make? " + "; ".join(spikes)))

    # T7 total
    total = sum(ints)
    ref = FACTS["total_requests"]
    diff = 100.0 * (total - ref) / ref
    ok = abs(diff) <= FACTS["total_tolerance_pct"]
    results.append((ok, "T7", f"total requests {total:,} is within {FACTS['total_tolerance_pct']}% of the expected total"
                    if ok else f"total requests {total:,} is {diff:+.2f}% away from the expected total"))

    for ok, code, text in results:
        print(f"{'PASS' if ok else 'FAIL'}  {code}  {text}")
    n_fail = sum(1 for ok, _, _ in results if not ok)
    print(f"RESULT: {len(results)} checks, {len(results) - n_fail} PASS, {n_fail} FAIL")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
