"""攻擊 1a：更大的家族（位置 4 × 沒收回 2 × IB 3 × 停損範圍 4 × 倍數 4 × 保本 2 × 出場 2＝1,536 種），真、假價位都挑最好的。
假價位：full＝同段任意對調（原版）；gap＝只在「帶正負號的跳空大小」相近的日子間對調（每段分 8 組）。"""
from rt2 import *
N = int(os.environ.get("N", 1000)); MINN = 60
@njit(parallel=True, cache=True)
def perm(PM, days, seg, op, adr, rel, E, X, P, Q):
    R = PM.shape[0]; S = np.zeros((R, 4, 2, 3, 4, 4, 2, 2, 4)); C3 = np.zeros((R, 4, 2, 3, 4, 4, 2, 2, 3))      # 筆數、Σ淨、Σ淨²、Σ方向優勢；三段的 Σ淨
    for r in prange(R):
        for x in range(len(days)):
            i, j = days[x], PM[r, x]
            for l in range(4):
                d, lim = pick(rel[j], l)
                if d == 0: continue
                z = 0 if d == 1 else 1
                for a in range(3):
                    for ret in range(2):
                        if not valid(d, lim, op[i], adr[i], E[i], X[i], a, ret == 0): continue
                        for u in range(4):
                            for v in range(4):
                                for b in range(2):
                                    for t in range(2):
                                        p, q = P[i, a, z, u, v, b, t], Q[i, a, z, u, v, b, t]; o = S[r, l, ret, a, u, v, b, t]
                                        o[0] += 1; o[1] += p; o[2] += p * p; o[3] += (p - q) / 2; C3[r, l, ret, a, u, v, b, t, seg[i]] += p
    return S, C3
def mkperm(g, days, mode, seed=5):
    rng = np.random.default_rng(seed); PM = np.tile(days, (N + 1, 1)); gap = -g.rel[days, 4]
    for s in range(3):
        w = np.where(g.sg[days] == s)[0]; nb = 1 if mode == "full" else 8
        for c in np.array_split(w[np.argsort(gap[w])], nb):
            for r in range(1, N + 1): PM[r, c] = rng.permutation(days[c])
    return PM
if __name__ == "__main__":
    L = [f"# 攻擊 1a 更大的家族（1,536 種；每種至少 {MINN} 筆才算；S1～S3；對調 {N:,} 次）"]
    for sym in ("NQ", "ES"):
        g = setup(sym); days = np.where(g.ok & (g.sg < 3))[0]
        for mode, lab in (("full", "原版假價位（同段任意對調）"), ("gap", "只和跳空方向、大小相近的日子對調（每段 8 組）")):
            PM = mkperm(g, days, mode); T = np.zeros((N + 1, 4, 2, 3, 4, 4, 2, 2)); M = T.copy(); F = T.copy(); CB = T.copy()
            for q in range(0, N + 1, 50):
                S, C3 = perm(PM[q:q+50], days, g.sg, g.op, g.adr, g.rel, g.E, g.X, g.P, g.Q); n = np.maximum(S[..., 0], 1); m = S[..., 1] / n - g.cost
                sd = np.sqrt(np.maximum(S[..., 2] / n - (S[..., 1] / n)**2, 1e-9)); bad = S[..., 0] < MINN
                T[q:q+50] = np.where(bad, -9, m / sd * np.sqrt(n)); M[q:q+50] = np.where(bad, -999, m); F[q:q+50] = np.where(bad, -999, S[..., 3] / n); CB[q:q+50] = S[..., 0]
            f = lambda A: A.reshape(N + 1, -1); pv = lambda v, x: (1 + (v[1:] >= x).sum()) / (N + 1); h = (2, 0, 1, 1, 2, 1, 0)
            L += ["", f"## {sym}｜{lab}", "| 比什麼 | 真：登記的那一種 | 假的同一種（95%） | p（不修正） | 假的挑最好：平均（95%） | 登記那種 vs 假的最好 p | 真的最好 | 真最好 vs 假最好 p |", "|---|---:|---|---:|---|---:|---:|---:|"]
            for nm, A in (("t 值", T), ("每筆淨點", M), ("方向優勢", F)):
                x = A[(0,) + h]; s = A[(slice(1, None),) + h]; s = s[s > -9]; mx = f(A).max(1); L.append(f"| {nm} | {x:+.2f} | {s.mean():+.2f}（{np.quantile(s,.95):+.2f}） | {(1+(A[(slice(1,None),)+h]>=x).sum())/(N+1):.3f} | {mx[1:].mean():+.2f}（{np.quantile(mx[1:],.95):+.2f}） | {pv(mx, x):.3f} | {mx[0]:+.2f} | {pv(mx, mx[0]):.3f} |")
            r = f(T); k = np.argsort(-r[0])[:3]; nmz = lambda z: (lambda q: f"{LOC[q[0]]}、{'要' if q[1]==0 else '不要'}沒收回、IB{IBN[q[2]]}、停損 {SLR[q[3],0]:.0f}～{SLR[q[3],1]:.0f}、{TPM[q[4]]} 倍、{'保本' if q[5] else '不保本'}、{'12:29' if q[6]==0 else '15:49'}")(np.unravel_index(z, T.shape[1:]))
            L += ["", "真價位 t 最高的 3 種：" + "；".join(f"{nmz(z)}（t {r[0,z]:.2f}、{f(M)[0,z]:+.1f} 點）" for z in k), "", "整組平均（不挑）：", "| 位置 | 沒收回 | 筆數 | 真：平均方向優勢 | 假：平均（5%～95%） | p | 真：平均淨點 | p |", "|---|---|---:|---:|---|---:|---:|---:|"]
            for l in range(4):
                for ret in range(2):
                    a = np.where(F[:, l, ret] > -900, F[:, l, ret], np.nan).reshape(N + 1, -1); b = np.where(M[:, l, ret] > -900, M[:, l, ret], np.nan).reshape(N + 1, -1)
                    a, b = np.nanmean(a, 1), np.nanmean(b, 1); L.append(f"| {LOC[l]} | {'要' if ret==0 else '不要'} | {CB[0,l,ret,1,0,0,0,0]:.0f} | {a[0]:+.2f} | {np.nanmean(a[1:]):+.2f}（{np.nanquantile(a[1:],.05):+.2f}～{np.nanquantile(a[1:],.95):+.2f}） | {pv(a,a[0]):.3f} | {b[0]:+.2f} | {pv(b,b[0]):.3f} |")
    md("out_a1.md", L)
