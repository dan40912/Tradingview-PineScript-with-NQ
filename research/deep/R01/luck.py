"""用 T7 的 1,000 組假價位，估計「從 76 個組合挑最好 6 個」光靠運氣能有多漂亮（事後計算，只作說明）。"""
import os, numpy as np
o = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t7_raw.npy")).sum(2)
for col, lab in ((2, "依方向優勢挑"), (1, "依淨損益挑")):
    net, edge, n = [], [], []
    for x in o:
        s = x[:, 2] if col == 2 else x[:, 1] - 2.4 * x[:, 0]
        t = np.argsort(-np.where(x[:, 0] >= 30, s, -1e9))[:6]; c = x[t, 0].sum()
        net.append(x[t, 1].sum() / c - 2.4); edge.append(x[t, 2].sum() / c); n.append(c)
    net, edge, n = map(np.array, (net, edge, n))
    print(f"{lab}：真價位 {n[0]:.0f} 筆、每筆淨 {net[0]:+.1f} 點、方向 {edge[0]:+.1f}｜假價位 平均 {n[1:].mean():.0f} 筆、每筆淨 {net[1:].mean():+.1f}（5%～95%：{np.quantile(net[1:],.05):+.1f}～{np.quantile(net[1:],.95):+.1f}）、方向 {edge[1:].mean():+.1f}")
    print(f"  假價位最好 6 個合計淨損益（1 口 NQ）中位數 ${np.median(net[1:]*n[1:])*20:,.0f}；真價位 ${net[0]*n[0]*20:,.0f}")
