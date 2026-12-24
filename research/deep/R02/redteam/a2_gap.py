"""攻擊 1b：是「前日範圍」重要，還是「跳空大」重要？同一套進出場（IB30、停損 30～80、2 倍、保本、12:29），方向一律順跳空。"""
from rt2 import *
import statsmodels.api as sm
L = ["# 攻擊 1b 前日範圍 vs 跳空大小（S1～S3，淨點）"]
for sym in ("NQ", "ES"):
    g = setup(sym); D3 = np.where(g.ok & (g.sg < 3))[0]; R = []
    for i in D3:
        gap = -g.rel[i, 4]; d = 1 if gap > 0 else -1; z = 0 if d == 1 else 1; r = g.rel[i]; e = g.E[i, 1, z]
        out = (r[2] < 0 and r[1] < 0) if d == 1 else (r[3] > 0 and r[0] > 0); va = r[1] < 0 if d == 1 else r[0] > 0
        lo, hi = g.X[i, 1, z]; op, A = g.op[i], g.adr[i]
        if e < 0: R.append((i, g.sg[i], d, abs(gap), va, out, np.nan, np.nan, np.nan, np.nan, np.nan)); continue
        keep = lambda y: (lo > op + y * A) if d == 1 else (hi < op + y * A)
        R.append((i, g.sg[i], d, abs(gap), va, out, keep(r[1] if d == 1 else r[0]), keep(r[4]), keep(-d * .25), g.P[i, 1, z, 1, 2, 1, 0] - g.cost, (g.P[i, 1, z, 1, 2, 1, 0] - g.Q[i, 1, z, 1, 2, 1, 0]) / 2))
    T = pd.DataFrame(R, columns="i sg d gap va out nova nopc nohalf net edge".split()); B = T[T.net.notna()].copy(); f = lambda x: f"{x.mean():+.1f}（{tt(x):.2f}、{len(x)}）" if len(x) > 2 else f"—（{len(x)}）"
    B["q"] = pd.cut(B.gap, [0, .1, .2, .35, .55, 9], labels=["<0.10", "0.10～0.20", "0.20～0.35", "0.35～0.55", ">0.55"])
    L += ["", f"## {sym}：順跳空方向突破 IB30，照跳空大小（ADR 倍數）分組；括號＝t、筆數", "| 跳空 | 全部 | 開在前日範圍外 | 沒開在前日範圍外 | 範圍外＋沒收回價值區（登記版） | 範圍內＋沒回補跳空 |", "|---|---:|---:|---:|---:|---:|"]
    for q, b in B.groupby("q", observed=True): L.append(f"| {q} | {f(b.net)} | {f(b.net[b.out])} | {f(b.net[~b.out])} | {f(b.net[b.out & (b.nova==1)])} | {f(b.net[~b.out & (b.nopc==1)])} |")
    L.append(f"| 合計 | {f(B.net)} | {f(B.net[B.out])} | {f(B.net[~B.out])} | {f(B.net[B.out & (B.nova==1)])} | {f(B.net[~B.out & (B.nopc==1)])} |")
    reg = B[(B.out & (B.nova == 1)) | (~B.out & (B.nopc == 1))]; n0 = int((B.out & (B.nova == 1)).sum())
    L += ["", f"只按跳空大小挑日子（不看前日高低和價值區；要求突破前沒有 5 分K 收回跳空的 ADR 0.25 倍以上），取最大的 N 天：", "| 規則 | 筆數 | 每筆淨點（t） | 方向優勢（t） |", "|---|---:|---:|---:|", f"| 登記版 | {n0} | {f(B.net[B.out & (B.nova==1)])} | {f(B.edge[B.out & (B.nova==1)])} |"]
    for nm, m in (("沒回補跳空", B.nopc == 1), ("沒往回走 0.25 ADR", B.nohalf == 1), ("不加條件", B.net.notna())):
        for k in (n0, n0 * 3 // 2, n0 * 2):
            b = B[m].nlargest(k, "gap"); L.append(f"| 跳空最大＋{nm}，前 {k} 筆（跳空 ≥ {b.gap.min():.2f} ADR；和登記版同日 {(b.out & (b.nova==1)).sum()}） | {len(b)} | {f(b.net)} | {f(b.edge)} |")
    # 迴歸：在所有順跳空突破裡，範圍外、跳空大小、沒收回 哪個有用
    X = pd.DataFrame({"範圍外": B.out.astype(float), "跳空": B.gap.clip(upper=1), "沒回補跳空": B.nopc.astype(float)}); m = sm.OLS(B.net, sm.add_constant(X)).fit(cov_type="HC1"); L += ["", f"迴歸（{len(B)} 筆，淨點＝）：" + "、".join(f"{k} {m.params[k]:+.1f}（t {m.tvalues[k]:.2f}）" for k in m.params.index)]
    X = pd.DataFrame({"範圍外且沒收回": (B.out & (B.nova == 1)).astype(float), "跳空": B.gap.clip(upper=1), "沒回補跳空": B.nopc.astype(float)}); m = sm.OLS(B.net, sm.add_constant(X)).fit(cov_type="HC1"); L += [f"迴歸二：" + "、".join(f"{k} {m.params[k]:+.1f}（t {m.tvalues[k]:.2f}）" for k in m.params.index)]
    # 配對：每筆登記版，找跳空最像、但沒開在範圍外（且沒回補跳空）的日子
    a, c = B[B.out & (B.nova == 1)], B[~B.out & (B.nopc == 1)]
    for cap in (.05, .1):
        dif = []
        for t in a.itertuples():
            w = c[(abs(c.gap - t.gap) <= cap)]
            if len(w) >= 3: dif.append((t.net, w.net.mean(), t.gap))
        dif = np.array(dif); L.append(f"配對（跳空差 ≤ {cap} ADR、至少 3 個對照）：{len(dif)}／{len(a)} 筆配得到（平均跳空 {dif[:,2].mean():.2f}），登記版 {dif[:,0].mean():+.1f}、對照 {dif[:,1].mean():+.1f}、差 {np.mean(dif[:,0]-dif[:,1]):+.1f}（t {tt(dif[:,0]-dif[:,1]):.2f}）；配不到的 {len(a)-len(dif)} 筆 {a.net[~np.isin(a.gap, dif[:,2])].mean():+.1f}")
    # gap 對調的假價位和真的重疊多少
    import a1_family as F; F.N = 300; PM = F.mkperm(g, D3, "gap"); ov, new, na, same = [], [], [], 0
    real_i = set(B.i[B.out & (B.nova == 1)]); pos = {}
    for r in range(1, 301):
        s_net, o_net = [], []
        for i, j in zip(D3, PM[r]):
            d, lim = pick(g.rel[j], 2)
            if d == 0 or not valid(d, lim, g.op[i], g.adr[i], g.E[i], g.X[i], 1, True): continue
            (s_net if i in real_i else o_net).append(g.P[i, 1, 0 if d == 1 else 1, 1, 2, 1, 0] - g.cost)
        ov.append(len(s_net) / (len(s_net) + len(o_net))); new.append(np.mean(s_net)); na.append(np.mean(o_net))
    L.append(f"跳空相近的假價位：平均 {np.mean(ov)*100:.0f}% 的假訊號其實就是真訊號日（每筆 {np.mean(new):+.1f}），其餘不是真訊號的日子每筆 {np.mean(na):+.1f}")
md("out_a2.md", L)
