"""V8 45 種簡單口數規則，新標準（實質出局、平均最後損益）。世界與帳戶規則同 U2。"""
import os, sys
import numpy as np, pandas as pd
from numba import njit, prange
from scipy.optimize import brentq
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "R02")); from common import D, every, run, six
GOAL, CUSH, T = 9000.0, 6000.0, 250
g = D.load("NQ"); ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); r = run(g, ev); p0 = r[:, 0]
def tilt(m):
    f = lambda a: (lambda w: w / w.sum())(np.exp(a * p0 / 100)); a = brentq(lambda a: (f(a) * p0).sum() - 2.4 - m, -10, 10); return np.cumsum(f(a))
@njit(cache=True)
def qty(base, dm, tm, e, dd):
    u = dd / 6000.0; q = float(base)
    if dm == 1: q *= .25 if u > 2/3 else .5 if u > 1/3 else 1.0
    if dm == 2: q *= max(1 - u, 0.0)
    if tm == 1: q *= .25 if e >= 7000 else .5 if e >= 4500 else 1.0
    if tm == 2: q *= .5 if e >= 6000 else 1.0
    return max(1.0, np.floor(q + .5))
@njit(parallel=True, cache=True)
def mc(base, dm, tm, P, U, A, cp, n, seed):
    st = np.zeros((n, 5))                                    # 過關, 出局, 實質出局, 最後損益, 筆數
    for r in prange(n):
        np.random.seed(seed + r); e = pk = 0.0; deep = 0.0; s = 0; t = 0
        while t < T:
            q = qty(base, dm, tm, e, pk - e); k = min(np.searchsorted(cp, np.random.random()), len(cp) - 1); t += 1
            lo = e - A[k] * 2 * q; deep = max(deep, pk - lo)
            if lo <= pk - CUSH: s = 2; e = pk - CUSH; break
            pk = max(pk, e + 2 * q * U[k]); e += q * (2 * P[k] - 4.8); pk = max(pk, e); deep = max(deep, pk - e)
            if e >= GOAL: s = 1; break
            if e <= pk - CUSH: s = 2; break
        st[r, 0] = s == 1; st[r, 1] = s == 2; st[r, 2] = deep >= 5000; st[r, 3] = e; st[r, 4] = t
    return st
W4 = {"−2.4": -2.4, "+3": 3.0, "+7": 7.0, "+15": 15.0}; CP = {k: tilt(v) for k, v in W4.items()}; n = int(os.environ.get("N", 20000)); DM, TM = ["不縮", "現行縮法", "線性縮"], ["目標不縮", "4,500 後減半、7,000 後再減半", "6,000 後減半"]
R = {(b, d, t): {k: mc(b, d, t, p0, r[:, 2], r[:, 3], CP[k], n, 1000 * i).mean(0) for i, k in enumerate(W4)} for b in (2, 3, 4, 5, 6) for d in range(3) for t in range(3)}
cur = (4, 1, 0); nm = lambda k: f"{k[0]} 口、{DM[k[1]]}、{TM[k[2]]}"; good = []
def ok(k): z, c = R[k], R[cur]; return z["+7"][0] - c["+7"][0] > .05 and z["−2.4"][2] - c["−2.4"][2] <= .05 and c["−2.4"][3] - z["−2.4"][3] <= 100 and z["+15"][0] >= c["+15"][0] - .02
out = [f"每格＝過關％／實質出局％／平均最後損益；{n:,} 次模擬，最多 {T} 筆", "| 規則 | " + " | ".join(W4) + " | +7 平均筆數 | 可用？ |", "|---|" + "---:|" * 5 + "---|"]
good = sorted([k for k in R if ok(k)], key=lambda k: -R[k]["+7"][0]); show = [cur] + good[:8] + [k for k in sorted(R, key=lambda k: -R[k]["+7"][0])[:8] if k not in good and k != cur]
for k in show: out.append(f"| {'**現行** ' if k == cur else ''}{nm(k)} | " + " | ".join(f"{100*v[0]:.0f}／{100*v[2]:.0f}／{v[3]:+,.0f}" for v in R[k].values()) + f" | {R[k]['+7'][4]:.0f} | {'可用' if ok(k) else '—'} |")
out += ["", f"45 種裡可用 {len(good)} 種"]
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].sort_values(["i", "slot"]).reset_index(drop=True); q = run(g, sx); vol = np.clip(np.nan_to_num(sx.adr.to_numpy() / 255.2, nan=1), 1, 3); alld = [i for i in range(len(g.dates)) if g.trad[i] and g.seg[i] in ("S1", "S2", "S3") and np.isfinite(g.adr[i])]
idx = {i: a for a, i in enumerate(alld)}; st, en = np.zeros(len(alld), int), np.zeros(len(alld), int)
for a, i in enumerate(alld): w = np.where(sx.i == i)[0]; st[a], en[a] = (w[0], w[-1] + 1) if len(w) else (0, 0)
@njit(parallel=True, cache=True)
def boot(base, dm, tm, uv, sh, P, U, A, vol, st, en, n, seed):
    out = np.zeros((n, 4)); nd = len(st)
    for r in prange(n):
        np.random.seed(seed + r); e = pk = deep = 0.0; t = 0; s = 0
        while t < T and s == 0:
            j = np.random.randint(0, nd - 20)
            for a in range(j, j + 20):
                d0 = e
                for k in range(st[a], en[a]):
                    if t >= T or e - d0 <= -3000: break
                    m = qty(base, dm, tm, e, pk - e); t += 1
                    if uv: m = max(1.0, np.floor(m / vol[k] + .5))
                    lo = e - A[k] * 2 * m; deep = max(deep, pk - lo)
                    if lo <= pk - CUSH: s = 2; e = pk - CUSH; break
                    pk = max(pk, e + 2 * m * U[k]); e += max(m * (2 * (P[k] + sh) - 4.8), -3000 - (e - d0)); pk = max(pk, e); deep = max(deep, pk - e)
                    if e >= GOAL: s = 1; break
                    if e <= pk - CUSH: s = 2; break
                if s or t >= T: break
        out[r, 0] = s == 1; out[r, 1] = deep >= 5000; out[r, 2] = e; out[r, 3] = t
    return out
mean = q[:, 0].mean() - 2.4; out += ["", "六點真實日順序重抽（20 天一塊、滿 250 筆、10,000 次）；過關％／實質出局％／平均最後損益", "| 規則 | 除以波動倍數 | 沒有優勢 | 剩一半 | 歷史 |", "|---|---|---:|---:|---:|"]; Q = {}
for k in [cur] + good[:1]:
    for uv in (True, False):
        c = []
        for m in (-2.4, mean / 2, mean): z = boot(*k, uv, m - mean, q[:, 0], q[:, 2], q[:, 3], vol, st, en, 10000, 5).mean(0); c.append(z)
        Q[k, uv] = c; out.append(f"| {'**現行** ' if k == cur else ''}{nm(k)} | {'是' if uv else '否'} | " + " | ".join(f"{100*z[0]:.0f}／{100*z[1]:.0f}／{z[2]:+,.0f}" for z in c) + " |")
if good: b = good[0]; out += ["", f"判定：挑中「{nm(b)}」；真實日順序（剩一半）過關率 {'兩種都' if all(Q[b, u][1][0] > Q[cur, u][1][0] for u in (True, False)) else '沒有兩種都'}高於現行 → {'可用' if all(Q[b, u][1][0] > Q[cur, u][1][0] for u in (True, False)) else '不可用'}"]
else: out += ["", "判定：不可用（沒有一種符合）"]
open(os.path.join(HERE, "out_v8.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
