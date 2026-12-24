"""攻擊 2～4：日曆效應、參數、以月重抽、去掉最好的幾天、逐年。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt3 import *
rng = np.random.default_rng(11); a, da = v1a(); b, _ = v1b(); out = ["## 日曆效應", ""]; E = (lst <= 5) & MAIN; g = pd.factorize(mon[E])[0]; M = g.max() + 1
out += [f"月底 5 天每次都做多：{fm(np.where(lst <= 5, 1, 0))}；前半 {fm(np.where(lst <= 5, 1, 0), H1)}；後半 {fm(np.where(lst <= 5, 1, 0), H2)}", f"V1a 做多月 {((a > 0) & E).sum()} 天、做空 {((a < 0) & E).sum()} 天"]
R = np.full((M, 5), np.nan); S = np.zeros((M, 5)); p = 5 - lst[E]; R[g, p] = DAY[E]; S[g, p] = a[E]; t0 = np.nansum(R * S) / np.isfinite(R).sum()
def perm(R, S, N=5000):
    hf = np.array([mon[E][g == m][0] < "2012" for m in range(len(R))]); f = np.zeros(N)
    for q in range(N): z = np.arange(len(R)); [z.__setitem__(w, rng.permutation(w)) for w in (np.where(hf)[0], np.where(~hf)[0])]; f[q] = np.nansum(R * S[z]) / np.isfinite(R).sum()
    return f
f = perm(R, S); out += [f"把各月的 5 天訊號整組對調（前後半各自對調，5,000 次）：假的平均 {f.mean():+.1f}（5%～95% {np.quantile(f,.05):+.1f}～{np.quantile(f,.95):+.1f}），真的 {t0:+.1f}，**單尾 p {(1+(f>=t0).sum())/5001:.4f}**"]
f = np.array([np.nansum(R * S * rng.choice([-1, 1], (M, 1))) / np.isfinite(R).sum() for _ in range(5000)]); out += [f"每月方向隨機正負：p {(1+(f>=t0).sum())/5001:.4f}"]
# V1b：保留日子，訊號依月整組打亂正負
kb = (b != 0) & MAIN; gb = pd.factorize(mon[kb])[0]; xb = (b * DAY)[kb]; f = np.array([(xb * rng.choice([-1, 1], gb.max() + 1)[gb]).mean() for _ in range(5000)]); out += [f"V1b：同一批日子每次都做多 {fm(np.where(b != 0, 1, 0))}；每月方向隨機正負 p {(1+(f>=xb.mean()).sum())/5001:.4f}"]
# 參數
out += ["", "## V1a 參數", "", "| 改什麼 | 1999～2023 | 前半 | 後半 | 2024～26-11 |", "|---|---:|---:|---:|---:|"]
row = lambda nm, s: out.append(f"| {nm} | {fm(s)} | {st(s, H1)[0].mean():+.1f} | {st(s, H2)[0].mean():+.1f} | {st(s, NEW)[0].mean():+.1f} |")
for k in (1, 2, 3, 4, 5, 6, 7, 8, 10): row(f"最後 {k} 天{'（登記）' if k == 5 else ''}", v1a(k)[0])
for k in range(1, 9): row(f"只做倒數第 {k} 天", np.where(lst == k, -np.sign(da), 0))
row("倒數第 5～2 天（去掉每月最後一天）", np.where((lst >= 2) & (lst <= 5), -np.sign(da), 0))
for t in (.5, .7): row(f"目標 {100*t:.0f}%", v1a(tgt=t)[0])
B = {"存續期間 5": bond(5), "存續期間 12": bond(12), "債券用 IEF 實際報酬（2002-08 起）": etf("IEF"), "債券用 TLT 實際報酬（2002-08 起）": etf("TLT")}
for k, v in B.items(): row(k, v1a(rb=v)[0])
s = v1a()[0]; q = np.abs(da)[E]
for nm, lo, hi in (("偏離 < 0.5 點", 0, .005), ("0.5～1 點", .005, .01), ("1～2 點", .01, .02), ("> 2 點", .02, 1)): row(f"只做{nm}", np.where((np.abs(da) >= lo) & (np.abs(da) < hi), s, 0))
kk = E & np.isfinite(DAY) & (s != 0); bb = kk & (np.abs(da) >= .01); out.append(f"| （偏離 ≥ 1 點的 {bb.sum()} 天佔天數 {100*bb.sum()/kk.sum():.0f}%、佔全部獲利 {100*(s*DAY)[bb].sum()/(s*DAY)[kk].sum():.0f}%） | | | | |")
w = np.abs(da); wt = lambda k: (s * DAY * w)[k].sum() / w[k].sum(); out.append(f"| 依偏離大小加權 | {wt(E & np.isfinite(DAY)):+.1f}（月 t {cl((s*DAY*w)[E & np.isfinite(DAY)], mon[E & np.isfinite(DAY)]):.2f}） | {wt(E & H1 & np.isfinite(DAY)):+.1f} | {wt(E & H2):+.1f} | {wt((lst <= 5) & NEW):+.1f} |")
G = [st(v1a(k, rb=r, tgt=t)[0])[0].mean() for k in (3, 4, 5, 6, 7, 8) for r in (bond(5), RB, bond(12), B["債券用 IEF 實際報酬（2002-08 起）"], B["債券用 TLT 實際報酬（2002-08 起）"]) for t in (.5, .6, .7)]; out.append(f"\n天數 × 債券 × 目標共 {len(G)} 格：全部為正 {sum(x > 0 for x in G)}，中位 {np.median(G):+.1f}，範圍 {min(G):+.1f}～{max(G):+.1f}")
out += ["", "## V1b 參數", "", "| 改什麼 | 1999～2023 | 前半 | 後半 | 2024～26-11 |", "|---|---:|---:|---:|---:|"]
for nm, s in [("登記版", b)] + [(f"目標 {100*t:.0f}%", v1b(tgt=t)[0]) for t in (.5, .7)] + [(k, v1b(rb=v)[0]) for k, v in B.items()] + [("容忍加倍（1～5 點）", v1b(D=(.01, .02, .03, .04, .05))[0]), ("容忍減半（0.25～1.25 點）", v1b(D=(.0025, .005, .0075, .01, .0125))[0])]: row(nm, s)
# 以月重抽
out += ["", "## 以月為單位重抽 10,000 次、拿掉最好的", "", "| 題 | 期間 | 平均 | 95% 區間 | P(平均 ≤ 1 基點成本) | 前後半都 > 1 的比例 |", "|---|---|---:|---:|---:|---:|"]
def boot(s, sel, N=10000): x, m, _ = st(s, sel); z = pd.DataFrame({"x": x, "m": m}).groupby("m").x.agg(["sum", "size"]).to_numpy(); i = rng.integers(0, len(z), (N, len(z))); return z[i, 0].sum(1) / z[i, 1].sum(1)
for nm, s in (("V1a", a), ("V1b", b)):
    h = boot(s, H1), boot(s, H2)
    for p, w in (("1999～2023", MAIN), ("前半", H1), ("後半", H2), ("2024～26-11", NEW)): z = boot(s, w); out.append(f"| {nm} | {p} | {st(s, w)[0].mean():+.1f} | {np.quantile(z,.025):+.1f}～{np.quantile(z,.975):+.1f} | {np.mean(z <= 1):.3f} | {f'{np.mean((h[0] > 1) & (h[1] > 1)):.2f}' if p == '1999～2023' else ''} |")
out += [""]
for nm, s in (("V1a", a), ("V1b", b)):
    x, m, d = st(s); o = np.argsort(-x); r = lambda k: f"{np.delete(x, o[:k]).mean():+.1f}（月 t {cl(np.delete(x, o[:k]), np.delete(m, o[:k])):.2f}）"; mm = pd.Series(x).groupby(m).sum().sort_values(); keep = lambda bad: f"{x[~bad].mean():+.1f}（{cl(x[~bad], m[~bad]):.2f}）"
    lo = np.argsort(x); tr = lambda k: np.delete(x, np.r_[o[:k], lo[:k]]).mean()
    out += [f"- {nm}：拿掉最好 5 天 {r(5)}、10 天 {r(10)}、20 天 {r(20)}；最好和最差各拿掉 10 天 {tr(10):+.1f}、各 20 天 {tr(20):+.1f}；最好 3 個月（{'、'.join(mm.index[-3:][::-1])}）{keep(np.isin(m, mm.index[-3:]))}；拿掉 2008-09～2009-03、2020-02～04 {keep(((m >= '2008-09') & (m <= '2009-03')) | ((m >= '2020-02') & (m <= '2020-04')))}；勝率 {100*np.mean(x > 0):.1f}%、中位 {np.median(x):+.1f}；賺錢月份 {100*np.mean(mm > 0):.0f}%"]
    out += ["  - 逐 5 年：" + "、".join(f"{y}～{y+4} {fm(s, per(f'{y}-01-01', f'{y+4}-12-31') & (ix <= '2026-11-30'))}" for y in (1994, 1999, 2004, 2009, 2014, 2019, 2024))]
    out += ["  - 逐年：" + "、".join(f"{y} {st(s, per(f'{y}-01-01', f'{y}-12-31') & (ix <= '2026-11-30'))[0].mean():+.0f}" for y in range(1999, 2027))]
x, m, d = st(a); y = pd.Series(x).groupby([v[:4] for v in m]).mean(); xb, mb, _ = st(b); yb = pd.Series(xb).groupby([v[:4] for v in mb]).mean(); out += ["", f"1999～2023 為正的年數：V1a {(y > 0).sum()}/25、V1b {(yb > 0).sum()}/{len(yb)}"]
z = np.where((a != 0) & (b != 0), b, 0); ov = (a != 0) & (b != 0) & MAIN; out += [f"V1a 和 V1b 重疊 {ov.sum()} 天（同方向 {(a == b)[ov].sum()}），這些天 V1a 平均 {(a*DAY)[ov].mean():+.1f}；V1a 沒重疊的 {((a != 0) & (b == 0) & MAIN).sum()} 天 {fm(np.where(b == 0, a, 0))}，前半 {st(np.where(b == 0, a, 0), H1)[0].mean():+.1f}、後半 {st(np.where(b == 0, a, 0), H2)[0].mean():+.1f}"]
for nm, s in (("V1a", a), ("V1b", b)): out += [f"{nm} 多空 × 前後半：" + "；".join(f"{h}{'做多' if q > 0 else '做空'} {fm(np.where(s == q, s, 0), w)}" for h, w in (("前半", H1), ("後半", H2), ("2024～26 ", NEW)) for q in (1, -1))]
out += [f"程式小錯：daily.py 把 2026-12-16～12-22 當成「月底最後 5 天」（12 月還沒過完）。拿掉後 2024～26 V1a {st(a, NEW)[0].mean():+.1f}（登記版 +9.8）；不影響 1999～2023"]
save("out_a3.md", out)
