"""攻擊 5：做不做得到。成本、NQ/ES 1 分 K 早盤與下午、最差一天、1 口 MNQ、55/145 之類的出場（事後探索）。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
from rt3 import *
import deep as D
rng = np.random.default_rng(5); a, _ = v1a(); b, _ = v1b(); out = ["## 日線：扣成本後（基點；括號＝月 t）", "", "| 題 | 期間 | 0 | 1 | 2 | 3 | 每年天數 |", "|---|---|---:|---:|---:|---:|---:|"]
for nm, s in (("V1a", a), ("V1b", b)):
    for p, w, y in (("1999～2023", MAIN, 25), ("2012～2023", H2, 12), ("2024～26-11", NEW, 2.92)): x, m, _ = st(s, w); out.append(f"| {nm} | {p} | " + " | ".join(f"{x.mean()-c:+.1f}（{cl(x-c, m):.2f}）" for c in (0, 1, 2, 3)) + f" | {len(x)/y:.0f} |")
q = Z["QQQ"].day.reindex(IX).to_numpy(); out += ["", "只看 QQQ（最接近 NQ）：" + "；".join(f"{nm} {p} {(s*q)[k].mean():+.1f}（月 t {cl((s*q)[k], mon[k]):.2f}）" for nm, s in (("V1a", a), ("V1b", b)) for p, w in (("1999～2011", H1), ("2012～2023", H2), ("2024～26-11", NEW)) for k in [(s != 0) & w & np.isfinite(q)])]
# 換算成今天的 1 口 MNQ
P0 = 28000; out += ["", f"## 換算成 1 口 MNQ（NQ {P0:,} 點、1 點 $2、成本 2.4 點；以月重抽一年 12 個月 20,000 次）", "", "| 題 | 用哪段 | 每次扣成本（點） | 每次標準差（點） | 一年平均 | 一年 5%～95% | 一年賠錢機率 | 歷史最差一天（點） |", "|---|---|---:|---:|---:|---:|---:|---:|"]
for nm, s in (("V1a", a), ("V1b", b)):
    for p, w in (("1999～2023", MAIN), ("2012～2023", H2)):
        k = (s != 0) & w & np.isfinite(q); x = (s * q)[k] / 1e4 * P0 - 2.4; allm = pd.unique(mon[w]); g = pd.Series(x).groupby(mon[k]).sum().reindex(allm).fillna(0).to_numpy() * 2; f = g[rng.integers(0, len(g), (20000, 12))].sum(1)
        out.append(f"| {nm} | {p} | {x.mean():+.0f} | {x.std():.0f} | ${f.mean():+,.0f} | ${np.quantile(f,.05):+,.0f}～${np.quantile(f,.95):+,.0f} | {100*np.mean(f<0):.0f}% | {x.min():,.0f} |")
# 1 分 K
out += ["", "## NQ、ES 1 分 K（2024-01～2026-11，點，未扣成本；t 以月叢集）", "", "| 商品 | 題 | 天數 | 整天 09:30→15:59 | 09:30→12:29 | 12:30→15:59 | 標準差 | 最差一天 | 盤中最大浮虧中位／最差 | 勝率 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
G = {k: D.load(k) for k in ("NQ", "ES")}; SG = {"V1a": pd.Series(a, IX), "V1b": pd.Series(b, IX), "每天做多": pd.Series(np.ones(n), IX)}
def tab(g, s, lo="2024-01-01", hi="2026-11-30"):
    r = []; C = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
    for i, d in enumerate(g.dates):
        v = s.get(d, 0)
        if v == 0 or not lo <= d <= hi or g.last[i] < 389 or not np.isfinite(g.O[i, 930]): continue
        o, m, c = g.O[i, 930], C[i, 1109], C[i, 1319]; H, L = np.nanmax(g.H[i, 930:1320]), np.nanmin(g.L[i, 930:1320]); r.append((i, d, v, v * (c - o), v * (m - o), v * (c - m), (o - L) if v > 0 else (H - o), g.adr[i], o))
    return pd.DataFrame(r, columns=["i", "d", "v", "x", "am", "pm", "mae", "adr", "o"])
for sym, g in G.items():
    for nm in ("V1a", "V1b", "每天做多"): z = tab(g, SG[nm]); m = z.d.str[:7]; out.append(f"| {sym} | {nm} | {len(z)} | " + " | ".join(f"{z[c].mean():+.1f}（{cl(z[c], m):.2f}）" for c in ("x", "am", "pm")) + f" | {z.x.std():.0f} | {z.x.min():,.0f} | {z.mae.median():.0f}／{z.mae.max():,.0f} | {100*(z.x>0).mean():.0f}% |")
z = tab(G["NQ"], SG["V1a"]); out += ["", "V1a NQ 逐年（點／次）：" + "、".join(f"{y} {x.mean():+.0f}（{len(x)} 天）" for y, x in z.x.groupby(z.d.str[:4])) + f"；扣 2.4 點後 35 個月合計 {z.x.sum()-2.4*len(z):+,.0f} 點＝1 口 MNQ ${2*(z.x.sum()-2.4*len(z)):+,.0f}；拿掉最好 3 天剩 {np.sort(z.x)[:-3].mean()-2.4:+.1f} 點／次"]
e = z.x.cumsum() - 2.4 * np.arange(1, len(z) + 1); out += [f"　累計最大回落 {(e.cummax()-e).max():,.0f} 點（1 口 MNQ ${2*(e.cummax()-e).max():,.0f}）"]
# V1a 一天裡哪個半小時、月底第幾天
g = G["NQ"]; C = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); z = tab(g, SG["V1a"]); hh = np.array([[v * (C[i, 959 + 30 * k] - (g.O[i, 930] if k == 0 else C[i, 929 + 30 * k])) for k in range(13)] for i, v in zip(z.i, z.v)])
out += ["　NQ V1a 每半小時平均（點）：" + "、".join(f"{9+(30+30*k)//60}:{(30+30*k)%60:02d} {hh[:, k].mean():+.1f}" for k in range(13)), "　倒數第幾天：" + "、".join(f"第 {j} 天 {z.x[z.d.map(dict(zip(ix, lst))) == j].mean():+.0f}" for j in (5, 4, 3, 2, 1)) + f"；拿掉每月最後一天後 {z.x[z.d.map(dict(zip(ix, lst))) > 1].mean():+.1f} 點／次"]
# 止盈止損（事後探索）
out += ["", "## 換成止盈止損（**事後探索**，NQ；每次點數，未扣 2.4 點成本；括號＝減掉同一天反方向後除以 2 的「方向優勢」和它的月 t）", "", "| 題 | 進場 | 55／145 | 100／100 | 150／300 | 300／150 | 抱到 15:59 |", "|---|---|---:|---:|---:|---:|---:|"]
g = G["NQ"]
for nm in ("V1a", "V1b"):
    z = tab(g, SG[nm]); m = z.d.str[:7]
    for lab, e in (("09:30", 930), ("10:00", 960), ("12:30", 1110)):
        c = []
        for tp, sl in ((55, 145), (100, 100), (150, 300), (300, 150), (9e9, 9e9)):
            f = np.array([[D.sim(g.O[i], g.H[i], g.L[i], g.C[i], e, sg * v, tp, sl, 1319)[0] for sg in (1, -1)] for i, v in zip(z.i, z.v)]); w = (f[:, 0] - f[:, 1]) / 2; c.append(f"{f[:,0].mean():+.1f}（{w.mean():+.1f}、{cl(w, m):.2f}）")
        out.append(f"| {nm} | {lab} | " + " | ".join(c) + " |")
save("out_a4.md", out)
