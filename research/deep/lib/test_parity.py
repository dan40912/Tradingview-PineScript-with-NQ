"""核對：六個進場點逐筆對 v18.1 的 JavaScript 紀錄、I2 對 backtest/i2_v1_trades.csv，並測出場模擬的邊界情況。
用法：W=工作資料夾 python research/deep/lib/test_parity.py"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import deep as D

n = np.nan
def bar(*x): return tuple(np.array(c, float) for c in zip(*x))
O, H, L, C = bar((100, 160, -50, 100), (100, 100, 100, 100))
assert D.sim(O, H, L, C, 0, 1, 55, 145, 1) == (-145, 2, 0, True)          # 同一根兩邊都碰 → 止損
O, H, L, C = bar((100, 120, 90, 110), (110, 155, 100, 150))
assert D.sim(O, H, L, C, 0, 1, 55, 145, 1)[:3] == (55, 1, 1)
O, H, L, C = bar((100, 120, 90, 110), (n, n, n, n), (110, 112, 100, 104))
assert D.sim(O, H, L, C, 0, -1, 55, 145, 2)[:3] == (-4, 3, 2)             # 缺漏分鐘跳過、時間到用收盤
g, e = D.load("NQ"), D.load("ES")
ev = D.events(g, e)
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
r = pd.read_csv(os.path.join(ROOT, "backtest", "i2_v1_trades.csv"))
i2 = ev[(ev.kind == "I2") & (ev.date <= r.date.max())]
m = r.merge(i2, on="date", how="outer", indicator=True, suffixes=("_r", ""))
b = m[m._merge == "both"]
print("I2 對參考檔：", m._merge.value_counts().to_dict(), "進場價不同", int((b.entry_r != b.entry).sum()), "損益不同", int((abs(b.net_usd - (b.pts * 20 - 48)) > .01).sum()), "多／缺", m[m._merge != "both"].date.tolist())
src = open(f"{D.W}/v18/research/entry_precision/book6.py").read().split("if __name__")[0]
src = src.replace("NQ, ES = sys.argv[1], sys.argv[2]", f"NQ, ES='{D.W}/v18/out/NQ.csv','{D.W}/v18/out/ES.csv'").replace("'2026-09-15'}", "'2026-09-15','2026-12-15'}")
ns = {}
exec(src, ns)
js = ns["n"]
js = js[((js.tier == 1) & ~js.skipWhy.fillna("").str.contains("逆盤中|暴衝")) | (js.kind.isin(ns["ESK"]) & js.esok & ~(js.shock >= 250) & ~((js.kind == "早盤夜低多") & ~(js.vol >= 1.2)))]
m = js.merge(ev, on=["date", "kind"], how="outer", indicator=True, suffixes=("_j", ""))
b = m[m._merge == "both"]
print("六個點對 v18.1：", m._merge.value_counts().to_dict(), "進場價不同", int((b.entry_j != b.entry).sum()), "損益不同", int((abs(b.pnl - (b.pts * 20 - 48)) > .01).sum()))
print(m[m._merge != "both"][["date", "kind", "_merge", "skipWhy"]].to_string())
