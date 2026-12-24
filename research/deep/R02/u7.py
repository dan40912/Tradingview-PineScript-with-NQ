"""U7 D1、D5 換沒看過的 ETF。"""
from common import *
import json, subprocess
from concurrent.futures import ThreadPoolExecutor
DD = os.path.join(HERE, "..", "daily"); S = "XLK XLF XLE XLV XLI XLY XLP XLU XLB EWJ EWG EWU".split()
def get(s):
    p = os.path.join(DD, s + ".csv.gz")
    if not os.path.exists(p):
        r = json.loads(subprocess.run(["curl", "-sS", "-m", "40", "-A", "Mozilla/5.0", f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&period1=0&period2=1798000000"], capture_output=True, text=True).stdout)["chart"]["result"][0]
        q = r["indicators"]["quote"][0]; d = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close"]})
        d.insert(0, "date", pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")); d.dropna().round(4).to_csv(p, index=False)
    d = pd.read_csv(p); r = d.high - d.low; bad = (d.open == d.close) & (r == 0); d = d[~bad].copy(); r = d.high - d.low
    d["adr"] = r.rolling(10).mean().shift(1); d["x"] = (d.close - d.open) / d.adr * 100
    d["s"] = np.where(d.open > d.high.shift(1), -1, np.where(d.open < d.low.shift(1), 1, 0)); d["loc"] = ((d.close - d.low) / r.replace(0, np.nan)).shift(1); d["sym"] = s
    d["stale"] = d.open == d.close.shift(1)
    return d.replace([np.inf, -np.inf], np.nan).dropna(subset=["x", "adr", "loc"])
with ThreadPoolExecutor(6) as ex: Z = pd.concat(list(ex.map(get, S)))
P = [("1999～2011", "1999-01-01", "2011-12-31"), ("2012～2023", "2012-01-01", "2023-12-31"), ("1999～2023", "1999-01-01", "2023-12-31"), ("2024～26（報告）", "2024-01-01", "2026-12-23")]
def st(x): return f"{x.mean():+.2f}（{x.mean()/(x.std(ddof=1)/np.sqrt(len(x))):.2f}、{len(x)} 天）"
out = ["每天把有訊號的 ETF 平均成一個數字；單位 ADR 的 %；括號為 t", "| 題 | " + " | ".join(p[0] for p in P) + " | 判定 |", "|---|" + "---:|" * 4 + "---|"]; per = []
for k in ("D1", "D5"):
    c, v = [], []
    for _, a, b in P:
        z = Z[(Z.date >= a) & (Z.date <= b)].copy(); z["ex"] = z.x - z.groupby("sym").x.transform("mean")
        z = z[z.s != 0].assign(f=lambda q: q.s * q.ex) if k == "D1" else z[z["loc"] <= .2].assign(f=lambda q: q.ex)
        x = z.groupby("date").f.mean(); c.append(st(x)); v.append((x.mean(), x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))))
        if _ == "1999～2023": per.append(f"| {k} | " + " | ".join(f"{z.f[z.sym==s].mean():+.1f}" for s in S) + " |")
    out.append(f"| {k} | " + " | ".join(c) + f" | {'通過' if v[0][0] > 0 and v[1][0] > 0 and v[2][1] >= 2.24 else '不通過'} |")
out += ["", "各檔 1999～2023（ADR 的 %）", "| 題 | " + " | ".join(S) + " |", "|---|" + "---:|" * 12] + per
out += ["", f"開盤價和前一日收盤完全相同的比例（早年開盤價可能失真）：1999～2011 {Z.stale[Z.date<'2012'].mean()*100:.1f}%、2012 以後 {Z.stale[Z.date>='2012'].mean()*100:.1f}%"]
save("u7", out)
