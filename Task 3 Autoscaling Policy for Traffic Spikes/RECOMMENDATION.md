# Recommendation — Jharokha Tickets autoscaling

**Decision.** Replace the legacy fixed 6–30 reactive policy with scheduled pre-scaling for known sales, 48 maximum instances, 90% target tracking, a two-minute metric window and zero scale-out cooldown. Start scheduled capacity 24 minutes before each sale: the incident notes say customers refreshed from 10:40 IST before the 11:00 P4 opening, while cold starts take four minutes.

**Measured result.** On the cleaned 2–15 November trace, the unchanged baseline produced 107 overloaded minutes, 2.3369% overflow and ₹11,825.24 cost. The final scheduled policy produced 4 overloaded minutes, 0.0002% overflow and ₹9,864.03 cost: a 16.6% cost reduction and 96.3% fewer overloaded minutes. It meets the historical acceptance thresholds (≤10 overloaded minutes, ≤0.05% overflow, ≤₹10,050). The policy still has 4 residual overloaded minutes, so do not describe it as zero-overload.

**Next-week schedule.** All schedule times below are UTC; scheduled minimums are applied from 24 minutes before the on-sale until 90 minutes after it.

| Event | Calendar IST | Sale UTC | Schedule starts UTC | min_instances |
|---|---:|---:|---:|---:|
| N1 Sufi music night | 17 Nov 12:00 | 17 Nov 06:30Z | 17 Nov 06:06Z | 20 |
| N2 Comedy festival | 18 Nov 11:30 AM | 18 Nov 06:00Z | 18 Nov 05:36Z | 34 |
| N3 Cricket season tickets | 19 Nov 00:00 | 18 Nov 18:30Z | 18 Nov 18:06Z | 34 |
| N5 Arena extra shows | 21 Nov 11:00 | 21 Nov 05:30Z | 21 Nov 05:06Z | 46 |
| N6 Dance drama | 22 Nov 16:00 | 22 Nov 10:30Z | 22 Nov 10:06Z | 20 |

N4 puppet theatre is marked postponed and has no scheduled capacity.

**Crawler.** The 11 November 03:00–03:20 IST spike was a known non-customer crawler. It is interpolated out of the planning trace because the edge WAF blocks it from 03:24 IST; do not provision app instances for this traffic.

**21 November quota risk.** The historic maximum was 52,303 RPM. A 5% larger peak is 54,918 RPM, requiring 46 instances at 1,200 RPM each. The 46-instance schedule is under the 48-instance quota, but only two instances remain for unexpected demand, failures or uneven load. Ask the cloud provider for quota 60 or more; notes say a quota increase takes three working days and may not be available in time.

**Assumption to validate.** The simulator treats scheduled minimums as immediately launching all required cold instances and assumes each becomes ready in exactly four minutes. Validate real p95/p99 boot-to-serving time, capacity under realistic request mixes, and zone placement in a controlled load test before production rollout.
