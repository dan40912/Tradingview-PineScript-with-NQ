"""攻擊 1f：各段的整個家族；舊分支（A1）說它在 2025 下半年不行，對得起來嗎；S4 在「沒有優勢」時有多常見。"""
from rt2 import *
L = ["# 攻擊 1f 各段整個家族（IB30；停損 4 × 倍數 4 × 保本 2 × 出場 2＝64 種的平均淨點；括號＝為正的比例、筆數）", "| 商品 | 規則 | S1 | S2（2025 下半年） | S3 | S4 |", "|---|---|---:|---:|---:|---:|"]
def trades(g, l, ret):
    R = []
    for i in np.where(g.ok)[0]:
        d, lim = pick(g.rel[i], l)
        if d and valid(d, lim, g.op[i], g.adr[i], g.E[i], g.X[i], 1, ret): R.append((g.sg[i], i, d))
    return np.array(R)
G = {s: setup(s) for s in ("NQ", "ES")}
for sym, g in G.items():
    for nm, l, ret in (("登記版：前日範圍外＋沒收回", 2, True), ("只要開在價值區外（最像 A1 的「遠離價值區」）", 0, False), ("只看跳空方向", 3, False)):
        R = trades(g, l, ret); c = []
        for s in range(4):
            q = R[R[:, 0] == s]; P = np.array([g.P[i, 1, 0 if d == 1 else 1] for _, i, d in q]).reshape(len(q), -1) - g.cost; m = P.mean(0); c.append(f"{m.mean():+.1f}（{(m>0).mean()*100:.0f}%、{len(q)}）")
        L.append(f"| {sym} | {nm} | " + " | ".join(c) + " |")
g = G["NQ"]; T = real(g); b = T[T.seg == "S4"]; days = np.where(g.ok & (g.sg == 3))[0]; x = np.array([trade(g.O[i], g.H[i], g.L[i], g.C[i], e, d, 80., 160., True, 1109)[0] - 2.4 for i in days for e in range(965, 1066, 5) for d in (1, -1) if np.isfinite(g.O[i, e])]); obs = (b.p - 2.4).mean()
rg = np.random.default_rng(2); m = rg.choice(x, (200000, 8)).mean(1); x2 = np.array([[trade(g.O[i], g.H[i], g.L[i], g.C[i], e, d, 80., 160., True, 1109)[0] - 2.4 for d in (1, -1)] for i, e in zip(b.i, b.e)]); s = np.array(np.meshgrid(*[[0, 1]] * 8)).T.reshape(-1, 8); mm = x2[np.arange(8), s].mean(1)
L += ["", f"- S4 裡隨便一天、隨便時間、隨便方向、停損 80 點：每筆 {x.mean():+.1f}，抽 8 筆平均 ≤ {obs:.1f} 的機率 {(m<=obs).mean()*100:.1f}%", f"- 同樣 8 個進場時間、方向改成丟銅板（256 種組合全部算）：平均 {mm.mean():+.1f}，≤ {obs:.1f} 的有 {(mm<=obs+1e-9).mean()*100:.1f}%"]
md("out_a6.md", L)
