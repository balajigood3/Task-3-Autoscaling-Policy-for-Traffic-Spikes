#!/usr/bin/env python3
"""Autoscaling simulator for the Jharokha Tickets (fictional) app tier.

Replays a one-minute request trace against an autoscaling policy and reports
overload minutes, cost and scaling activity. The model is described in
SCALING-MODEL.md. Standard library only (Python 3.9+).

Usage:
    python simulator/autoscale_sim.py --policy policies/baseline-current.json --trace data/clean_trace.csv
    python simulator/autoscale_sim.py --policy my.json --trace data/clean_trace.csv \
        --timeline out/timeline.csv --json out/result.json

The trace must be clean: header "minute_utc,requests", one row per minute,
no gaps, no duplicates, UTC times written like 2026-11-02T00:00Z.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---- model constants (see SCALING-MODEL.md) -------------------------------------
CAPACITY_RPM = 1200          # requests per minute one in-service instance handles
BOOT_MIN = 8                 # minutes from launch to serving (cold start)
WARM_BOOT_MIN = 2            # minutes from launch to serving when taken from the warm pool
DRAIN_MIN = 2                # minutes a removed instance is still billed while it drains
QUOTA = 48                   # account quota for app instances in in-west-1
PRICE_PER_HOUR = 5.60        # INR per instance-hour (booting, serving or draining)
WARM_PRICE_PER_HOUR = 1.10   # INR per warm-pool instance-hour
SCALE_IN_FRACTION = 0.10     # one scale-in action removes at most 10% of in-service instances (at least 1)

POLICY_KEYS = {"name", "description", "min_instances", "max_instances", "target_tracking",
               "step_scaling", "warm_pool_size", "scheduled_actions"}
TT_KEYS = {"target_utilisation_pct", "metric_window_min", "scale_out_cooldown_min", "scale_in_cooldown_min"}
STEP_KEYS = {"when_utilisation_above_pct", "add_instances"}
SCHED_KEYS = {"name", "start_utc", "end_utc", "min_instances"}


class InputError(Exception):
    pass


def parse_utc(text: str, where: str) -> datetime:
    t = str(text).strip()
    if not t.endswith("Z"):
        raise InputError(f"{where}: '{t}' must be a UTC time ending in Z, like 2026-11-08T05:00Z")
    for fmt in ("%Y-%m-%dT%H:%MZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(t, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    raise InputError(f"{where}: '{t}' is not in the form 2026-11-08T05:00Z")


def _int(v, lo, hi, where):
    if isinstance(v, bool) or not isinstance(v, int):
        raise InputError(f"{where} must be a whole number")
    if not lo <= v <= hi:
        raise InputError(f"{where} must be between {lo} and {hi} (got {v})")
    return v


def _num(v, lo, hi, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise InputError(f"{where} must be a number")
    if not lo <= v <= hi:
        raise InputError(f"{where} must be between {lo} and {hi} (got {v})")
    return float(v)


def load_policy(path: Path) -> dict:
    try:
        p = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise InputError(f"{path.name} is not valid JSON: {e}")
    unknown = set(p) - POLICY_KEYS
    if unknown:
        raise InputError(f"unknown policy keys: {sorted(unknown)} (allowed: {sorted(POLICY_KEYS)})")
    pol = {"name": str(p.get("name", path.stem))}
    pol["min_instances"] = _int(p.get("min_instances"), 2, QUOTA, "min_instances")
    pol["max_instances"] = _int(p.get("max_instances"), 2, QUOTA, "max_instances")
    if pol["min_instances"] > pol["max_instances"]:
        raise InputError("min_instances is larger than max_instances")
    tt = p.get("target_tracking")
    if not isinstance(tt, dict):
        raise InputError("target_tracking is required")
    if set(tt) != TT_KEYS:
        raise InputError(f"target_tracking needs exactly these keys: {sorted(TT_KEYS)}")
    pol["target"] = _num(tt["target_utilisation_pct"], 30, 90, "target_utilisation_pct")
    pol["window"] = _int(tt["metric_window_min"], 1, 10, "metric_window_min")
    pol["out_cd"] = _int(tt["scale_out_cooldown_min"], 0, 60, "scale_out_cooldown_min")
    pol["in_cd"] = _int(tt["scale_in_cooldown_min"], 0, 60, "scale_in_cooldown_min")
    steps = p.get("step_scaling", []) or []
    if not isinstance(steps, list) or len(steps) > 3:
        raise InputError("step_scaling must be a list with at most 3 steps")
    pol["steps"] = []
    for i, s in enumerate(steps):
        if set(s) != STEP_KEYS:
            raise InputError(f"step_scaling[{i}] needs exactly: {sorted(STEP_KEYS)}")
        pol["steps"].append((_num(s["when_utilisation_above_pct"], 50, 200, f"step_scaling[{i}] threshold"),
                             _int(s["add_instances"], 1, 20, f"step_scaling[{i}].add_instances")))
    pol["steps"].sort(reverse=True)
    pol["warm"] = _int(p.get("warm_pool_size", 0), 0, 12, "warm_pool_size")
    sched = p.get("scheduled_actions", []) or []
    if not isinstance(sched, list) or len(sched) > 40:
        raise InputError("scheduled_actions must be a list with at most 40 entries")
    pol["sched"] = []
    for i, s in enumerate(sched):
        extra = set(s) - SCHED_KEYS
        if extra or not {"start_utc", "end_utc", "min_instances"} <= set(s):
            raise InputError(f"scheduled_actions[{i}] needs start_utc, end_utc, min_instances (and optional name)")
        a = parse_utc(s["start_utc"], f"scheduled_actions[{i}].start_utc")
        b = parse_utc(s["end_utc"], f"scheduled_actions[{i}].end_utc")
        if b <= a:
            raise InputError(f"scheduled_actions[{i}]: end_utc must be after start_utc")
        if b - a > timedelta(hours=12):
            raise InputError(f"scheduled_actions[{i}]: a window may be at most 12 hours long")
        m = _int(s["min_instances"], 2, QUOTA, f"scheduled_actions[{i}].min_instances")
        if m > pol["max_instances"]:
            raise InputError(f"scheduled_actions[{i}].min_instances is above max_instances")
        pol["sched"].append((a, b, m, str(s.get("name", f"action {i + 1}"))))
    return pol


def load_trace(path: Path) -> tuple[datetime, list[int]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        r = csv.reader(f)
        header = next(r, None)
        if header != ["minute_utc", "requests"]:
            raise InputError(f"trace header must be exactly 'minute_utc,requests' (got {header})")
        start = None
        prev = None
        demand: list[int] = []
        for lineno, row in enumerate(r, start=2):
            if len(row) != 2:
                raise InputError(f"trace line {lineno}: expected 2 columns")
            t = parse_utc(row[0], f"trace line {lineno}")
            if t.second:
                raise InputError(f"trace line {lineno}: times must be whole minutes")
            if prev is not None and t != prev + timedelta(minutes=1):
                raise InputError(f"trace line {lineno}: {row[0]} does not follow {prev:%Y-%m-%dT%H:%MZ} "
                                 f"(gap, duplicate or wrong order)")
            try:
                v = int(row[1])
            except ValueError:
                raise InputError(f"trace line {lineno}: requests '{row[1]}' is not a whole number")
            if v < 0:
                raise InputError(f"trace line {lineno}: requests is negative")
            start = start or t
            prev = t
            demand.append(v)
    if not demand:
        raise InputError("trace is empty")
    return start, demand


def simulate(pol: dict, start: datetime, demand: list[int], timeline: list | None = None) -> dict:
    n = len(demand)
    # scheduled minimum per minute
    sched_min = [0] * n
    for a, b, m, _ in pol["sched"]:
        i0 = max(0, int((a - start).total_seconds() // 60))
        i1 = min(n, int((b - start).total_seconds() // 60))
        for i in range(i0, i1):
            sched_min[i] = max(sched_min[i], m)

    in_service = max(pol["min_instances"], sched_min[0])
    pending: list[int] = []
    draining: list[int] = []
    warm_ready = pol["warm"]
    warm_refill: list[int] = []
    last_out = -10 ** 9
    last_in = -10 ** 9
    util: list[float] = []
    over_min = 0
    streak = longest = 0
    overflow = 0
    inst_minutes = 0
    outs = ins = 0
    max_in = in_service
    min_in = in_service
    util_sum = 0.0

    for t in range(n):
        if pending:
            ready = [x for x in pending if x <= t]
            if ready:
                in_service += len(ready)
                pending = [x for x in pending if x > t]
        if warm_refill:
            done = [x for x in warm_refill if x <= t]
            warm_ready += len(done)
            warm_refill = [x for x in warm_refill if x > t]
        if draining:
            draining = [x for x in draining if x > t]

        eff_min = max(pol["min_instances"], sched_min[t])
        cap = in_service * CAPACITY_RPM
        d = demand[t]
        over = max(0, d - cap)
        if over > 0:
            over_min += 1
            streak += 1
            longest = max(longest, streak)
        else:
            streak = 0
        overflow += over
        u = 100.0 * d / cap
        util.append(u)
        util_sum += min(u, 100.0)
        max_in = max(max_in, in_service)
        min_in = min(min_in, in_service)

        # ---- autoscaler decision, using metrics up to the previous minute
        current = in_service + len(pending)
        launch = 0
        if current < eff_min:
            launch = eff_min - current
        elif t >= 1:
            w = util[max(0, t - pol["window"]):t]
            U = sum(w) / len(w)
            desired = math.ceil(in_service * U / pol["target"] - 1e-9)
            for thr, add in pol["steps"]:
                if U > thr:
                    desired = max(desired, current + add)
                    break
            desired = min(max(desired, eff_min), pol["max_instances"])
            if desired > current and t - last_out >= pol["out_cd"]:
                launch = desired - current
            elif (desired < in_service and not pending and t - last_in >= pol["in_cd"]
                  and t - last_out >= pol["in_cd"]):
                k = min(in_service - desired, max(1, int(in_service * SCALE_IN_FRACTION)))
                in_service -= k
                draining += [t + DRAIN_MIN] * k
                last_in = t
                ins += 1
        if launch > 0:
            from_warm = min(launch, warm_ready)
            warm_ready -= from_warm
            warm_refill += [t + BOOT_MIN] * from_warm
            pending += [t + WARM_BOOT_MIN] * from_warm + [t + BOOT_MIN] * (launch - from_warm)
            last_out = t
            outs += 1

        billed = in_service + len(pending) + len(draining)
        inst_minutes += billed
        if timeline is not None:
            timeline.append(((start + timedelta(minutes=t)).strftime("%Y-%m-%dT%H:%MZ"), d, in_service,
                             len(pending), cap, over, eff_min))

    total = sum(demand)
    inst_hours = inst_minutes / 60.0
    warm_hours = pol["warm"] * n / 60.0
    cost = inst_hours * PRICE_PER_HOUR + warm_hours * WARM_PRICE_PER_HOUR
    return {
        "policy": pol["name"],
        "minutes": n,
        "first_minute_utc": start.strftime("%Y-%m-%dT%H:%MZ"),
        "total_requests": total,
        "overloaded_minutes": over_min,
        "longest_overload_streak_min": longest,
        "overflow_requests": overflow,
        "overflow_pct": round(100.0 * overflow / total, 4) if total else 0.0,
        "instance_hours": round(inst_hours, 1),
        "warm_pool_hours": round(warm_hours, 1),
        "cost_inr": round(cost, 2),
        "scale_out_actions": outs,
        "scale_in_actions": ins,
        "max_in_service": max_in,
        "min_in_service": min_in,
        "avg_utilisation_pct": round(util_sum / n, 1),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Replay a request trace against an autoscaling policy.")
    ap.add_argument("--policy", required=True)
    ap.add_argument("--trace", required=True)
    ap.add_argument("--timeline", help="write a per-minute CSV here")
    ap.add_argument("--json", help="write the result as JSON here")
    args = ap.parse_args(argv)
    try:
        pol = load_policy(Path(args.policy))
        start, demand = load_trace(Path(args.trace))
    except FileNotFoundError as e:
        print(f"ERROR: file not found: {e.filename}")
        return 1
    except InputError as e:
        print(f"ERROR: {e}")
        return 1
    tl = [] if args.timeline else None
    res = simulate(pol, start, demand, tl)
    if tl is not None:
        out = Path(args.timeline)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["minute_utc", "demand", "in_service", "pending", "capacity", "overflow", "effective_min"])
            w.writerows(tl)
    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    width = max(len(k) for k in res)
    for k, v in res.items():
        print(f"{k.ljust(width)}  {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
