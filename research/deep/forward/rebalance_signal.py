"""退休金再平衡（V1a）的前進紀錄：用前一天收盤算今天的方向，寫進 rebalance_log.csv。只記錄，不下單。
規則＝R03/00_事先登記.md 的 V1a，一字不改。每月最後 5 個交易日的開盤前跑一次：python rebalance_signal.py
"""
import csv, datetime as dt, json, os, subprocess
import pandas as pd
from zoneinfo import ZoneInfo
HERE = os.path.dirname(os.path.abspath(__file__)); LOG = os.path.join(HERE, "rebalance_log.csv"); now = dt.datetime.now(ZoneInfo("America/New_York")); today = now.strftime("%Y-%m-%d")
def get(s):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&range=3mo"
    r = json.loads(subprocess.run(["curl", "-sS", "-m", "30", "-A", "Mozilla/5.0", u], capture_output=True, text=True, check=True).stdout)["chart"]["result"][0]
    d = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], [dt.datetime.fromtimestamp(t, ZoneInfo("America/New_York")).strftime("%Y-%m-%d") for t in r["timestamp"]]).dropna(); return d[~d.index.duplicated()]
spy, y = get("SPY"), get("%5ETNX"); spy, y = spy[spy.index < today], y[y.index < today]                      # 只用今天以前的收盤
y = y.reindex(spy.index).ffill(); m = today[:7]; prev = spy.index[spy.index < m + "-01"][-1]; w = .6; s0 = b = 1.0
for a, c in zip(spy.index[:-1], spy.index[1:]):
    if a < prev: continue
    rs = spy[c] / spy[a] - 1; rb = y[a] / 100 / 252 - 8 * (y[c] - y[a]) / 100; s0 *= 1 + rs; b *= 1 + rb; w = w * (1 + rs) / (w * (1 + rs) + (1 - w) * (1 + rb))
side = "做空" if w > .6 else "做多" if w < .6 else "不做"
row = [today, now.strftime("%H:%M"), spy.index[-1], f"{100*(s0-1):+.2f}%", f"{100*(b-1):+.2f}%", f"{100*w:.2f}%", side]
new = not os.path.exists(LOG)
with open(LOG, "a", newline="", encoding="utf-8") as f:
    o = csv.writer(f)
    if new: o.writerow(["日期", "記錄時間（美東）", "用到哪天收盤", "股票本月", "債券本月（估）", "股票比重", "今天白天方向"])
    o.writerow(row)
print("、".join(row))
