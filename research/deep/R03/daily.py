"""V1a、V1b、V2、V3、V5：日線、只做白天。登記見 00_事先登記.md。"""
import os
import numpy as np, pandas as pd
from scipy.stats import norm
from statsmodels.stats.multitest import multipletests
HERE = os.path.dirname(os.path.abspath(__file__)); DD = os.path.join(HERE, "..", "daily")
rd = lambda s: pd.read_csv(os.path.join(DD, s + ".csv.gz")).set_index("date")
Z = {}
for s in ("SPY", "QQQ"):
    d = rd(s + "_adj"); d["day"] = (d.close / d.open - 1) * 1e4; cc = d.adj / d.adj.shift(1); d["on"] = (cc / (d.close / d.open) - 1) * 1e4; d["cc"] = cc - 1
    d["adr"] = (d.high - d.low).rolling(10).mean().shift(1); Z[s] = d
def nw(x, L):
    x = np.asarray(x, float); n = len(x); u = x - x.mean(); v = u @ u / n
    for k in range(1, min(L, n - 1) + 1): v += 2 * (1 - k / (L + 1)) * (u[k:] @ u[:-k]) / n
    return x.mean() / np.sqrt(v / n)
P = [("1999～2011", "1999-01-01", "2011-12-31"), ("2012～2023", "2012-01-01", "2023-12-31"), ("1999～2023", "1999-01-01", "2023-12-31"), ("2024～26", "2024-01-01", "2026-12-23"), ("1993～98 SPY", "1993-01-01", "1998-12-31")]
S = {}                                                     # 名稱 → {標的: 每日策略報酬(白天), 夜盤}
# V1
spy = Z["SPY"]; y = rd("TNX").close.reindex(spy.index).ffill(); rb = (y.shift(1) / 100 / 252 - 8 * (y - y.shift(1)) / 100).fillna(0).to_numpy(); rs = spy.cc.fillna(0).to_numpy(); ix = spy.index.to_numpy(); mon = np.array([x[:7] for x in ix]); n = len(ix)
last = np.zeros(n, int); c = 0
for i in range(n - 1, -1, -1): c = 1 if i == n - 1 or mon[i] != mon[i + 1] else c + 1; last[i] = c
last[mon == mon[-1]] = 99                                # 紅隊抓到：最後一個月還沒過完，不能當成月底
dr = lambda w, i: w * (1 + rs[i]) / (w * (1 + rs[i]) + (1 - w) * (1 + rb[i]))
a, w, dev = np.zeros(n), .6, np.zeros(n)
for i in range(n):
    if i and mon[i] != mon[i - 1]: w = .6
    dev[i] = w - .6; a[i] = -np.sign(w - .6) if last[i] <= 5 else 0
    w = dr(w, i)
b, W = np.zeros(n), np.full(5, .6); D5 = np.array([.005, .01, .015, .02, .025])
for i in range(n):
    f = np.where(np.abs(W - .6) > D5, np.sign(W - .6), 0); b[i] = -np.sign(f.sum()); W = np.where(f != 0, .6, W); W = np.array([dr(k, i) for k in W])
for nm, sg in (("V1a", a), ("V1b", b)):
    sg = pd.Series(sg, ix); S[nm] = {k: (lambda q: q[q.s != 0])(pd.DataFrame({"s": sg.reindex(Z[k].index).fillna(0), "x": sg.reindex(Z[k].index) * Z[k].day, "o": sg.reindex(Z[k].index) * Z[k].on})) for k in Z}
bnd = rd("TNX")
# V2
def v2(k, L):
    d = Z[k]; c = d.on.rolling(L).sum().shift(0); c = c.where(d.on.notna()); m = c.expanding(252).mean(); sg = -np.sign((c - m).shift(1)); return pd.DataFrame({"s": sg, "x": sg * d.day, "o": np.nan}).dropna(subset=["x"]).query("s != 0")
S["V2"] = {k: v2(k, 63) for k in Z}; X2 = {L: {k: v2(k, L) for k in Z} for L in (21, 252)}
# V3
def cell(d): return np.where(d.day.shift(1) > 0, 2, 0) + np.where(d.on > 0, 1, 0)
q = Z["QQQ"]; cq = pd.Series(cell(q), q.index); m = (q.index >= "1999-03-12") & (q.index <= "2004-12-31"); dirs = np.sign(q.day[m].groupby(cq[m]).mean()); cellm = {k: q.day[m][cq[m] == k].mean() for k in range(4)}
S["V3"] = {}
for k, d in Z.items(): sg = pd.Series(cell(d), d.index).map(dirs); S["V3"][k] = pd.DataFrame({"s": sg, "x": sg * d.day, "o": np.nan})[d.index >= "2005-01-01"]
# V5
def v5(k, h):
    d = Z[k]; ph, pl = d.high.shift(1), d.low.shift(1); up, dn = d.open + h * d.adr, d.open - h * d.adr
    L = pd.Series(np.where(d.high >= up, (d.close / up - 1) * 1e4, np.nan), d.index); R = pd.Series(np.where(d.low <= dn, (1 - d.close / dn) * 1e4, np.nan), d.index)
    s = np.where(d.open > ph, 1, np.where(d.open < pl, -1, 0)); raw = pd.Series(np.where(s == 1, L, np.where(s == -1, R, np.nan)), d.index); per = np.where(d.index < "1999", 0, np.where(d.index < "2012", 1, np.where(d.index < "2024", 2, 3)))
    inn = (s == 0) & d.adr.notna(); base = np.zeros(len(d))
    for p in range(4):
        for sd, z in ((1, L), (-1, R)): base[(per == p) & (s == sd)] = z[inn & (per == p)].mean()
    return pd.DataFrame({"s": s, "x": raw - base, "raw": raw, "o": np.nan}).dropna(subset=["x"])
