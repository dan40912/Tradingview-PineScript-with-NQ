"""攻擊 1d：只用 2024 年挑，之後表現如何（真 vs 假價位）；S4 為什麼輸；要多久才驗得出來。"""
from rt2 import *
import a1_family as F
N = F.N = int(os.environ.get("N", 1000)); L = ["# 攻擊 1d 先挑後考、S4、樣本需求"]
g = setup("NQ")
def cube(g, PM, days, grp):
    S, C3 = F.perm(PM, days, grp, g.op, g.adr, g.rel, g.E, g.X, g.P, g.Q); return S
for sym in ("NQ", "ES"):
    h = setup(sym); L += ["", f"## {sym}：用前段挑 t 最高的（1,536 種），看後段"]; L += ["| 挑選期 → 考試期 | 真：挑到的在考試期每筆淨點 | 假：平均（5%～95%） | p | 真：挑選期 t 最高 30 種在考試期平均 | 假 | p |", "|---|---:|---|---:|---:|---|---:|"]
    for lab, a, b, mn in (("2024 → 2025～26-11-11", ("2024-01-01", "2024-12-31"), ("2025-01-01", "2026-11-11"), 20), ("S1 → S2＋S3", ("2024-01-01", "2025-06-30"), ("2025-07-01", "2026-11-11"), 30), ("S1＋S2 → S3", ("2024-01-01", "2025-12-31"), ("2026-01-01", "2026-11-11"), 40)):
        o = []
        for w, (x, y) in (("tr", a), ("te", b)):
            days = np.where(h.ok & (h.dates >= x) & (h.dates <= y))[0]; PM = F.mkperm(h, days, "full"); S = np.concatenate([cube(h, PM[q:q+50], days, np.minimum(h.sg, 2)) for q in range(0, N + 1, 50)]); n = np.maximum(S[..., 0], 1); m = S[..., 1] / n - h.cost; sd = np.sqrt(np.maximum(S[..., 2] / n - (S[..., 1] / n)**2, 1e-9)); o.append((S[..., 0].reshape(N+1, -1), m.reshape(N+1, -1), (m / sd * np.sqrt(n)).reshape(N+1, -1)))
        (n1, m1, t1), (n2, m2, t2) = o; t1 = np.where(n1 < mn, -9, t1); k = t1.argmax(1); one = m2[np.arange(N+1), k]; r = np.argsort(-t1, 1)[:, :30]; top = np.take_along_axis(m2, r, 1).mean(1)
        p = lambda v: (1 + (v[1:] >= v[0]).sum()) / (N + 1); q = np.unravel_index(k[0], (4, 2, 3, 4, 4, 2, 2))
        L.append(f"| {lab}（挑到：{LOC[q[0]]}、{'要' if q[1]==0 else '不要'}沒收回、IB{IBN[q[2]]}、停損 {SLR[q[3],0]:.0f}～{SLR[q[3],1]:.0f}、{TPM[q[4]]} 倍、{'保本' if q[5] else '不保本'}、{'12:29' if q[6]==0 else '15:49'}） | {one[0]:+.1f}（{n2[0,k[0]]:.0f} 筆、t {t2[0,k[0]]:.2f}） | {one[1:].mean():+.1f}（{np.quantile(one[1:],.05):+.1f}～{np.quantile(one[1:],.95):+.1f}） | {p(one):.3f} | {top[0]:+.1f} | {top[1:].mean():+.1f}（{np.quantile(top[1:],.95):+.1f}） | {p(top):.3f} |")
# S4：停損相對波動
T = real(g); T["net"] = T.p - 2.4; sl = np.array([min(max(abs(g.O[i, e] - (np.nanmax(g.H[i, 930:960]) + np.nanmin(g.L[i, 930:960])) / 2), 30), 80) for i, e in zip(T.i, T.e)]); T["r"] = sl / T.adr; T["raw"] = [abs(g.O[i, e] - (np.nanmax(g.H[i, 930:960]) + np.nanmin(g.L[i, 930:960])) / 2) for i, e in zip(T.i, T.e)]
c = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); T["m12"] = T.d * (c[T.i, 1109] - g.O[T.i, T.e]); T["m15"] = T.d * (c[T.i, 1309] - g.O[T.i, T.e])
L += ["", "## S4 為什麼輸", f"- 停損÷ADR：S1～S3 中位 {T.r[T.seg!='S4'].median():.2f}、S4 中位 {T.r[T.seg=='S4'].median():.2f}；S4 沒上限時 IB 中點距離中位 {T.raw[T.seg=='S4'].median():.0f} 點（上限 80）"]
b = T[T.seg == "S4"]; L.append(f"- S4 進場到 12:29 順著方向走：{'、'.join(f'{x:+.0f}' for x in b.m12)}（平均 {b.m12.mean():+.0f}）；到 15:49：{'、'.join(f'{x:+.0f}' for x in b.m15)}（平均 {b.m15.mean():+.0f}）")
L += ["", "| 停損範圍（12:29 出場、2 倍、保本） | S1～S3 每筆淨點（t） | S4 |", "|---|---:|---:|"]
for u in range(4):
    x = real(g, u=u); L.append(f"| {SLR[u,0]:.0f}～{SLR[u,1]:.0f} | {(x.p[x.seg!='S4']-2.4).mean():+.1f}（{tt(x.p[x.seg!='S4']-2.4):.2f}） | {(x.p[x.seg=='S4']-2.4).mean():+.1f} |")
q = T[T.seg != "S4"]; q = q.assign(g=pd.qcut(q.r, 3, labels=["小", "中", "大"])); L.append("- S1～S3 依「停損÷ADR」分三組：" + "；".join(f"{k}（中位 {x.r.median():.2f}）{x.net.mean():+.1f}（t {tt(x.net):.2f}）" for k, x in q.groupby("g", observed=True)))
F4 = [real(g, l, r, a, u, v, bb, t) for l in range(4) for r in (True, False) for a in range(3) for u in range(4) for v in range(4) for bb in (0, 1) for t in (0, 1)]; z = np.array([(x.p[x.seg == "S4"].mean() - 2.4) if (x.seg == "S4").sum() >= 5 else np.nan for x in F4]); L.append(f"- 1,536 種在 S4：{np.nanmean(z>0)*100:.0f}% 為正、中位 {np.nanmedian(z):+.1f}")
sd = T.net[T.seg != "S4"].std(); per = 118 / 34.3
L += ["", "## 要多久", f"- 每筆標準差 {sd:.0f} 點、每月約 {per:.1f} 筆。單次檢定（單尾 2.5%、八成把握）：真實 +24.9 要 {(2.8*sd/24.9)**2:.0f} 筆（{(2.8*sd/24.9)**2/per:.0f} 個月）；打對折 +12.5 要 {(2.8*sd/12.5)**2:.0f} 筆（{(2.8*sd/12.5)**2/per/12:.1f} 年）"]
md("out_a4.md", L)
