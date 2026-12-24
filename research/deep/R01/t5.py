"""T5 長期日線：開盤 → 收盤（只做日內）。資料存 research/deep/daily/。"""
import json, os, subprocess, sys
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
HERE = os.path.dirname(os.path.abspath(__file__)); DD = os.path.join(HERE, "..", "daily"); os.makedirs(DD, exist_ok=True)
def get(s):
    p = os.path.join(DD, s + ".csv.gz")
    if not os.path.exists(p):
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{s.replace('^','%5E')}?interval=1d&period1=0&period2=1798000000"
        r = json.loads(subprocess.run(["curl", "-sS", "-m", "40", "-A", "Mozilla/5.0", u], capture_output=True, text=True).stdout)["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        d = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close"]})
        d.insert(0, "date", pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"))
        d.dropna().round(4).to_csv(p, index=False)
    return pd.read_csv(p)
S = ["QQQ", "SPY", "DIA", "IWM", "^VIX"]
with ThreadPoolExecutor(5) as ex: Z = dict(zip(S, ex.map(get, S)))
vx = Z["^VIX"].set_index("date").close
vh = (vx.rolling(252).rank(pct=True) >= .8).shift(1)
def prep(d):
    d = d.copy(); r = d.high - d.low
    d["adr"] = r.rolling(10).mean().shift(1)
    d["x"] = (d.close - d.open) / d.adr
    ph, pl, pc = d.high.shift(1), d.low.shift(1), d.close.shift(1)
    d["s"] = np.where(d.open > ph, -1, np.where(d.open < pl, 1, 0))
    d["over"] = np.where(d.s == -1, d.open - ph, np.where(d.s == 1, pl - d.open, 0)) / d.adr
    d["loc"] = ((d.close - d.low) / r.replace(0, np.nan)).shift(1)
    d["vh"] = d.date.map(vh).fillna(False).astype(bool)
    d["bps"] = (d.close / d.open - 1) * 1e4
    return d.dropna(subset=["x", "adr", "loc"])
def one(a): return a.mean(), a.mean() / (a.std(ddof=1) / np.sqrt(len(a))), len(a)
def two(a, b): return a.mean() - b.mean(), (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)), len(a)
def tests(d):
    ex = d.x - d.x.mean(); f = (d.s * ex)[d.s != 0]; q = d[d.s != 0]
    return {"D1": one(f), "D2": two(f[q.over < .25], f[q.over >= .25]), "D3": two(f[q.vh], f[~q.vh]), "D4": one(d.x), "D5": one(ex[d["loc"] <= .2])}
P = [("1999～2011", "1999-01-01", "2011-12-31"), ("2012～2023", "2012-01-01", "2023-12-31"), ("合併", "1999-01-01", "2023-12-31"), ("2024～26（報告）", "2024-01-01", "2026-12-23")]
out = ["單位：前 10 天平均振幅的 %；括號為 t、筆數", "| 標的 | 題 | " + " | ".join(p[0] for p in P) + " |", "|---|---|" + "---:|" * 4]
R = {}
for s in S[:4]:
    d = prep(Z[s]); T = [tests(d[(d.date >= a) & (d.date <= b)]) for _, a, b in P]
    for k in T[0]:
        out.append(f"| {s} | {k} | " + " | ".join(f"{t[k][0]*100:+.1f}（{t[k][1]:.2f}、{t[k][2]}）" for t in T) + " |")
    R[s] = T
q = R["QQQ"][2]; ks = list(q); pv = [1 - norm.cdf(q[k][1]) for k in ks]; h = multipletests(pv, method="holm")[1]
out += ["", "| 題 | QQQ 前後兩半同方向 | 合併 t | Holm p | 同方向的 ETF | 判定 |", "|---|---|---:|---:|---:|---|"]
for k, pp in zip(ks, h):
    a, b = R["QQQ"][0][k][0] > 0, R["QQQ"][1][k][0] > 0; n = sum(R[s][2][k][0] > 0 for s in S[:4])
    out.append(f"| {k} | {'是' if a and b else '否'} | {q[k][1]:.2f} | {pp:.3f} | {n}/4 | {'支持' if a and b and q[k][1] >= 2 and pp < .05 and n >= 3 else '不支持'} |")
d = prep(Z["QQQ"]); d = d[d.date < "2024"]
out += ["", f"QQQ 每天開盤買收盤賣，平均 {d.bps.mean():+.1f} 個基點；開高超過前高後 {d.bps[d.s==-1].mean():+.1f}（{(d.s==-1).sum()} 天）；開低破前低後 {d.bps[d.s==1].mean():+.1f}（{(d.s==1).sum()} 天）"]
open(os.path.join(HERE, "out_t5.md"), "w").write("\n".join(out)); print("\n".join(out))
