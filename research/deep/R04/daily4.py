"""X4、X5、X6：國外 ETF 日線。登記見 00_事先登記.md。"""
import os
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); DD = os.path.join(HERE, "..", "daily")
ETF = "EXS1.DE ISF.L CAC.PA CSSMI.SW 1321.T 1306.T 2800.HK 069500.KS 0050.TW STW.AX NIFTYBEES.NS XIU.TO BOVA11.SA".split(); IDX = "^GDAXI ^FCHI ^STOXX50E ^SSMI ^N225 ^HSI ^KS11 ^TWII ^NSEI ^GSPTSE".split()
rd = lambda s: pd.read_csv(os.path.join(DD, s + ".csv.gz")).set_index("date"); LAST = "2026-12-22"
def prep(s, pre="F_"):
    d = rd(pre + s); d = d[d.index <= LAST].copy(); pc = d.close.shift(1); lo, hi = d.low * .9999, d.high * 1.0001
    # 資料清理（只依品質）：開盤 ≤ 0、開收超出高低、跳空或白天 > 15% → 當天不用；含息價壞掉（≤ 0 或和收盤報酬差 5 個百分點以上）→ 改用收盤價
    b = (d.open <= 0) | (d.open < lo) | (d.open > hi) | (d.close < lo) | (d.close > hi) | ((d.open / pc - 1).abs() > .15) | ((d.close / d.open - 1).abs() > .15); d["bad"] = b; op = d.open.where(~b)
    c0 = d.close / pc; cc = d.adj / d.adj.shift(1); cc = cc.where((d.adj > 0) & (d.adj.shift(1) > 0) & ((cc - c0).abs() < .05), c0); d["cc"] = cc - 1; d["day"] = (d.close / op - 1) * 1e4; d["on"] = (cc / (d.close / op) - 1) * 1e4; d["adr"] = (d.high - d.low).rolling(10).mean().shift(1)
    y = d.index.str[:4]; q = ((d.open == pc).astype(int) + (d.high == d.low) + b).groupby(y).mean(); no = list(q.index[q > .10]); d["ok"] = ~y.isin(no) & ~b; return d, no
def nw(x, L):
    x = np.asarray(x, float); n = len(x); u = x - x.mean(); v = u @ u / n
    for k in range(1, min(L, n - 1) + 1): v += 2 * (1 - k / (L + 1)) * (u[k:] @ u[:-k]) / n
    return x.mean() / np.sqrt(v / n)
def cl(x):                                                 # 每筆等權，以日期為群：平均、t、筆數、天數
    h = x.groupby(level=0).agg(["sum", "size"]); n = h["size"].sum(); m = h["sum"].sum() / n; r = h["sum"] - m * h["size"]; G = len(h); return m, m / (np.sqrt((r**2).sum() * G / (G - 1)) / n), n, G
HALF = [("全部", "0000", "9999"), ("～2016", "0000", "2017"), ("2017～", "2017", "9999")]
def judge(m, t, a, b, mean_ok, big): return "支持" if t >= 3 and a * b > 0 and mean_ok else "弱支持" if t >= 2 and a * b > 0 else "不支持" if m <= 0 or m + 1.96 * m / t < big else "看不出來"
out = []; E = {s: prep(s) for s in ETF}; out += ["整年不用的 ETF 年份：" + "；".join(f"{s} {'、'.join(b)}" for s, (d, b) in E.items() if b)]
out += ["當天不用的壞資料：" + "、".join(f"{s} {int(d.bad.sum())}" for s, (d, _) in E.items() if d.bad.any())]
# X4
def x4(d, side):
    ph, pl = d.high.shift(1), d.low.shift(1); up, dn = d.open + .3 * d.adr, d.open - .3 * d.adr
    r = pd.Series(np.where(d.high >= up, (d.close / up - 1) * 1e4, np.nan) if side == 1 else np.where(d.low <= dn, (1 - d.close / dn) * 1e4, np.nan), d.index); k = d.ok & d.adr.notna(); inn = (d.open <= ph) & (d.open >= pl) & k; go = ((d.open > ph) if side == 1 else (d.open < pl)) & k
    return pd.DataFrame({"raw": r[go], "x": r[go] - r[inn].mean()}).dropna()
def tab4(S, side): return pd.concat([x4(d, side) for d in S]).sort_index()
out += ["", "## X4 跳高做多（基點，未扣成本；括號＝以日期為群的 t、筆數）", "| 做法 | 減對照：全部 | ～2016 | 2017～ | 未減對照：全部 | ～2016 | 2017～ |", "|---|---:|---:|---:|---:|---:|---:|"]; J = {}
I = [prep(s) [0] for s in IDX]
for nm, S, side in (("**ETF 跳高做多（主）**", [d for d, _ in E.values()], 1), ("ETF 跳低做空", [d for d, _ in E.values()], -1), ("現貨指數 跳高做多", I, 1), ("現貨指數 跳低做空", I, -1)):
    q = tab4(S, side); r = [cl(q[c][(q.index >= a) & (q.index < b)]) for c in ("x", "raw") for _, a, b in HALF]; out.append(f"| {nm} | " + " | ".join(f"{m:+.1f}（{t:.2f}、{n}）" for m, t, n, _ in r) + " |")
    if "主" in nm: J["X4"] = judge(r[0][0], r[0][1], r[1][0], r[2][0], r[3][0] - 1 >= 3, 4)
