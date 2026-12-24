"""攻擊 6：X6 月底再平衡（13 檔國外 ETF）。假月底、以月分組、每筆等重、只有加拿大的年份、跟著美股、去掉壞資料、多空。"""
import io, contextlib, os
ME = os.path.dirname(os.path.abspath(__file__)); __file__ = os.path.join(ME, "..", "daily4.py"); src = open(__file__).read()
with contextlib.redirect_stdout(io.StringIO()): exec(src.split("# X4\n")[0]); J = {}; exec(src[src.index("# X5、X6"):src.index("def x5(")]); exec(src[src.index("tn = rd("):src.index("st = {s: sig")])
BAD = ("NIFTYBEES.NS",); NO = [s for s in ETF if s not in BAD]; ms = lambda d: d.str[:7]
def cm(v, g): h = pd.DataFrame({"v": np.asarray(v, float), "g": np.asarray(g)}).groupby("g").v.agg(["sum", "size"]); m = h["sum"].sum() / h["size"].sum(); r = h["sum"] - m * h["size"]; k = len(h); return m, m / (np.sqrt((r**2).sum() * k / (k - 1)) / h["size"].sum())
mu = {}
for s in ETF: d = E[s][0]; k = (S6[s][0] == 0) & d.ok; h = d.index >= "2017"; mu[s] = pd.Series(np.where(h, d.day[k & h].mean(), d.day[k & ~h].mean()), d.index)
def leg(s, a=None, adj=True, f=None):                       # 每檔的策略報酬（可扣掉平常日白天平均）
    d = E[s][0]; g = S6[s][0] if a is None else a; k = (g != 0) & d.ok & mu[s].notna()
    if f is not None: k &= f
    return (g * (d.day - (mu[s] if adj else 0)))[k].dropna()
def desc(l):                                               # 每天各 ETF 平均：NW、以月分組；每筆等重：以月分組
    x = pool(l); r = pd.concat(l); a = cm(x, ms(x.index)); b = cm(r, ms(r.index)); f = lambda q: q.mean() if len(q) else np.nan; return f"{x.mean():+.1f}（NW {nw(x, 5):.2f}、月 {a[1]:.2f}、{len(x)} 天） | {b[0]:+.1f}（{b[1]:.2f}、{len(r)} 筆） | {f(x[x.index < '2017']):+.1f}／{f(x[x.index >= '2017']):+.1f}"
H = ["| 做法 | 每天各 ETF 平均（登記的算法） | 每筆等重（以月分組 t） | ～2016／2017～ |", "|---|---:|---:|---|"]; out = H[:]
row = lambda n, l: out.append(f"| {n} | {desc(l)} |")
row("登記版", [leg(s, adj=False) for s in ETF]); row("登記版，去掉 NIFTYBEES", [leg(s, adj=False) for s in NO]); row("去掉 NIFTYBEES，扣平常日白天平均", [leg(s) for s in NO]); row("同上，只看 2008 年以後", [leg(s)[lambda v: v.index >= "2008"] for s in NO]); row("同上，只看 2017 年以後", [leg(s)[lambda v: v.index >= "2017"] for s in NO]); row("只有加拿大（1999～2007）", [leg("XIU.TO")[lambda v: v.index < "2008"]]); row("不含加拿大、巴西、NIFTYBEES", [leg(s) for s in ETF[:10]]); row("只有加拿大", [leg("XIU.TO")]); row("做多", [leg(s, f=S6[s][0] > 0) for s in NO]); row("做空", [leg(s, f=S6[s][0] < 0) for s in NO])
xx = pd.concat([leg(s) for s in NO], axis=1); c = xx.notna().sum(axis=1); xm = xx.mean(axis=1); out.append(f"\n每天有幾檔：1 檔的天數 {(c == 1).sum()}（平均 {xm[c == 1].mean():+.1f}）、2～4 檔 {((c > 1) & (c < 5)).sum()}（{xm[(c > 1) & (c < 5)].mean():+.1f}）、5 檔以上 {(c >= 5).sum()}（{xm[c >= 5].mean():+.1f}，以月分組 t {cm(xm[c >= 5], ms(xm[c >= 5].index))[1]:.2f}）")
out += ["", "各 ETF（扣平常日平均，以月分組 t）：" + "、".join(f"{s} {cm(leg(s), ms(leg(s).index))[0]:+.0f}（{cm(leg(s), ms(leg(s).index))[1]:.1f}）" for s in ETF)]
# 假月底：把每個月的界線往後移 k 個交易日，規則完全一樣
def sig2(d, k, tnx=tn):
    ix = d.index.to_numpy(); n = len(ix); mon = np.array([x[:7] for x in ix]); al = tnx.index.union(d.index); y = tnx.reindex(al).ffill().reindex(d.index); rb = (y.shift(1) / 100 / 252 - 8 * (y - y.shift(1)) / 100).fillna(0).to_numpy(); rs = d.cc.fillna(0).to_numpy(); f = np.zeros(n, int)
    for i in range(n): f[i] = 1 if i == 0 or mon[i] != mon[i - 1] else f[i - 1] + 1
    end = (f == k) if k > 0 else np.r_[mon[1:] != mon[:-1], False]; do = np.zeros(n, bool)
    for i in np.where(end)[0]: do[max(0, i - 4):i + 1] = True
    a = np.zeros(n); w = .6
    for i in range(n):
        if i and end[i - 1]: w = .6
        a[i] = -np.sign(w - .6) if do[i] else 0; w = w * (1 + rs[i]) / (w * (1 + rs[i]) + (1 - w) * (1 + rb[i]))
    return pd.Series(a, d.index)
