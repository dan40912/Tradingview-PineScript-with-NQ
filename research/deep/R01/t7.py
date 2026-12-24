"""T7 修正挑選偏差：76 個組合的整個家族，真價位 vs 假價位。見 01_追加登記.md。"""
import os, sys
import numpy as np
from numba import njit, prange
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import deep as D
HERE = os.path.dirname(os.path.abspath(__file__))
N = int(os.environ.get("N", 1000))
LV = ["VAL", "VAH", "POC", "前日高", "前日低", "前日收", "夜盤高", "夜盤低"]
g, e = D.load("NQ"), D.load("ES")
ei = {d: i for i, d in enumerate(e.dates)}
J = np.array([ei.get(d, -1) for d in g.dates])
def lvls(q):
    n = len(q.dates); s = slice(D.RTH, D.RTH + 390); b = D.levels(q); o = np.full((n, 14), np.nan)
    for i in range(n):
        j = q.prev[i]
        if j < 0: continue
        poc = D._va(q.H[j, s], q.L[j, s], q.C[j, s], q.V[j, s], 5.0, .7, 0)[1]
        a = [b[i, 0], b[i, 1], poc, b[i, 2], b[i, 3], q.C[j, D.RTH + q.last[j]], np.nanmax(q.H[i, :D.RTH]), b[i, 4]]
        o[i] = a + a[:6]
    first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in q.O[:, :60]])
    ref = np.column_stack([np.repeat(q.O[:, [D.RTH]], 8, 1), np.repeat(first[:, None], 6, 1)])
    return o, ref, (o - ref) / q.adr[:, None]
lv, ref, d = lvls(g); elv, eref, ed = lvls(e)
elv, eref, ed, eadr = elv[J], eref[J], ed[J], e.adr[J]
ok = g.trad & (J >= 0) & np.isfinite(d).all(1) & np.isfinite(ed).all(1) & np.isin(g.seg, ["S1", "S2", "S3"])
days = np.where(ok)[0]
seg = np.array([{"S1": 0, "S2": 1, "S3": 2}.get(s, -1) for s in g.seg])
# 組合編號：早盤 8 價位×2 方向×3 過濾＝0～47；亞洲 6×2×2＝48～71；I2 多空×有無 ES＝72～75
NAME = [f"早盤{LV[a]}{'多' if b == 0 else '空'}{'' if c == 0 else '+VWAP' if c == 1 else '+ES'}" for a in range(8) for b in range(2) for c in range(3)] \
     + [f"亞洲{LV[a]}{'多' if b == 0 else '空'}{'' if c == 0 else '+ES'}" for a in range(6) for b in range(2) for c in range(2)] + ["I2多", "I2多+ES", "I2空", "I2空+ES"]
@njit(parallel=True, cache=True)
def run(P, days, O, H, L, C, vw, eO, eH, eL, eC, ref, d, adr, eref, ed, eadr, lv, elv, seg):
    out = np.zeros((P.shape[0], 76, 3, 3))
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            if r == 0: a, b = lv[i], elv[i]
            else:
                a = np.round((ref[i] + d[j] * adr[i]) * 4) / 4; b = np.round((eref[i] + ed[j] * eadr[i]) * 4) / 4
            def_n = 0
            for t in range(15):
                asia = 8 <= t < 14
                for sd in (1, -1):
                    if t < 14:
                        s = D.sig_sweep(H[i], L[i], C[i], a[t], sd, asia)
                        if s < 0: continue
                        q = D.sig_sweep(eH[i], eL[i], eC[i], b[t], sd, asia); es = 0 <= q <= s
                    else:
                        s, di = D.sig_i2(C[i], O[i, 930], a[0], a[1])
                        if s < 0 or di != sd: continue
                        es = eO[i, 930] < b[0] if sd == 1 else eO[i, 930] > b[1]
                    s = D._next(O[i], s, s + 60)
                    if s < 0 or D.shock(C[i], s) >= 250: continue
                    end = 539 if asia else 1109
                    p = D.sim(O[i], H[i], L[i], C[i], s, sd, 55.0, 145.0, end)[0]
                    q2 = D.sim(O[i], H[i], L[i], C[i], s, -sd, 55.0, 145.0, end)[0]
                    k = 0 if sd == 1 else 1
                    if t < 8:
                        ids = (t * 6 + k * 3, t * 6 + k * 3 + 1 if (O[i, s] > vw[i, s] if sd == 1 else O[i, s] < vw[i, s]) else -1, t * 6 + k * 3 + 2 if es else -1)
                    elif t < 14:
                        z = 48 + (t - 8) * 4 + k * 2; ids = (z, z + 1 if es else -1, -1)
                    else:
                        z = 72 + k * 2; ids = (z, z + 1 if es else -1, -1)
                    for m in ids:
                        if m >= 0:
                            out[r, m, seg[i], 0] += 1; out[r, m, seg[i], 1] += p; out[r, m, seg[i], 2] += (p - q2) / 2
    return out
