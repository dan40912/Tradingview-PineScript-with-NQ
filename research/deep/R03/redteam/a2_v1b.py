"""攻擊 1（V1b）：跌多了就買？配對、迴歸、拆月底、拆門檻、除以波動。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt3 import *
import statsmodels.api as sm
b, f0 = v1b(); a, _ = v1a(); out = []; T = lambda s, sel=MAIN: f"{fm(s, sel)} | {st(s, sel & H1)[0].mean():+.1f} | {st(s, sel & H2)[0].mean():+.1f} |"
c = np.log1p(rs).cumsum(); j = np.arange(n); past = lambda L: np.where(j > L, c[np.maximum(j - 1, 0)] - c[np.maximum(j - 1 - L, 0)], 0)
p1, p3, p5, p10 = (past(L) for L in (1, 3, 5, 10)); vol = pd.Series(rs).rolling(21).std().shift(1).to_numpy()
out += ["## V1b 拆開看", "", "| 哪些日子 | 1999～2023 | 前半 | 後半 |", "|---|---:|---:|---:|"]
for nm, s in (("全部", b), ("只做多（股票跌 → 買）", np.where(b > 0, b, 0)), ("只做空（股票漲 → 賣）", np.where(b < 0, b, 0)), ("月底最後 5 天", np.where(lst <= 5, b, 0)), ("其他日子", np.where(lst > 5, b, 0)), ("其他日子只做多", np.where((lst > 5) & (b > 0), b, 0)), ("其他日子只做空", np.where((lst > 5) & (b < 0), b, 0)), ("只有 1 個基金要調", np.where(np.abs(f0) == 1, b, 0)), ("2 個以上要調", np.where(np.abs(f0) >= 2, b, 0))): out.append(f"| {nm} | {T(s)}")
out += ["", "每次只用一個容忍門檻：" + "；".join(f"{100*d:g} 點 {fm(v1b(D=(d,))[0])}" for d in (.005, .01, .015, .02, .025))]
# 不看債券、不看基金的「跌多了就買、漲多了就賣」
N1 = int(((b > 0) & MAIN).sum()); N2 = int(((b < 0) & MAIN).sum())
out += ["", f"## 純反轉對照（不管債券、不管基金；做多取最跌的 {N1} 天、做空取最漲的 {N2} 天，天數和 V1b 一樣）", "", "| 規則 | 1999～2023 | 前半 | 後半 | 只做多 | 只做空 |", "|---|---:|---:|---:|---:|---:|"]
def rev(p): v = np.where(MAIN, p, np.nan); lo, hi = np.sort(p[MAIN])[N1], np.sort(p[MAIN])[-N2]; return np.where(p < lo, 1, np.where(p > hi, -1, 0))
def row(nm, s): return f"| {nm} | {T(s)} {st(np.where(s > 0, s, 0))[0].mean():+.1f} | {st(np.where(s < 0, s, 0))[0].mean():+.1f} |"
out.append(row("V1b（登記版）", b))
for nm, p in (("過去 1 天", p1), ("過去 3 天", p3), ("過去 5 天", p5), ("過去 10 天", p10), ("過去 5 天 ÷ 近月波動", p5 / vol)): out.append(row(nm, rev(np.nan_to_num(p))))
# V1b 換成只看股票（債券報酬固定 0）
import rt3; bs = v1b(rb=np.zeros(n))[0]; out.append(row("V1b 但債券當成不動", bs)); bb = b.copy(); out.append("")
out.append(f"V1b 和「債券當成不動」版的方向同一天相同：{((b == bs) & (b != 0) & MAIN).sum()}／{((b != 0) & MAIN).sum()} 天")
# 債券資訊有沒有用：登記版和「債券當成不動」版不同的日子；把債券報酬整串平移（假債券）500 次
d1 = (b != 0) & (bs == 0); d2 = (b == 0) & (bs != 0); d3 = (b != 0) & (bs == b)
out.append("；".join(f"{nm} {fm(np.where(k, s, 0))}" for nm, k, s in (("兩版同方向", d3, b), ("只有登記版有訊號", d1, b), ("只有『債券不動』版有訊號", d2, bs))))
rng = np.random.default_rng(3); sh = rng.integers(500, n - 500, 500); F = np.array([[st(v1b(rb=np.roll(RB, q))[0])[0].mean(), st(v1a(rb=np.roll(RB, q))[0])[0].mean()] for q in sh[:250]])
out.append(f"假債券（債券報酬整串平移到別的年份，250 次）：V1b 平均 {F[:,0].mean():+.1f}（5%～95% {np.quantile(F[:,0],.05):+.1f}～{np.quantile(F[:,0],.95):+.1f}），真債券 {st(b)[0].mean():+.1f}，p {np.mean(F[:,0]>=st(b)[0].mean()):.2f}；V1a 平均 {F[:,1].mean():+.1f}（{np.quantile(F[:,1],.05):+.1f}～{np.quantile(F[:,1],.95):+.1f}），真債券 {st(a)[0].mean():+.1f}，p {np.mean(F[:,1]>=st(a)[0].mean()):.2f}")
# 配對：同一段（1999～2011、2012～2023）裡，過去 1、3、5、10 天漲跌和波動都相近、但沒有基金要調的日子
def match(sel, cap, K=5):
    X = np.column_stack([p1, p3, p5, p10, vol]); X = X / np.nanstd(X[MAIN], 0); q = np.where((b != 0) & sel & np.isfinite(DAY))[0]; o = np.where((b == 0) & sel & np.isfinite(DAY) & np.isfinite(vol))[0]; R = []
    for i in q:
        dd = np.abs(X[o] - X[i]); w = np.argsort((dd**2).sum(1))[:K]; w = w[(dd[w] <= cap).all(1)]
        if len(w): R.append((i, b[i] * DAY[i], b[i] * DAY[o[w]].mean(), b[i] * p1[i], b[i] * p1[o[w]].mean(), b[i] * p3[i], b[i] * p3[o[w]].mean(), b[i] * p5[i], b[i] * p5[o[w]].mean()))
    return pd.DataFrame(R, columns=["i", "x", "m", "p1", "m1", "p3", "m3", "p5", "m5"])
out += ["", "## 配對：同一段裡過去 1、3、5、10 天漲跌和近月波動都相近、但沒有基金要調的日子（最多 5 天），照同方向做", "", "相近＝每一項都差不到若干個標準差。最後一欄＝過去 1 天／3 天的漲跌（訊號反方向的大小），V1b 對 配對日。", "", "| 相近標準 | 哪些 | 配到幾天 | V1b | 配對日 | 差（月 t） | 過去 1 天、3 天 |", "|---|---|---:|---:|---:|---:|---|"]
for cap in (99, .5, .3):
    m = pd.concat([match(H1, cap), match(H2, cap)])
    for nm, k in (("全部", b[m.i] != 0), ("做多", b[m.i] > 0), ("做空", b[m.i] < 0)): z = m[k]; g = -100 * z.mean(); out.append(f"| {'不限' if cap > 9 else cap} | {nm} | {len(z)} | {z.x.mean():+.1f} | {z.m.mean():+.1f} | {(z.x-z.m).mean():+.1f}（{cl(z.x-z.m, mon[z.i]):.2f}） | {g.p1:.2f} 對 {g.m1:.2f}、{g.p3:.2f} 對 {g.m3:.2f} |")
k0 = MAIN & (b != 0); mm = pd.concat([match(H1, .5), match(H2, .5)]).i.to_numpy(); un = np.zeros(n, bool); un[k0] = True; un[mm] = False
out += ["", f"配不到相近日子的 V1b 天數 {un.sum()}，平均 {(b*DAY)[un].mean():+.1f}（月 t {cl((b*DAY)[un], mon[un]):.2f}）：這些是大跌大漲後的日子，**任何**大跌大漲都會觸發 V1b，所以沒有對照組"]
# 極端日：最笨的「昨天大跌就買、大漲就賣」有沒有一樣好
out += ["", "## 極端日：不看債券、不看基金，昨天漲跌超過 X 就反著做", "", "| 規則 | 1999～2023 | 前半 | 後半 | 2024～26-11 |", "|---|---:|---:|---:|---:|"]
big = {"V1b，2 個以上基金要調": np.where(np.abs(f0) >= 2, b, 0), "昨天漲跌 ≥ 1.5%": np.where(np.abs(p1) >= .015, -np.sign(p1), 0), "昨天漲跌 ≥ 2%": np.where(np.abs(p1) >= .02, -np.sign(p1), 0), "昨天漲跌 ≥ 2 倍近月日波動": np.where(np.abs(p1) >= 2 * vol, -np.sign(p1), 0), "過去 3 天漲跌 ≥ 3%": np.where(np.abs(p3) >= .03, -np.sign(p3), 0)}
ex = np.where((np.abs(f0) >= 2) & (np.abs(p1) < .015), b, 0); big["V1b 2 個以上，但昨天漲跌 < 1.5%"] = ex; big["昨天漲跌 ≥ 1.5%，但 V1b 不到 2 個"] = np.where((np.abs(f0) < 2) & (np.abs(p1) >= .015), -np.sign(p1), 0)
for nm, s in big.items(): out.append(f"| {nm} | " + " | ".join(fm(s, w) for w in (MAIN, H1, H2, NEW)) + " |")
# 迴歸
def reg(sel, X, nm, w=None):
    D = pd.DataFrame(X)[sel]; m = sm.OLS(DAY[sel], sm.add_constant(D)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(mon[sel])[0]}); return f"| {nm} | {int(m.nobs)} | " + "、".join(f"{k} {m.params[k]:+.1f}（{m.tvalues[k]:.1f}）" for k in D) + " |"
z = lambda p: p / np.nanstd(p[MAIN]); ok = MAIN & np.isfinite(vol) & np.isfinite(DAY); R = {"過去1天": z(p1), "過去3天": z(p3), "過去5天": z(p5), "過去10天": z(p10)}; hv = np.nan_to_num(z(vol)) - np.nanmean(z(vol)[MAIN])
RV = {**R, "過去1天×波動": z(p1) * hv, "過去5天×波動": z(p5) * hv, "波動": hv}
out += ["", "## 迴歸（V1b 方向＝+1、0、−1；其他每 1 個標準差；基點；括號＝月 t）", "", "| 模型 | 天數 | 係數 |", "|---|---:|---|", reg(ok, {"V1b": b}, "只有 V1b"), reg(ok, {"V1b": b, **R}, "加過去漲跌"), reg(ok, {"V1b": b, **RV}, "再加 × 波動"), reg(ok, {"V1b多": (b > 0) * 1.0, "V1b空": (b < 0) * -1.0, **RV}, "多空分開"), reg(ok & (lst > 5), {"V1b": b, **RV}, "只看非月底")]
# 除以波動
out += ["", "## 除以波動（每天報酬 ÷ 近 21 天日波動；單位＝倍）", ""]; S = DAY / (vol * 1e4)
for nm, s in (("V1a", a), ("V1b", b)):
    out.append(f"- {nm}：" + "；".join(f"{h} {np.mean((s*S)[k]):+.3f}（月 t {cl((s*S)[k], mon[k]):.2f}）" for h, w in (("1999～2023", MAIN), ("前半", H1), ("後半", H2)) for k in [(s != 0) & w & np.isfinite(S)]))
save("out_a2.md", out)