out += ["", "## 假月底：界線移到當月第 k 個交易日（去掉 NIFTYBEES、扣平常日平均）", "| 界線 | 每天各 ETF 平均（NW t） | 每筆等重（月 t） | ～2016／2017～ |", "|---|---:|---:|---|"]; V = {}
for k in [0] + list(range(1, 16)):
    l = [leg(s, sig2(E[s][0], k)) for s in NO]; x = pool(l); r = pd.concat(l); V[k] = (x.mean(), r.mean()); b = cm(r, ms(r.index)); out.append(f"| {'**真月底**' if k == 0 else f'第 {k} 天'} | {x.mean():+.1f}（{nw(x, 5):.2f}） | {b[0]:+.1f}（{b[1]:.2f}） | {x[x.index < '2017'].mean():+.1f}／{x[x.index >= '2017'].mean():+.1f} |")
F = np.array([V[k] for k in range(5, 16)]); out.append(f"\n第 5～15 天 11 個假月底：每天平均 {F[:,0].mean():+.1f}（{F[:,0].min():+.1f}～{F[:,0].max():+.1f}）、每筆等重 {F[:,1].mean():+.1f}（{F[:,1].min():+.1f}～{F[:,1].max():+.1f}）；真月底 {V[0][0]:+.1f}、{V[0][1]:+.1f}，贏 {(F[:,0] < V[0][0]).sum()}/11、{(F[:,1] < V[0][1]).sum()}/11")
# 把月份的方向隨機對調（全部 ETF 同一個月一起換，保留市場之間的相關）
rng = np.random.default_rng(6); R = pd.concat([pd.DataFrame({"s": s, "m": ms(S6[s][0].index), "g": S6[s][0], "x": E[s][0].day - mu[s], "last": S6[s][1], "ok": E[s][0].ok})[lambda q: (q.g != 0) & q.ok & q.x.notna()] for s in NO]); PV = R.pivot_table(index="m", columns=["s", "last"], values="g"); XV = R.pivot_table(index="m", columns=["s", "last"], values="x").reindex_like(PV); G0, X0 = PV.to_numpy(), XV.to_numpy()
for lab, sel in (("全部", np.ones(len(PV), bool)), ("2008 年以後", PV.index.to_numpy() >= "2008")):
    g0, x0 = G0[sel], X0[sel]; f = lambda p: np.nanmean(g0[p] * x0); v0 = f(np.arange(len(g0))); v = np.array([f(rng.permutation(len(g0))) for _ in range(2000)]); out.append(f"把各月的方向隨機對調（{lab}，每筆等重）：真 {v0:+.1f}、對調平均 {v.mean():+.1f}、p {(1 + (v >= v0).sum())/2001:.3f}")
# 跟著美股
sp = rd("SPY_adj"); sp["cc"] = (sp.adj / sp.adj.shift(1) - 1) * 1e4; sp["day"] = (sp.close / sp.open - 1) * 1e4; uf = {s: us.reindex(E[s][0].index).fillna(0) for s in ETF}
pos = lambda s: np.searchsorted(sp.index.to_numpy(), E[s][0].index.to_numpy()) - 1
out += ["", "## 是不是只是美國訊號的影子（去掉 NIFTYBEES、扣平常日平均）"] + H; row("和 SPY 訊號同方向", [leg(s, f=uf[s] * S6[s][0] > 0) for s in NO]); row("和 SPY 訊號相反", [leg(s, f=uf[s] * S6[s][0] < 0) for s in NO]); row("改用 SPY 訊號", [leg(s, uf[s]) for s in NO]); row("亞洲澳洲", [leg(s) for s in ETF[4:10]]); row("歐洲", [leg(s) for s in ETF[:4]])
rows = []
for s in NO:
    d = E[s][0]; p = pos(s); q = pd.DataFrame({"m": ms(d.index), "s": s, "x": d.day - mu[s], "g": S6[s][0], "u": uf[s], "p1": np.where(p >= 0, sp.cc.to_numpy()[p], np.nan), "p1d": np.where(p >= 0, sp.day.to_numpy()[p], np.nan), "same": sp.day.reindex(d.index), "on": d.on, "y": d.index.str[:4]}); rows.append(q[(q.g != 0) & d.ok])
