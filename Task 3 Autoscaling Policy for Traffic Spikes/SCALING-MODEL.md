# How the app tier scales (and how the simulator models it)

Jharokha Tickets (fictional) runs its ticketing app on a group of identical cloud instances behind a load balancer in `in-west-1`. An **autoscaler** adds and removes instances. `simulator/autoscale_sim.py` replays one minute at a time, using the rules below. The numbers come from load tests and last month's bill.

## 1. Instances

| Fact | Value |
| --- | --- |
| Capacity of one in-service instance | **1,200 requests per minute** at healthy speed |
| Cold start (launch → serving) | **4 minutes** |
| Start from the warm pool (launch → serving) | **1 minute** |
| Draining after removal | 2 minutes (still billed) |
| Price | **₹5.60 per instance-hour**, billed per minute while booting, serving or draining |
| Warm pool price | ₹1.10 per warm instance-hour (stopped, pre-initialised instances kept ready) |
| Account quota in `in-west-1` | **48 instances**. A quota increase takes 3 working days and cannot happen before next week. |
| High availability rule | At least **2 instances** at all times (one per zone) |

## 2. Overload

In a minute where demand is higher than `in-service instances × 1,200`, the extra requests fail or time out. That minute counts as an **overloaded minute**. The extra requests are **overflow requests**.

## 3. What the autoscaler sees

- **Utilisation** for a minute = `demand ÷ (in-service × 1,200) × 100`. It can go above 100.
- Metrics arrive **one minute late**. At minute *t* the autoscaler uses the average utilisation of the last `metric_window_min` minutes **before** *t*.

## 4. What the autoscaler does every minute

1. **Effective minimum** = the larger of `min_instances` and the `min_instances` of any scheduled action active at that minute.
2. If in-service plus booting instances are fewer than the effective minimum, it launches the difference **at once** (no cooldown).
3. Otherwise it works out a **desired count** = `ceil(in-service × utilisation ÷ target_utilisation_pct)`.
   - **Step scaling** (optional): if utilisation is above a step's `when_utilisation_above_pct`, desired is at least `current + add_instances` (only the highest matching step counts).
   - Desired is kept between the effective minimum and `max_instances`.
4. **Scale out** if desired is above in-service plus booting, and at least `scale_out_cooldown_min` minutes have passed since the last scale-out. New instances come from the warm pool first (1 minute), then cold (4 minutes). Each warm instance used is refilled, which takes 4 minutes.
5. **Scale in** if desired is below in-service, nothing is booting, and at least `scale_in_cooldown_min` minutes have passed since the last scale-in **and** since the last scale-out. One scale-in removes at most 10% of in-service instances (at least 1).

## 5. The policy file

```json
{
  "name": "my-policy",
  "description": "optional free text",
  "min_instances": 2,
  "max_instances": 48,
  "target_tracking": {
    "target_utilisation_pct": 70,
    "metric_window_min": 3,
    "scale_out_cooldown_min": 3,
    "scale_in_cooldown_min": 10
  },
  "step_scaling": [
    { "when_utilisation_above_pct": 95, "add_instances": 6 }
  ],
  "warm_pool_size": 0,
  "scheduled_actions": [
    { "name": "example only", "start_utc": "2026-11-03T06:00Z", "end_utc": "2026-11-03T07:30Z", "min_instances": 20 }
  ]
}
```

Allowed values (the simulator stops with a clear error otherwise):

| Key | Allowed |
| --- | --- |
| `min_instances`, `max_instances` | 2 to 48, min ≤ max |
| `target_utilisation_pct` | 30 to 90 |
| `metric_window_min` | 1 to 10 |
| `scale_out_cooldown_min`, `scale_in_cooldown_min` | 0 to 60 |
| `step_scaling` | 0 to 3 steps; threshold 50 to 200; add 1 to 20 |
| `warm_pool_size` | 0 to 12 |
| `scheduled_actions` | up to 40; each window at most 12 hours; `min_instances` ≤ `max_instances` |
| `start_utc`, `end_utc` | **UTC only**, written like `2026-11-03T06:00Z`. Times with `+05:30` are rejected. |

## 6. What the simulator reports

`overloaded_minutes`, `longest_overload_streak_min`, `overflow_requests`, `overflow_pct` (overflow as a share of all requests), `instance_hours`, `warm_pool_hours`, `cost_inr`, `scale_out_actions`, `scale_in_actions`, `max_in_service`, `min_in_service`, `avg_utilisation_pct`.

Add `--timeline out.csv` to get one row per minute: `minute_utc, demand, in_service, pending, capacity, overflow, effective_min`. Use it for your charts.

## 7. The trace file the simulator reads

```
minute_utc,requests
2026-11-02T00:00Z,503
2026-11-02T00:01Z,512
```

One row per minute, no gaps, no duplicates, in order, UTC, whole numbers. The raw export in `traffic/` is **not** in this shape. Producing it is your job.
