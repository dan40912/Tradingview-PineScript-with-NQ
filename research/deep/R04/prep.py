"""把下載的檔案轉成可用格式。用法：python prep.py BN資料夾 YH資料夾 輸出資料夾
BN：Binance 官方 1 分 K 月檔（https://data.binance.vision，spot/monthly/klines/{BTCUSDT,ETHUSDT}/1m）。YH：Yahoo chart JSON。
BN 轉出的檔放工作資料夾（太大不進 git）；YH 的日線、小時線放 research/deep/daily、research/deep/hourly。"""
import glob, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); BN, YH, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); os.makedirs(os.path.join(HERE, "..", "hourly"), exist_ok=True)
spy = set(pd.read_csv(os.path.join(HERE, "..", "daily", "SPY_adj.csv.gz")).date)
for s, n in (("BTCUSDT", "BTC"), ("ETHUSDT", "ETH")):
    d = pd.concat([pd.read_csv(f, header=None, usecols=range(6), names=["t", "open", "high", "low", "close", "volume"]) for f in sorted(glob.glob(f"{BN}/{s}-1m-*.zip"))]).drop_duplicates("t").sort_values("t")
    ts = pd.to_datetime(d.t, unit="ms", utc=True); et = ts.dt.tz_convert("America/New_York").dt.tz_localize(None); td = (et + pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d"); k = td.isin(spy).to_numpy()
    d = d[k].assign(timestamp_utc=ts[k].dt.strftime("%Y-%m-%d %H:%M:%S+00:00"), contract=n); d = d[d.volume > 0]
    d[["timestamp_utc", "open", "high", "low", "close", "volume", "contract"]].to_csv(f"{OUT}/{n}.csv.gz", index=False, compression={"method": "gzip", "compresslevel": 1}); print(n, len(d), "根", td[k].nunique(), "天", td[k].min(), td[k].max(), "每天平均根數", round(len(d) / td[k].nunique()))
for p in sorted(glob.glob(f"{YH}/*.json")):
    r = json.load(open(p))["chart"]["result"][0]; q = r["indicators"]["quote"][0]; b = os.path.basename(p)[:-5]; h = b[0] == "h"; d = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")})
    t = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(r["meta"]["exchangeTimezoneName"]); d.insert(0, "date", t.strftime("%Y-%m-%d"))
    if h: d.insert(1, "time", t.strftime("%H:%M"))
    else: d["adj"] = r["indicators"]["adjclose"][0]["adjclose"]
    d = d.dropna().drop_duplicates(["date", "time"] if h else ["date"]); d.round(6).to_csv(os.path.join(HERE, "..", "hourly" if h else "daily", ("H_" if h else "F_") + b[2:] + ".csv.gz"), index=False)
