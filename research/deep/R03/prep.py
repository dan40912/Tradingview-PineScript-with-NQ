"""把 Yahoo JSON 轉成含息日線。用法：python prep.py 放 JSON 的資料夾"""
import json, os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); DD = os.path.join(HERE, "..", "daily")
for f, n in (("SPY", "SPY_adj"), ("QQQ", "QQQ_adj"), ("TNX", "TNX")):
    r = json.load(open(os.path.join(sys.argv[1], f + ".json")))["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    d = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close"]}); d["adj"] = r["indicators"]["adjclose"][0]["adjclose"]
    d.insert(0, "date", pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"))
    d = d.dropna().drop_duplicates("date"); d.round(6).to_csv(os.path.join(DD, n + ".csv.gz"), index=False); print(n, len(d), d.date.iloc[0], d.date.iloc[-1])
