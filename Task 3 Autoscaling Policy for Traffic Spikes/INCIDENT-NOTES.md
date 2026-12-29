# Incident and operations notes, 2 to 15 November 2026

Jharokha Tickets Pvt Ltd (fictional). Written by the on-call engineers. All times are **IST** unless marked UTC.

---

## Sunday 8 November: arena concert on-sale (event P4)

- The on-sale opened at **11:00**. People were already refreshing the page from about 10:40.
- Errors started at about **10:55**. From **11:00 to about 11:20** most customers saw "Something went wrong" or a spinning page. Social media was not kind.
- The autoscaler was still at 7 to 9 instances when the queue opened. It asked for more at 11:08, and the new instances started serving at 11:12. By then we had hit `max_instances` = 30, which was still not enough.
- Policy at the time: `policies/baseline-current.json`. Nobody had changed it since the platform moved to the cloud test account in 2025.
- Our account quota is 48 instances. Nobody had raised `max_instances` to match it.
- Action: the cloud team must propose a new policy before the next big on-sale on Saturday 21 November.

## Wednesday 11 November: night-time crawler

- From **03:00 to 03:20** a crawler hit the seat-map pages very hard (about 14,000 extra requests a minute). It was not a customer. It came from one hosting network.
- The autoscaler scaled up for it at 3 a.m. and we paid for instances nobody needed.
- At **03:24** we added a rule at the edge (web application firewall) that blocks this crawler. Traffic like this no longer reaches the app.

## Monday 9 November: log shipper change

- The log shipper on the load balancer was moved to a new config on Monday morning and back again on Tuesday. Someone said the timestamps "looked different" for that day. Nobody checked.

## General notes about the export

- `traffic/requests_2026-11-02_to_2026-11-15.csv` is a straight dump from the log pipeline: `timestamp, requests, errors_5xx`. `requests` is what the load balancer counted in that minute. `errors_5xx` is how many of those failed.
- The metrics collector restarted a few times in these two weeks. We have not checked what that did to the file.
- The on-sale calendars (`onsale-calendar-past.csv`, `onsale-calendar-next-week.csv`) come from the events team. They always write times in IST. They are not always consistent about how.
