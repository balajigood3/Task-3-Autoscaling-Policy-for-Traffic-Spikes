# On-sale operating runbook

1. Confirm event status and approved minimum in the event calendar.
2. Convert IST sale time to UTC and verify the scheduled action begins 24 minutes early.
3. At T-30 minutes, verify instances are healthy across zones and quota headroom is available.
4. At T-10 minutes, compare ready capacity with forecast requests/minute.
5. During sale, watch demand, 5xx rate, ready capacity, pending instances and queue depth.
6. Keep scale-in suppressed until the event window closes and demand remains below target.
7. Record actual boot latency and peak demand for post-event recalibration.