out += ["", "各 ETF（減對照）：" + "、".join(f"{s} {x4(d, 1).x.mean():+.0f}" for s, (d, _) in E.items())]
# X5、X6：每天各 ETF 平均
def pool(l, a="0000", b="9999"): q = pd.concat(l, axis=1); q = q[(q.index >= a) & (q.index < b)]; return q.mean(axis=1).dropna().sort_index()
def line(nm, l, L, main=None):
    r = []
    for _, a, b in HALF: x = pool(l, a, b); r.append((x.mean(), nw(x, L), len(x)) if len(x) > 30 else (np.nan, np.nan, len(x)))
    if main: J[main] = judge(r[0][0], r[0][1], r[1][0], r[2][0], True, 4)
    return f"| {nm} | " + " | ".join(f"{m:+.1f}（{t:.2f}、{n}）" for m, t, n in r) + " |"
def x5(d, L=126, th=.84, col="day"): c = d.on.rolling(L, min_periods=int(.9 * L)).sum(); z = ((c - c.expanding(252).mean()) / c.expanding(252).std()).shift(1); s = np.where(z > th, -1, np.where(z < -th, 1, 0)); return pd.Series(np.where((s != 0) & d.ok, s * d[col], np.nan), d.index).dropna()
out += ["", "## X5 夜盤累積 126 天、極端才做（基點；括號＝Newey-West t、天數）", "| 做法 | 全部 | ～2016 | 2017～ |", "|---|---:|---:|---:|", line("**126 天（主）**", [x5(d) for d, _ in E.values()], 126, "X5")] + [line(f"{L} 天", [x5(d, L) for d, _ in E.values()], L) for L in (63, 252)]
z = [x5(d) for d, _ in E.values()]; sg = [np.sign(a / d.day.reindex(a.index)) for a, (d, _) in zip(z, E.values())]; out += [line("只看做多", [a[b > 0] for a, b in zip(z, sg)], 126), line("只看做空", [a[b < 0] for a, b in zip(z, sg)], 126)]
tn = rd("TNX").close
def sig(d, stock=False):
    ix = d.index.to_numpy(); n = len(ix); mon = np.array([x[:7] for x in ix]); al = tn.index.union(d.index); y = tn.reindex(al).ffill().reindex(d.index); rb = (y.shift(1) / 100 / 252 - 8 * (y - y.shift(1)) / 100).fillna(0).to_numpy(); rs = d.cc.fillna(0).to_numpy()
    last = np.zeros(n, int); c = 0
    for i in range(n - 1, -1, -1): c = 1 if i == n - 1 or mon[i] != mon[i + 1] else c + 1; last[i] = c
    last[mon == "2026-12"] = 99; a = np.zeros(n); w = .6; m = 1.0
    for i in range(n):
        if i and mon[i] != mon[i - 1]: w = .6; m = 1.0
        a[i] = 0 if last[i] > 5 else -np.sign(m - 1) if stock else -np.sign(w - .6)
        w = w * (1 + rs[i]) / (w * (1 + rs[i]) + (1 - w) * (1 + rb[i])); m *= 1 + rs[i]
    return pd.Series(a, d.index), pd.Series(last, d.index)
S6 = {s: sig(d) for s, (d, _) in E.items()}; spy = rd("SPY_adj"); spy["cc"] = spy.adj / spy.adj.shift(1) - 1; us = sig(spy)[0]
def x6(s, col="day", f=None, a=None):
    d = E[s][0]; g = (S6[s][0] if a is None else a[s]); k = (g != 0) & d.ok
    if f is not None: k &= f(s)
    v = d[col] * (1e4 if col == "cc" else 1); return (g * v)[k].dropna()
st = {s: sig(d, True)[0] for s, (d, _) in E.items()}; uf = {s: us.reindex(d.index) for s, (d, _) in E.items()}
out += ["", "## X6 月底最後 5 天再平衡（基點；括號＝Newey-West t、天數）", "| 做法 | 全部 | ～2016 | 2017～ |", "|---|---:|---:|---:|", line("**白天（主）**", [x6(s) for s in ETF], 5, "X6"), line("只看股票本月漲跌", [x6(s, a=st) for s in ETF], 5), line("收盤到收盤", [x6(s, "cc") for s in ETF], 5), line("夜盤那段", [x6(s, "on") for s in ETF], 5), line("和 SPY 訊號同方向", [x6(s, f=lambda s: uf[s] * S6[s][0] > 0) for s in ETF], 5), line("和 SPY 訊號相反", [x6(s, f=lambda s: uf[s] * S6[s][0] < 0) for s in ETF], 5), line("每月最後一天", [x6(s, f=lambda s: S6[s][1] == 1) for s in ETF], 5), line("其餘四天", [x6(s, f=lambda s: S6[s][1] > 1) for s in ETF], 5), line("月底每次做多（對照）", [E[s][0].day[(S6[s][0] != 0) & E[s][0].ok] for s in ETF], 5)]
out += ["", "各 ETF 白天：" + "、".join(f"{s} {x6(s).mean():+.0f}" for s in ETF), "", "判定：" + "、".join(f"{k} {v}" for k, v in J.items())]
open(os.path.join(HERE, "out_daily4.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