S["V5"] = {k: v5(k, .3) for k in Z}; X5 = {h: {k: v5(k, h) for k in Z} for h in (.2, .4)}
def pool(m, col, a, b): q = pd.concat([v[(v.index >= a) & (v.index <= b)][col] for v in m.values()], axis=1); return q.mean(axis=1).dropna().sort_index()
def f(x, L): return f"{x.mean():+.1f}（{nw(x, L):.2f}、{len(x)}）" if len(x) > 30 else "—"
out = ["單位：每次的白天報酬（基點，未扣 1 基點成本）；括號＝Newey-West t、天數。V5 是「減去開在範圍內的日子」。", "| 題 | " + " | ".join(p[0] for p in P) + " | SPY／QQQ 各自 1999～2023 | 夜盤 1999～2023 |", "|---|" + "---:|" * (len(P) + 2)]
res = {}
for nm in ("V1a", "V1b", "V2", "V3", "V5"):
    L = 63 if nm == "V2" else 5; PP = [(p, "2005-01-01" if nm == "V3" and a0 < "2005" and a0 >= "1999" else a0, b0) for p, a0, b0 in P]; xs = [pool(S[nm], "x", a0, b0) for _, a0, b0 in PP]
    if nm == "V3": xs[4] = pd.Series(dtype=float)
    each = [S[nm][k].x[(S[nm][k].index >= PP[2][1]) & (S[nm][k].index <= "2023-12-31")].mean() for k in Z]; o = pool(S[nm], "o", *PP[2][1:]) if nm.startswith("V1") else pd.Series(dtype=float)
    net = pool(S[nm], "raw", *PP[2][1:]).mean() if nm == "V5" else xs[2].mean(); res[nm] = (xs[0].mean(), xs[1].mean(), nw(xs[2], L), net, each, xs[2].mean())
    out.append(f"| {nm} | " + " | ".join(f(x, L) for x in xs) + f" | {each[0]:+.1f}／{each[1]:+.1f} | {f(o, L)} |")
ks = list(res); hp = multipletests([1 - norm.cdf(res[k][2]) for k in ks], method="holm")[1]; out += ["", "| 題 | 合併 t | Holm p | 前後兩半同正 | 扣成本後（基點） | SPY、QQQ 都正 | 判定 |", "|---|---:|---:|---|---:|---|---|"]
for k, p in zip(ks, hp):
    a0, b0, t, net, e, mu = res[k]; ok = p < .05 and a0 > 0 and b0 > 0 and net - 1 >= 3 and min(e) > 0; bad = mu <= 1 or a0 * b0 < 0
    out.append(f"| {k} | {t:.2f} | {p:.3f} | {'是' if a0 > 0 and b0 > 0 else '否'} | {net-1:+.1f} | {'是' if min(e) > 0 else '否'} | {'候選' if ok else '淘汰' if bad else '證據不足'} |")
out += ["", "V1a 多空：" + "、".join(f"{n} {pool({k: v[v.s == s] for k, v in S['V1a'].items()}, 'x', '1999-01-01', '2023-12-31').mean():+.1f}" for n, s in (("做多", 1), ("做空", -1))) + "；V1b 多空：" + "、".join(f"{n} {pool({k: v[v.s == s] for k, v in S['V1b'].items()}, 'x', '1999-01-01', '2023-12-31').mean():+.1f}" for n, s in (("做多", 1), ("做空", -1)))]
out += ["V2 其他天數（1999～2023）：" + "、".join(f"{L} 天 {f(pool(m, 'x', '1999-01-01', '2023-12-31'), 63)}" for L, m in X2.items())]
out += ["V3 四格方向（QQQ 1999～2004 平均基點）：" + "、".join(f"{n} {cellm[k]:+.1f}" for k, n in ((0, "昨跌＋夜跌"), (1, "昨跌＋夜漲"), (2, "昨漲＋夜跌"), (3, "昨漲＋夜漲")))]
out += ["V5 鄰近參數（1999～2023）：" + "、".join(f"{h} 倍 {f(pool(m, 'x', '1999-01-01', '2023-12-31'), 5)}、未減對照 {pool(m, 'raw', '1999-01-01', '2023-12-31').mean():+.1f}" for h, m in X5.items()) + f"；0.3 倍未減對照 {pool(S['V5'], 'raw', '1999-01-01', '2023-12-31').mean():+.1f}"]
eq = lambda c, a0, b0: pd.concat([v[(v.index >= a0) & (v.index <= b0)][c] for v in S["V5"].values()]).sort_index()
def cl(x): h = x.groupby(level=0).agg(["sum", "size"]); m = h["sum"].sum() / h["size"].sum(); r = h["sum"] - m * h["size"]; return f"{m:+.1f}（{m / (np.sqrt((r**2).sum()) / h['size'].sum()):.2f}、{len(x)} 筆）"
out += ["", "V5 更正（紅隊抓到：先把同一天平均，會把只有一檔觸發的日子放大；進場時並不知道另一檔會不會觸發）。改成每筆等重：" + "、".join(f"{p} {cl(eq('x', a0, b0))}" for p, a0, b0 in P[:4]) + f"；1999～2023 未減對照 {cl(eq('raw', '1999-01-01', '2023-12-31'))} → 證據不足"]
open(os.path.join(HERE, "out_daily.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
