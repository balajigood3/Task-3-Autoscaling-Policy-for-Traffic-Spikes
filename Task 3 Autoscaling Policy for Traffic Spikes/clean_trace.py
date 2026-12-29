#!/usr/bin/env python3
"""Normalize the mixed-offset raw export to the simulator's UTC minute trace."""
import argparse, csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pandas as pd

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="traffic/requests_2026-11-02_to_2026-11-15.csv")
    ap.add_argument("--output",default="data/clean_trace.csv")
    args=ap.parse_args()
    df=pd.read_csv(args.input)
    # format='mixed' correctly handles UTC Z rows and the shipper's +05:30 rows.
    df["ts"]=pd.to_datetime(df["timestamp"],utc=True,format="mixed",errors="coerce")
    df=df.dropna(subset=["ts"]).drop_duplicates("ts",keep="first").set_index("ts").sort_index()
    idx=pd.date_range("2026-11-02T00:00Z","2026-11-15T23:59Z",freq="min")
    x=df["requests"].reindex(idx)
    x=x.mask(x<0)
    # Incident-confirmed crawler excess: 03:00–03:20 IST on 11 Nov = 21:30–21:50Z 10 Nov.
    crawler=pd.date_range("2026-11-10T21:30Z","2026-11-10T21:50Z",freq="min")
    x.loc[crawler]=float("nan")
    fill_count=int(x.isna().sum())
    # Time interpolation uses adjacent genuine customer traffic; round to whole requests.
    x=x.interpolate(method="time",limit_direction="both").round().astype(int)
    out=Path(args.output); out.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame({"minute_utc":idx.strftime("%Y-%m-%dT%H:%MZ"),"requests":x.values}).to_csv(out,index=False)
    print(f"Wrote {len(x)} minutes; missing/invalid/crawler points interpolated: {fill_count}")
if __name__=="__main__": main()