Q = pd.concat(rows).dropna(subset=["x", "p1"]); import statsmodels.api as sm
def reg(q, c, n): m = sm.OLS(q.x, sm.add_constant(q[c] / q[c].std())).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(q.m)[0]}); out.append(f"- {n}（{len(q)} 筆）：" + "、".join(f"{lab} {m.params[k]:+.1f}（{m.tvalues[k]:.1f}）" for k, lab in zip(c, [LB[k] for k in c])))
LB = {"g": "自己的訊號", "u": "SPY 的訊號", "p1": "前一晚美股漲跌", "on": "今天跳空", "same": "同一天美股白天"}; AS = ["1321.T", "1306.T", "2800.HK", "069500.KS", "0050.TW", "STW.AX"]
out += ["", "迴歸（今天白天報酬，基點；係數＝變數多 1 個標準差；括號＝以月分組 t）"]; reg(Q, ["g"], "全部"); reg(Q, ["g", "u"], "全部"); reg(Q[Q.s.isin(AS)], ["g"], "亞洲澳洲"); reg(Q[Q.s.isin(AS)], ["g", "p1", "on"], "亞洲澳洲"); reg(Q[Q.s.isin(AS)], ["g", "u", "p1", "on"], "亞洲澳洲"); reg(Q[~Q.s.isin(AS)], ["g", "u"], "歐洲加拿大巴西"); reg(Q[~Q.s.isin(AS)].dropna(subset=["same"]), ["g", "same"], "歐洲加拿大巴西")
S0 = (us * sp.day)[us != 0]; ov = pd.concat([pool([leg(s) for s in NO]).rename("a"), S0.rename("b")], axis=1).dropna(); mo = ov.groupby(ms(ov.index)).mean(); out.append(f"\n每月平均報酬：國外 vs SPY 同策略相關 {mo.a.corr(mo.b):.2f}（{len(mo)} 個月）；扣掉 SPY 能解釋的部分後，國外剩 " + (lambda m: f"{m.params['const']:+.1f}（以月分組 t {m.tvalues['const']:.2f}）")(sm.OLS(ov.a, sm.add_constant(ov.b)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(ms(ov.index))[0]})))
x = pool([leg(s) for s in NO]); mm = x.groupby(ms(x.index)).sum().sort_values(ascending=False); out.append(f"拿掉最好 5 個月 {x[~ms(x.index).isin(mm.index[:5])].mean():+.1f}、最好 10 個月 {x[~ms(x.index).isin(mm.index[:10])].mean():+.1f}；最好 5 個月：{'、'.join(mm.index[:5])}")
lg = [leg(s, f=S6[s][1] == 1) for s in NO]; ot = [leg(s, f=S6[s][1] > 1) for s in NO]; out += ["", *H]; row("每月最後一天", lg); row("其餘四天", ot); yy = pool([leg(s) for s in NO]); out.append("\n逐年（每天平均）：" + "、".join(f"{y} {v:+.0f}" for y, v in yy.groupby(yy.index.str[:4]).mean().items()))
# X5 順便
exec(src[src.index("def x5("):src.index("out += [\"\", \"## X5")]); out += ["", "## X5 去掉 NIFTYBEES", "| 做法 | 全部 | ～2016 | 2017～ |", "|---|---:|---:|---:|", line("登記版", [x5(E[s][0]) for s in ETF], 126), line("去掉 NIFTYBEES", [x5(E[s][0]) for s in NO], 126), line("只有 NIFTYBEES", [x5(E["NIFTYBEES.NS"][0])], 126)]
z = []
for s in NO: v = x5(E[s][0]); sg_ = np.sign(v / E[s][0].day.reindex(v.index)); z.append(v - sg_ * mu[s].reindex(v.index))
out.append(line("去掉 NIFTYBEES、扣平常日平均", z, 126)); out.append("NIFTYBEES 每年白天平均（基點）：" + "、".join(f"{y} {v:+.0f}" for y, v in E["NIFTYBEES.NS"][0].day.groupby(E["NIFTYBEES.NS"][0].index.str[:4]).mean().items()))
open(os.path.join(ME, "out_a6.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
