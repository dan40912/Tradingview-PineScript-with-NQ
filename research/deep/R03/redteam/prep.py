"""IEF、TLT 含息收盤。用法：python -I prep.py 放 JSON 的資料夾"""
import json, os, sys
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
for f in ("IEF", "TLT"):
    r = json.load(open(os.path.join(sys.argv[1], f + ".json")))["chart"]["result"][0]
    d = pd.DataFrame({"date": pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"), "close": r["indicators"]["quote"][0]["close"], "adj": r["indicators"]["adjclose"][0]["adjclose"]})
    d = d.dropna().drop_duplicates("date"); d.round(6).to_csv(os.path.join(H, "data", f + ".csv.gz"), index=False); print(f, len(d), d.date.iloc[0], d.date.iloc[-1])
