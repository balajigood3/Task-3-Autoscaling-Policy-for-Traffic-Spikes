# Start here: Task 3, Autoscaling Policy for Traffic Spikes

This is all you need for your certificate. `README.md` describes the full version. It is optional, for those who want to do more.

## Steps

1. **Look at the visitors.** A ticket website has quiet days and very busy minutes. Open traffic/requests_2026-11-02_to_2026-11-15.csv. Each row is one minute.
2. **Draw a chart.** Make a line chart of the requests over the two weeks. Find the five highest points.
3. **Find the reason.** Compare the high points with onsale-calendar-past.csv. Attention: the traffic is in UTC, the calendar in Indian time. India is 5 hours 30 minutes ahead.
4. **Count the servers.** One server can answer 1,200 requests in a minute. How many servers did you need at the five high points? Always round up.
5. **Plan next week.** Open onsale-calendar-next-week.csv. For each sale, write how many servers you want and when they start. A new server needs 4 minutes, so start earlier.
6. **Compare the cost.** One server costs ₹5.60 an hour. Compare: the largest number of servers all week, or your plan. Explain in 5 to 8 sentences.

## What you submit

- One public link to your sheet or notebook with the chart, the plan and the explanation

Write this title at the top of your work: **Task 3: Autoscaling Policy for Traffic Spikes**

Paste one link that opens without signing in into Task 3 on your Torodo dashboard. More links go into the note for your reviewer.

## What your reviewer looks for

- The high points are matched with the sales in the right time zone.
- The number of servers is worked out and rounded up.
- The plan starts servers before the sale begins.