rng = np.random.default_rng(7)
P = np.tile(days, (N + 1, 1))
for s in range(3):
    w = np.where(seg[days] == s)[0]
    for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
o = run(P, days, g.O, g.H, g.L, g.C, g.vwap, e.O[J], e.H[J], e.L[J], e.C[J], ref, d, g.adr, eref, ed, eadr, lv, elv, seg)
np.save(os.path.join(HERE, "t7_raw.npy"), o.astype(np.float32))
def pv(x): return (1 + (x[1:] >= x[0]).sum()) / len(x)
def line(n, x, extra=""): return f"| {n} | {x[0]:+.2f} | {x[1:].mean():+.2f}（{np.quantile(x[1:],.05):+.2f}～{np.quantile(x[1:],.95):+.2f}） | {pv(x):.3f} | {extra} |"
tot = o.sum(2)
out = [f"天數 {len(days)}、對調 {N} 次。單位：每筆方向優勢（點）", "| 判斷 | 真價位 | 假價位平均（5%～95%） | p | 備註 |", "|---|---:|---|---:|---|"]
out.append(line("A 全部 76 個", tot[..., 2].sum(1) / tot[..., 0].sum(1), f"{tot[0,:,0].sum():.0f} 筆"))
base = [m for m in range(76) if "+" not in NAME[m]]
out.append(line("A′ 只看沒有過濾的 30 個", tot[:, base, 2].sum(1) / tot[:, base, 0].sum(1), f"{tot[0,base,0].sum():.0f} 筆"))
for s, n in ((slice(0, 2), "S1+S2"), (slice(2, 3), "S3")):
    q = o[:, :, s].sum(2); out.append(line(f"A {n}", q[..., 2].sum(1) / q[..., 0].sum(1)))
def pick(sel, ev, mn):
    r = np.zeros(N + 1); names = None
    for i in range(N + 1):
        sc = np.where(sel[i, :, 0] >= mn, sel[i, :, 2], -1e9); t = np.argsort(-sc)[:6]
        r[i] = ev[i, t, 2].sum() / max(ev[i, t, 0].sum(), 1)
        if i == 0: names = t
    return r, names
b, nb = pick(tot, tot, 30); out.append(line("B 各自挑最好 6 個", b, "、".join(NAME[m] for m in nb)))
c, nc = pick(o[:, :, 0], o[:, :, 1:].sum(2), 15); out.append(line("C S1 挑、S2＋S3 考", c, "、".join(NAME[m] for m in nc)))
out += ["", "| 組合（真價位） | 筆數 | 方向優勢 | 假價位平均 | p | 每筆淨點 |", "|---|---:|---:|---:|---:|---:|"]
for m in np.argsort(-tot[0, :, 2] / np.maximum(tot[0, :, 0], 1)):
    x = tot[:, m, 2] / np.maximum(tot[:, m, 0], 1)
    out.append(f"| {NAME[m]} | {tot[0,m,0]:.0f} | {x[0]:+.1f} | {x[1:].mean():+.1f} | {pv(x):.3f} | {tot[0,m,1]/max(tot[0,m,0],1)-2.4:+.1f} |")
open(os.path.join(HERE, "out_t7.md"), "w").write("\n".join(out)); print("\n".join(out))
