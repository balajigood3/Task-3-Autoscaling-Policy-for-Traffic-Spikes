# Acceptance matrix

| Requirement | Evidence | Status |
|---|---|---|
| Exactly 20,160 ordered UTC minutes | data/clean_trace.csv + checker | PASS |
| Seven trace checks | README checker output | PASS |
| Historical overload <= 10 | final simulator: 4 | PASS |
| Historical overflow <= 0.05% | final simulator: 0.0002% | PASS |
| Historical cost <= ₹10,050 | final simulator: ₹9,864.03 | PASS |
| Next-week policy UTC actions | policy-next-week.json | Prepared; no next-week trace supplied |
| Slow-start failure case | results/slow-start.csv | Tested; target fails under doubled boot latency |
