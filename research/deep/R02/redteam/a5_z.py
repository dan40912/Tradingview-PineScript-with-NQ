"""攻擊 1e：扣掉假價位自己的平均再比（每一種規則先算「真 − 假平均」÷ 假的標準差，再修正挑選）。
這樣「跳空相近對調」就只問一件事：在跳空一樣大的日子裡，前日範圍／價值區的位置還有沒有用。"""
from rt2 import *
import a1_family as F
N = F.N = int(os.environ.get("N", 2000)); L = ["# 攻擊 1e 標準化後再修正挑選（每筆淨點；1,536 種、至少 60 筆；S1～S3；對調 2,000 次）", "| 商品 | 假價位 | 登記版：真 − 假平均 | 登記版 z | 不修正 p | 修正 1,536 種挑選後 p | 全家族平均 z 的 p | 訊號日順方向跳空（ADR）真／假 |", "|---|---|---:|---:|---:|---:|---:|---|"]
for sym in ("NQ", "ES"):
    g = setup(sym); days = np.where(g.ok & (g.sg < 3))[0]; h = int(np.ravel_multi_index((2, 0, 1, 1, 2, 1, 0), (4, 2, 3, 4, 4, 2, 2)))
    for mode, lab in (("full", "原版"), ("gap", "跳空相近")):
        PM = F.mkperm(g, days, mode); M = np.concatenate([(lambda S: np.where(S[..., 0] < 60, np.nan, S[..., 1] / np.maximum(S[..., 0], 1)).reshape(len(S), -1))(F.perm(PM[q:q+50], days, g.sg, g.op, g.adr, g.rel, g.E, g.X, g.P, g.Q)[0]) for q in range(0, N + 1, 50)])
        ok = np.isfinite(M).mean(0) > .95; Zs = (M - np.nanmean(M[1:], 0)) / np.nanstd(M[1:], 0); Zs = np.where(ok, Zs, np.nan); mx = np.nanmax(Zs, 1); av = np.nanmean(Zs, 1); p = lambda v, x: (1 + (v[1:] >= x).sum()) / (N + 1)
        gp = []
        for r in (0, *range(1, 41)):
            z = [(-g.rel[i, 4]) * pick(g.rel[j], 2)[0] for i, j in zip(days, PM[r]) if pick(g.rel[j], 2)[0] != 0 and valid(*pick(g.rel[j], 2), g.op[i], g.adr[i], g.E[i], g.X[i], 1, True)]; gp.append(np.mean(z))
        L.append(f"| {sym} | {lab} | {M[0,h]-np.nanmean(M[1:,h]):+.1f} | {Zs[0,h]:.2f} | {p(np.nan_to_num(Zs[:,h],nan=-9), Zs[0,h]):.3f} | {p(mx, Zs[0,h]):.3f} | {p(av, av[0]):.3f} | {gp[0]:+.2f}／{np.mean(gp[1:]):+.2f} |")
        L.append(f"| | （真的最高 z {mx[0]:.2f}，p {p(mx, mx[0]):.3f}；可比較的規則 {ok.sum()} 種） | | | | | | |")
md("out_a5.md", L)
