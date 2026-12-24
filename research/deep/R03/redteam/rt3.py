"""紅隊共用：資料、V1a／V1b 訊號產生器（可換參數）、合併報酬、以月為單位的 t 與重抽。"""
import os
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); DD = os.path.join(H, "..", "..", "daily")
rd = lambda s: pd.read_csv(os.path.join(DD, s + ".csv.gz")).set_index("date")
Z = {}
for s in ("SPY", "QQQ"):
    d = rd(s + "_adj"); d["day"] = (d.close / d.open - 1) * 1e4; d["cc"] = d.adj / d.adj.shift(1) - 1; d["on"] = ((1 + d.cc) / (d.close / d.open) - 1) * 1e4; Z[s] = d
IX = Z["SPY"].index; ix = IX.to_numpy(); mon = np.array([x[:7] for x in ix]); n = len(ix)
rs = Z["SPY"].cc.fillna(0).to_numpy(); YL = rd("TNX").close.reindex(IX).ffill()
def bond(dur=8): return (YL.shift(1) / 100 / 252 - dur * (YL - YL.shift(1)) / 100).fillna(0).to_numpy()
def etf(s):                                                # ETF 含息報酬；沒資料的日子用殖利率近似補
    a = pd.read_csv(os.path.join(H, "data", s + ".csv.gz")).set_index("date").adj.reindex(IX); r = a / a.shift(1) - 1; return np.where(r.notna(), r.fillna(0), bond(8 if s == "IEF" else 17))
RB = bond(8)
fst = np.zeros(n, int); lst = np.zeros(n, int)             # 當月第幾個交易日、倒數第幾個交易日
for i in range(n): fst[i] = 1 if i == 0 or mon[i] != mon[i - 1] else fst[i - 1] + 1
for i in range(n - 1, -1, -1): lst[i] = 1 if i == n - 1 or mon[i] != mon[i + 1] else lst[i + 1] + 1
DAY = pd.concat([Z["SPY"].day, Z["QQQ"].day], axis=1).mean(axis=1).reindex(IX).to_numpy()   # 兩檔白天報酬平均
def drift(reset, rb=RB, tgt=.6):                           # 每天「前一天收盤」的股票比重偏離；reset[i]=True 的日子歸零
    w, o = tgt, np.zeros(n)
    for i in range(n):
        if reset[i]: w = tgt
        o[i] = w - tgt; w = w * (1 + rs[i]) / (w * (1 + rs[i]) + (1 - w) * (1 + rb[i]))
    return o
def v1a(k=5, rb=RB, tgt=.6): d = drift(fst == 1, rb, tgt); return np.where(lst <= k, -np.sign(d), 0), d
def v1b(rb=RB, tgt=.6, D=(.005, .01, .015, .02, .025)):
    b, W, D = np.zeros(n), np.full(len(D), tgt), np.array(D); f0 = np.zeros(n)
    for i in range(n):
        f = np.where(np.abs(W - tgt) > D, np.sign(W - tgt), 0); b[i] = -np.sign(f.sum()); f0[i] = f.sum(); W = np.where(f != 0, tgt, W); W = W * (1 + rs[i]) / (W * (1 + rs[i]) + (1 - W) * (1 + rb[i]))
    return b, f0
per = lambda a, b: (ix >= a) & (ix <= b)
MAIN = per("1999-01-01", "2023-12-31"); H1 = per("1999-01-01", "2011-12-31"); H2 = per("2012-01-01", "2023-12-31"); NEW = per("2024-01-01", "2026-11-30")
def nw(x, L=5):
    x = np.asarray(x, float); m = len(x); u = x - x.mean(); v = u @ u / m
    for k in range(1, min(L, m - 1) + 1): v += 2 * (1 - k / (L + 1)) * (u[k:] @ u[:-k]) / m
    return x.mean() / np.sqrt(v / m)
def cl(x, g):                                              # 以月叢集的 t
    s = pd.Series(np.asarray(x, float)).groupby(np.asarray(g)).agg(["sum", "size"]); m = s["sum"].sum() / s["size"].sum(); r = s["sum"] - m * s["size"]; k = len(s); return m / (np.sqrt((r**2).sum() * k / (k - 1)) / s["size"].sum())
def st(sg, sel=MAIN): k = (sg != 0) & sel & np.isfinite(DAY); x = sg[k] * DAY[k]; return x, mon[k], ix[k]
def fm(sg, sel=MAIN): x, g, _ = st(sg, sel); return f"{x.mean():+.1f}（NW {nw(x):.2f}、月 {cl(x, g):.2f}、{len(x)} 天）" if len(x) > 10 else "—"
def save(name, out): open(os.path.join(H, name), "w").write("\n".join(out) + "\n"); print("\n".join(out))
