# Operational alarms and response

| Alarm | Measure and threshold | Duration | Owner and action |
|---|---|---:|---|
| Demand/capacity headroom | Forecast demand > 85% of ready capacity | 2 min | On-call SRE: verify scheduled minimum and launch remaining quota headroom. |
| Actual overload | Requests > ready instances × 1,200 RPM | 1 min | Incident commander: declare capacity incident, enable queue/rate-limit protections, notify support. |
| Scale-out lag | Launched instances not healthy/serving within 4 min (8 min in slow-start contingency) | 1 min past deadline | Cloud operations: inspect boot/health checks, launch replacement capacity if quota permits. |
| Quota exhaustion | In-service + pending >= 46 during XL window | 2 min | Cloud lead: stop nonessential scale-in, request quota escalation, activate customer queue controls. |
| 5xx error rate | 5xx > 2% of requests | 3 min | App on-call: inspect application saturation and dependency health; roll back unhealthy release. |
| Schedule drift | Event schedule absent or effective minimum below approved event minimum 30 min before sale | 1 check | Release manager: correct UTC action and verify ready capacity before opening. |

Every alarm pages the named on-call role and creates an incident record. Do not automatically disable safety controls or send unbounded retries.
