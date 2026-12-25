"""攻擊 1a：檢定力。用這輪量到的標準誤，問「真實優勢是 δ 時，會看到現在這種結果、會被判失敗的機率」。含市場差異版本；另核對「幾個失敗」的算法。"""
from rt5 import *
from scipy.stats import norm
T = load(); C = pd.read_csv(f"{W}/cache/y1c.csv"); C = C[(C.date >= "2026-10-16") & (C.date != "2026-11-27")]; o = []; E = {}
for nm, q in (("第 4 輪 BTC、ETH", T[T.era == "R4"]), ("Y1A", T[T.era == "Y1A"]), ("Y1B (a)", T[T.era == "Y1B"]), ("Y1C", C)): m, t, n, k = st(q.x, q.date); E[nm] = (m, m / t, n, k, q.net.mean() - q.x.mean())
o += ["## 檢定力（標準誤以日期為群）", "| 題 | 觀察值 ± 標準誤 | 筆數（日期數） | 能以 80% 機率看出（t ≥ 2）的最小真實優勢 | " + " | ".join(f"δ＝{d:+g}：看到這麼低（或更低）的機率／判成功／判失敗" for d in (4, 6.6, 9)) + " |", "|---|---:|---:|---:|" + "---|" * 3]
for nm, (m, s, n, k, c) in E.items():
    r = []
    for d in (4, 6.6, 9): low = norm.cdf((m - d) / s); suc = norm.sf((max(2 * s, -c) - d) / s); fl = norm.cdf((max(0, 4 - 1.96 * s) - d) / s); r.append(f"{100*low:.1f}%／{100*suc:.0f}%／{100*fl:.0f}%")
    o.append(f"| {nm} | {m:+.1f} ± {s:.1f} | {n}（{k}） | {(2+.84)*s:+.1f} | " + " | ".join(r) + " |")
rng = np.random.default_rng(1); K = ["Y1A", "Y1B (a)", "Y1C"]; o += ["", "## 照登記規則的整體判定機率（每種真實優勢模擬 200,000 次；Y1A、Y1B、Y1C 三題，沒算假價位 p；Y1D 當作考不出來）", "| 真實優勢 | 市場差異 | 兩個以上失敗（撤回；Y1C 算） | 兩個以上失敗（Y1C 只當參考、不算） | 至少兩個成功且沒有失敗 | 這次三個數字「每個都這麼低或更低」 |", "|---:|---:|---:|---:|---:|---:|"]
for d in (0, 2.4, 4, 6.6, 9):
    for tau in (0, 4):
        z = np.column_stack([rng.normal(d, np.hypot(E[k][1], tau), 200000) for k in K]); s = np.array([E[k][1] for k in K]); F = (z <= 0) | (z + 1.96 * s < 4); S = z >= 2 * s; ob = np.array([E[k][0] for k in K])
        o.append(f"| {d:+g} | {tau} | {100*(F.sum(1)>=2).mean():.0f}% | {100*(F[:,:2].sum(1)>=2).mean():.0f}% | {100*((S.sum(1)>=2)&~F.any(1)).mean():.0f}% | {100*(z<=ob).all(1).mean():.2f}% |")
def pool(ks): w = np.array([E[k][1]**-2 for k in ks]); m = np.array([E[k][0] for k in ks]); mu = (w * m).sum() / w.sum(); Q = (w * (m - mu)**2).sum(); return mu, w.sum()**-.5, Q
o += ["", "## 合併（標準誤倒數平方加權）"]
for lab, ks in (("新資料 Y1A＋Y1B(a)＋Y1C", K), ("只有 Y1A＋Y1B(a)", K[:2]), ("第 4 輪＋Y1A＋Y1B(a)＋Y1C", list(E)), ("只有新日期：Y1A＋Y1C", ["Y1A", "Y1C"])): m, s, Q = pool(ks); from scipy.stats import chi2; o.append(f"- {lab}：{m:+.1f} ± {s:.1f}（t {m/s:.2f}；95% {m-1.96*s:+.1f}～{m+1.96*s:+.1f}）；各題是否同一個值：p {chi2.sf(Q, len(ks)-1):.3f}")
a, b = T[T.era == "R4"], T[(T.era == "Y1A") & T.sym.isin(["BTC", "ETH"])]; m, t, n, k = st(b.x, b.date); d, td = dif(b, a); o += ["", "## BTC、ETH 自己前後比", f"- 2024～2026：{n} 筆（{k} 天）、方向 {m:+.1f}（t {t:.2f}）、淨 {b.net.mean():+.1f}（t {D.tday(b.net.to_numpy(), b.date.to_numpy()):.2f}）；第 4 輪 {a.x.mean():+.1f}、淨 {a.net.mean():+.1f}；相差 {d:+.1f}（t {td:.2f}）"]
q = T[T.sym.isin(["BTC", "ETH"])]; o.append(f"- BTC、ETH 2017～2026 合起來：{fm(q)}、淨 {q.net.mean():+.1f}（t {D.tday(q.net.to_numpy(), q.date.to_numpy()):.2f}）；2024 年起佔 {len(b)} 筆")
g = T[(T.era == "Y1B")]; d, td = dif(a, g); o.append(f"- 同一段 2017～2023：BTC、ETH {a.x.mean():+.1f} 對 8 個小幣 {g.x.mean():+.1f}，相差 {d:+.1f}（t {td:.2f}，同日已分群）")
o += ["", "## 所有加密資料合併（以日期分群）", "| 組 | 筆數（日期數） | 方向優勢（t） | 淨點（t） | 減同一分鐘同方向其他日（t） |", "|---|---:|---:|---:|---:|"]
for lab, w in (("**全部 2017～2026**", T), ("　BTC、ETH", q), ("　8 個小幣", T[~T.sym.isin(["BTC", "ETH"])]), ("　第 4 輪", a), ("　第 5 輪", T[T.era != "R4"]), ("　～2020", T[T.date < "2021"]), ("　2021～2023", T[(T.date >= "2021") & (T.date < "2024")]), ("　2024～", T[T.date >= "2024"])): o.append(f"| {lab} | {fm(w)} | {w.net.mean():+.1f}（{D.tday(w.net.to_numpy(), w.date.to_numpy()):.2f}） | {w.ex.mean():+.1f}（{D.tday(w.ex.to_numpy(), w.date.to_numpy()):.2f}） |")
m, t, *_ = st(T.x, T.date); mo = D.tday(T.x.to_numpy(), T.date.str[:7].to_numpy()); o.append(f"\n全部合併改用月份分群 t {mo:.2f}；真實優勢 95% 區間 {ci(m, t)}")
out("out_b1.md", o)
