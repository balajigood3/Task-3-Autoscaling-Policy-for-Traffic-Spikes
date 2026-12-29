import csv
from pathlib import Path

def test_clean_trace_shape():
    p=Path(__file__).parents[1]/"data/clean_trace.csv"
    with p.open(newline="") as f:
        rows=list(csv.reader(f))
    assert rows[0]==["minute_utc","requests"]
    assert len(rows)-1==20160
    assert all(len(r)==2 and int(r[1])>=0 for r in rows[1:])
