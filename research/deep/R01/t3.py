"""T3 假價位：把價位到參考價的距離（ADR 倍數）在同一段期間的日子之間對調，重跑同一套規則。"""
import os, sys
import numpy as np, pandas as pd
from numba import njit, prange
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import deep as D
HERE = os.path.dirname(os.path.abspath(__file__))
N = int(os.environ.get("N", 1000))
g, e = D.load("NQ"), D.load("ES")
ei = {d: i for i, d in enumerate(e.dates)}
J = np.array([ei.get(d, -1) for d in g.dates])
def norm(q):
    lv = D.levels(q)
    first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in q.O[:, :60]])
    ref = np.column_stack([np.repeat(q.O[:, [D.RTH]], 5, 1), first, first])
    return lv, ref, (lv - ref) / q.adr[:, None]
lv, ref, d = norm(g)
elv, eref, ed = norm(e)
elv, eref, ed, eadr = elv[J], eref[J], ed[J], e.adr[J]
ok = g.trad & (J >= 0) & np.isfinite(d).all(1) & np.isfinite(ed).all(1) & np.isin(g.seg, ["S1", "S2", "S3"])
days = np.where(ok)[0]
eH, eL, eC = e.H[J], e.L[J], e.C[J]
seg = np.array([{"S1": 0, "S2": 0, "S3": 1}.get(s, -1) for s in g.seg])
@njit(parallel=True, cache=True)
def run(P, days, O, H, L, C, vw, eH, eL, eC, ref, d, adr, eref, ed, eadr, lv, elv, seg):
    R = P.shape[0]
    out = np.zeros((R, 6, 2, 3))                       # 點 × (S1+S2, S3) × (筆數, 損益, 方向優勢)
    for r in prange(R):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            if r == 0:
                a, b = lv[i], elv[i]                    # 第 0 組＝真價位
            else:
                a = np.round((ref[i] + d[j] * adr[i]) * 4) / 4
                b = np.round((eref[i] + ed[j] * eadr[i]) * 4) / 4
            es, di = D.day_events(O[i], H[i], L[i], C[i], vw[i], a, O[i, 930], adr[i] / 255.2, eH[i], eL[i], eC[i], b, True)
            for k in range(6):
                if es[k] < 0:
                    continue
                end = 539 if k >= 4 else 1109
                p = D.sim(O[i], H[i], L[i], C[i], es[k], di[k], 55.0, 145.0, end)[0]
                q = D.sim(O[i], H[i], L[i], C[i], es[k], -di[k], 55.0, 145.0, end)[0]
                out[r, k, seg[i], 0] += 1
                out[r, k, seg[i], 1] += p
                out[r, k, seg[i], 2] += (p - q) / 2
    return out
rng = np.random.default_rng(20261224)
P = np.tile(days, (N + 1, 1))
for s in ["S1", "S2", "S3"]:
    w = np.where(g.seg[days] == s)[0]
    for r in range(1, N + 1):
        P[r, w] = rng.permutation(days[w])
o = run(P, days, g.O, g.H, g.L, g.C, g.vwap, eH, eL, eC, ref, d, g.adr, eref, ed, eadr, lv, elv, seg)
np.save(os.path.join(HERE, "t3_raw.npy"), o)
print("天數", len(days), "真價位筆數", int(o[0, :, :, 0].sum()))
T = ["| 組 | 期間 | 真：筆數 | 假：筆數 | 真：每筆淨點 | 假：平均（5%～95%） | p | 真：方向優勢 | 假：平均（5%～95%） | p |", "|---|---|---:|---:|---:|---|---:|---:|---|---:|"]
for nm, ks in [("**六點合併**", range(6)), ("早盤四點", range(4)), ("亞洲兩點", (4, 5))] + [(k, (n,)) for n, k in enumerate(D.KINDS)]:
    for pn, ss in [("S1-S3", (0, 1)), ("S1+S2", (0,)), ("S3", (1,))]:
        q = o[:, list(ks)][:, :, list(ss)].sum((1, 2))
        c = [f"| {nm} | {pn} | {q[0,0]:.0f} | {q[1:,0].mean():.0f} "]
        for col, cost in ((1, 2.4), (2, 0)):
            m = q[:, col] / np.maximum(q[:, 0], 1) - cost
            f = m[1:]
            c.append(f"| {m[0]:+.1f} | {f.mean():+.1f}（{np.quantile(f,.05):+.1f}～{np.quantile(f,.95):+.1f}） | {(1+(f>=m[0]).sum())/(len(f)+1):.3f} ")
        T.append("".join(c) + "|")
open(os.path.join(HERE, "out_t3.md"), "w").write("\n".join(T))
print("\n".join(T))
