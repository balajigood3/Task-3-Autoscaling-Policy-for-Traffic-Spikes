# Task 3: Autoscaling Policy for Traffic Spikes

## Result
The final scheduled policy passes the provided trace checker (**7 PASS, 0 FAIL**) and the simulator acceptance limits: **4 overloaded minutes**, **0.0002% overflow**, and **₹9,864.03**. Baseline: 107 overloaded minutes, 2.3369% overflow and ₹11,825.24. Final cost is 16.58% below baseline.

## Repository contents
- `traffic/`: original raw export (unchanged).
- `data/clean_trace.csv`, `clean_trace.py`: cleaned minute trace and reproducible cleaner.
- `analysis/`: all eight on-sale peaks and five highest individual minutes.
- `policies/`: unchanged baseline, two candidates, final past policy and next-week policy.
- `simulator/`, `tools/`: original simulator/checker/facts, plus a slow-start test simulator.
- `results/`: policy comparison, baseline/final minute timelines and slow-start result.
- `charts/`: two-week demand and P4 before/after capacity charts.
- `docs/`, `tests/`, `evidence/`, `logs/`, `notebooks/`: supporting notes, checks and reproducibility materials.

## Problems I found in the export
1. **Mixed timestamp formats/time zones:** 1,440 records use an explicit `+05:30` offset instead of the normal `Z` format (e.g. 2026-11-09 rows); parse offsets and normalize to UTC, do not blindly label them UTC.
2. **Duplicate rows:** 60 repeated timestamps were present, including duplicate 2026-11-06T10:00:00Z rows; retain one copy.
3. **Missing minutes:** after timestamp normalization and deduplication, 44 minutes were absent from the 20,160-minute grid; interpolate between adjacent valid readings.
4. **Invalid negative/missing readings:** 12 rows have `requests=-1` and missing `errors_5xx` (e.g. 2026-11-02T08:17:00Z); treat requests as unknown and interpolate.
5. **Incident-confirmed crawler:** 11 Nov 03:00–03:20 IST (10 Nov 21:30–21:50 UTC) contains about 14,000 extra requests/minute from a non-customer crawler; replace this interval with time interpolation of customer traffic because the WAF blocks it after 03:24 IST.
6. **Large legitimate on-sale spike:** 8 Nov 11:03 IST / 05:33 UTC reaches 52,303 requests/minute; retain it, do not classify it as an outlier.

## Cleaning arithmetic
Raw rows: **20,176**. Removed: **60 duplicate rows + 12 invalid negative rows = 72**. Added/fill rows: **56** (44 absent timestamps + 12 invalid readings). Final rows: 20,176 - 72 + 56 = **20,160**. The 21 crawler-window observations are replaced in place, not added or removed. Cleaned total is 50,933,364, only -0.00044% from the checker's reference total.

## Commands run
```bash
python clean_trace.py
python tools/check_trace.py data/clean_trace.csv
python simulator/autoscale_sim.py --policy policies/baseline-current.json --trace data/clean_trace.csv
python simulator/autoscale_sim.py --policy policies/candidate-reactive-fast.json --trace data/clean_trace.csv
python simulator/autoscale_sim.py --policy policies/candidate-warm-pool.json --trace data/clean_trace.csv
python simulator/autoscale_sim.py --policy policies/policy-final.json --trace data/clean_trace.csv --timeline results/final-timeline.csv
```

## Automated tests
`python -m pytest -q` completed with **2 passed** (clean trace shape and policy JSON parsing).

## Full checker output
```text
PASS  T1  header is exactly minute_utc,requests
PASS  T2  20160 rows, one per minute, in order, all UTC
PASS  T3  every requests value is a whole number >= 0
PASS  T4  42 spot checks match the raw export
PASS  T5  all 15 missing or unknown stretches are filled with plausible values
PASS  T6  no unexplained night-time spikes
PASS  T7  total requests 50,933,364 is within 0.3% of the expected total
RESULT: 7 checks, 7 PASS, 0 FAIL
```

## Simulator output — policy-final.json
```text
policy                       policy-final-scheduled
minutes                      20160
first_minute_utc             2026-11-02T00:00Z
total_requests               50933364
overloaded_minutes           4
longest_overload_streak_min  1
overflow_requests            87
overflow_pct                 0.0002
instance_hours               1761.4
warm_pool_hours              0.0
cost_inr                     9864.03
scale_out_actions            212
scale_in_actions             503
max_in_service               48
min_in_service               2
avg_utilisation_pct          50.2
```

## Important interpretation
The five highest individual minutes are all from P4, the arena-concert sale, and occur 11:02–11:06 IST. Peak demand is 52,303 RPM, requiring 44 instances at rated capacity; at a strict 90% utilization target it would require 49, above the 48-instance account quota. The final policy schedules 44 instances 24 minutes before the sale because customer refresh traffic began around 10:40 IST, not only at the 11:00 opening.

The next-week policy uses event-size-based minimums, 24-minute lead time and UTC-only schedule entries. N4 is postponed and excluded. N5 is set to 46 instances for a 5% uplift over the historic maximum; this is within quota but leaves only two spare instances. Request a quota increase to at least 60 before a future XL event, but do not assume it can arrive before 21 Nov.
