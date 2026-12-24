"""次要攻擊：V2、V3、V5 的淘汰有沒有冤枉。檢定力、寫法、別的切法。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt3 import *
import statsmodels.api as sm
out = ["## 檢定力：登記版平均、標準誤、95% 上限（真實優勢最多可能多大）", "", "| 題 | 平均 | 標準誤 | 95% 區間 | 真有 +4 基點時抓得到的機率（單尾 5%） |", "|---|---:|---:|---:|---:|"]
from scipy.stats import norm
def v2(k, L):
    d = Z[k]; c = d.on.rolling(L).sum(); m = c.expanding(252).mean(); return ((c - m).shift(1)), d.day
def pool(l, a, b): q = pd.concat(l, axis=1); q = q[(q.index >= a) & (q.index <= b)]; return q.mean(axis=1).dropna().sort_index()
def pr(nm, x, L): t = nw(x, L); se = x.mean() / t; out.append(f"| {nm} | {x.mean():+.1f} | {se:.1f} | {x.mean()-1.96*se:+.1f}～{x.mean()+1.96*se:+.1f} | {100*(1-norm.cdf(1.645-4/se)):.0f}% |")
A2 = {}
for k in Z: s, y = v2(k, 63); A2[k] = -np.sign(s) * y
pr("V2（63 天）", pool([A2[k] for k in Z], "1999-01-01", "2023-12-31"), 63)
cell = lambda d: pd.Series(np.where(d.day.shift(1) > 0, 2, 0) + np.where(d.on > 0, 1, 0), d.index)
q = Z["QQQ"]; c = cell(q); m = (q.index >= "1999-03-12") & (q.index <= "2004-12-31"); dirs = np.sign(q.day[m].groupby(c[m]).mean()); pr("V3（2005～2023）", pool([cell(d).map(dirs) * d.day for d in Z.values()], "2005-01-01", "2023-12-31"), 5)
def v5(k, h, two=False):
    d = Z[k]; adr = (d.high - d.low).rolling(10).mean().shift(1); up, dn = d.open + h * adr, d.open - h * adr; ph, pl = d.high.shift(1), d.low.shift(1)
    L = pd.Series(np.where(d.high >= up, (d.close / up - 1) * 1e4, np.nan), d.index); R = pd.Series(np.where(d.low <= dn, (1 - d.close / dn) * 1e4, np.nan), d.index); s = pd.Series(np.where(d.open > ph, 1, np.where(d.open < pl, -1, 0)), d.index)
    return pd.DataFrame({"s": s, "L": L, "R": R, "raw": np.where(s == 1, L, np.where(s == -1, R, np.nan)), "adr": adr})
V = {k: v5(k, .3) for k in Z}; pr("V5（未減對照）", pool([v.raw for v in V.values()], "1999-01-01", "2023-12-31"), 5)
# V2 別的寫法
out += ["", "## V2：別的寫法（白天報酬對「累積夜盤漲幅」；1 個標準差的係數，負＝支持；括號＝NW t，落後期＝視窗）", "", "| 視窗 | 1999～2011 | 2012～2023 | 1999～2023 | 只在極端 20% 做反向 1999～2023 | 之後 63 天白天合計：相關（t） |", "|---|---:|---:|---:|---:|---:|"]
for L in (21, 63, 126, 252):
    s = pd.concat([Z[k].on.rolling(L).sum().shift(1) for k in Z], axis=1).mean(axis=1).reindex(IX); s = (s - s.expanding(252).mean()) / s.expanding(252).std(); y = pd.Series(DAY, IX); r = []
    for w in (H1, H2, MAIN): k = w & s.notna().to_numpy() & np.isfinite(DAY); f = sm.OLS(DAY[k], sm.add_constant(s[k])).fit(cov_type="HAC", cov_kwds={"maxlags": L}); r.append(f"{f.params.iloc[1]:+.1f}（{f.tvalues.iloc[1]:.2f}）")
    k = MAIN & s.notna().to_numpy() & np.isfinite(DAY); e = np.where(s > .84, -1, np.where(s < -.84, 1, 0)); kk = k & (e != 0); r.append(f"{(e*DAY)[kk].mean():+.1f}（{nw((e*DAY)[kk], L):.2f}、{kk.sum()} 天）")
    fw = y.rolling(63).sum().shift(-62); k = MAIN & s.notna().to_numpy() & fw.notna().to_numpy(); f = sm.OLS(fw[k], sm.add_constant(s[k])).fit(cov_type="HAC", cov_kwds={"maxlags": 126}); r.append(f"{np.corrcoef(s[k], fw[k])[0,1]:+.2f}（{f.tvalues.iloc[1]:.1f}）"); out.append(f"| {L} 天 | " + " | ".join(r) + " |")
# V3 四格
out += ["", "## V3：四格每段平均（基點；兩檔平均；括號＝t）", "", "| 格 | QQQ 1999～2004（定方向） | 2005～2011 | 2012～2023 | 2024～26 |", "|---|---:|---:|---:|---:|"]
for j, nm in enumerate(("昨跌＋夜跌", "昨跌＋夜漲", "昨漲＋夜跌", "昨漲＋夜漲")):
    r = [f"{q.day[m][c[m] == j].mean():+.1f}"]
    for p in (("2005-01-01", "2011-12-31"), ("2012-01-01", "2023-12-31"), ("2024-01-01", "2026-12-23")): x = pool([d.day[cell(d) == j] for d in Z.values()], *p); r.append(f"{x.mean():+.1f}（{nw(x, 5):.2f}）")
    out.append(f"| {nm} | " + " | ".join(r) + " |")
# V5 為什麼 SPY +5.0、QQQ +0.4，合併卻 −2.1
out += ["", "## V5：合併數字為什麼比兩檔各自都低", ""]; W = "1999-01-01", "2023-12-31"; a, b = (V[k].raw[(V[k].index >= W[0]) & (V[k].index <= W[1])].dropna() for k in ("SPY", "QQQ")); bo = a.index.intersection(b.index)
out += [f"未減對照：SPY {a.mean():+.1f}（{len(a)} 次）、QQQ {b.mean():+.1f}（{len(b)} 次）；兩檔同天都進場 {len(bo)} 天：SPY {a[bo].mean():+.1f}、QQQ {b[bo].mean():+.1f}；只有 SPY {len(a)-len(bo)} 天 {a.drop(bo).mean():+.1f}；只有 QQQ {len(b)-len(bo)} 天 {b.drop(bo).mean():+.1f}"]
out += ["按「每一次進場」平均（不先合成一天）" + f"：{pd.concat([a, b]).mean():+.1f}；只看兩檔都進場的天：{(a[bo]+b[bo]).mean()/2:+.1f}（NW t {nw((a[bo]+b[bo])/2):.2f}；前半 {((a[bo]+b[bo])/2)[bo<'2012'].mean():+.1f}、後半 {((a[bo]+b[bo])/2)[bo>='2012'].mean():+.1f}）"]
out += ["", "| 切法（未減對照，1999～2023） | SPY | QQQ |", "|---|---:|---:|"]
def f(k, sel, h=.3): v = V[k] if h == .3 else v5(k, h); x = v.raw[(v.index >= W[0]) & (v.index <= W[1]) & sel(k, v)].dropna(); return f"{x.mean():+.1f}（{nw(x):.2f}、{len(x)}）"
gap = lambda k: (Z[k].open - Z[k].close.shift(1)).abs() / V[k].adr
for nm, sel in (("全部", lambda k, v: v.s != 0), ("跳高做多", lambda k, v: v.s == 1), ("跳低做空", lambda k, v: v.s == -1), ("跳空 ≥ 0.5 倍 ADR", lambda k, v: gap(k) >= .5), ("跳空 ≥ 1 倍 ADR", lambda k, v: gap(k) >= 1), ("2012 以後", lambda k, v: v.index >= "2012")): out.append(f"| {nm} | {f('SPY', sel)} | {f('QQQ', sel)} |")

T0 = pd.DataFrame({f"{k}{c}": V[k][c] for k in Z for c in ("s", "raw")}).loc[W[0]:W[1]]; one = T0.SPYraw.notna() ^ T0.QQQraw.notna(); v1 = T0[["SPYraw", "QQQraw"]].mean(axis=1); sg = np.where(T0.SPYraw.notna(), T0.QQQs == T0.SPYs, T0.SPYs == T0.QQQs)
out += ["只有一檔進場的日子再拆：另一檔也跳出範圍、但沒觸發（當下不知道） " + f"{(one & sg).sum()} 天 {v1[one & sg].mean():+.1f}；另一檔沒有跳出範圍（開盤就知道） {(one & ~sg).sum()} 天 {v1[one & ~sg].mean():+.1f}"]
# V5 正確的合併：進場當下不知道另一檔會不會也觸發，所以每檔固定各半，不能事後把「只有一檔觸發」的日子加倍
out += ["", "## V5：把合併方式改對（每檔固定一半資金，或每次進場權重相同）", "", "登記版先把同一天有進場的標的平均：兩檔都觸發（多半是趨勢日、賺）各算一半，只有一檔觸發（多半是假突破、賠）算全額。進場當下不知道另一檔會不會觸發，這個權重等於偷看。", "", "| 每次進場 | 未減對照（日叢集 t） | 減對照後（日叢集 t） | 前半（減後） | 後半（減後） | 2024～26（減後） |", "|---|---:|---:|---:|---:|---:|"]
def full(k, h):
    v = v5(k, h).copy(); per_ = np.where(v.index < "1999", 0, np.where(v.index < "2012", 1, np.where(v.index < "2024", 2, 3))); inn = (v.s == 0) & v.adr.notna(); base = np.zeros(len(v))
    for p in range(4):
        for sd, c in ((1, "L"), (-1, "R")): base[(per_ == p) & (v.s == sd)] = v[c][inn & (per_ == p)].mean()
    v["x"] = v.raw - base; v["k"] = k; return v[(v.s != 0)].dropna(subset=["raw"])
for h in (.2, .3, .4):
    F = pd.concat([full(k, h) for k in Z]); F["d"] = F.index
    def r(z, c): return f"{z[c].mean():+.1f}（{cl(z[c], z.d):.2f}）"
    for nm, u in ((f"{h} 倍、全部", F), (f"{h} 倍、跳高做多", F[F.s == 1]), (f"{h} 倍、跳低做空", F[F.s == -1])):
        if h != .3 and "全部" not in nm: continue
        z = u[(u.d >= W[0]) & (u.d <= W[1])]; out.append(f"| {nm}（{len(z)}） | {r(z, 'raw')} | {r(z, 'x')} | {r(z[z.d < '2012'], 'x')} | {r(z[z.d >= '2012'], 'x')} | {r(u[u.d >= '2024'], 'x')} |")
# V2 最強的寫法拿去考沒看過的年份
s = pd.concat([Z[k].on.rolling(126).sum().shift(1) for k in Z], axis=1).mean(axis=1).reindex(IX); s = (s - s.expanding(252).mean()) / s.expanding(252).std(); e = np.where(s > .84, -1, np.where(s < -.84, 1, 0)); r = []
for nm, w in (("1994～98", per("1994-01-01", "1998-12-31")), ("前半", H1), ("後半", H2), ("2024～26", NEW)): k = w & (e != 0) & np.isfinite(DAY); r.append(f"{nm} {(e*DAY)[k].mean():+.1f}（{k.sum()} 天、做多佔 {100*(e[k] > 0).mean():.0f}%）")
out += ["", "V2 126 天、只做極端 20%（事後挑的）：" + "；".join(r) + f"。這裡一共看了 4 種天數 × 3 種寫法，最好的一個 t 3.19"]
save("out_a6.md", out)
