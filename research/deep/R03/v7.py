"""V7 突破價位那一分鐘放量或縮量，回到區間後的 60 分鐘走勢差多少。"""
import os, sys
import numpy as np, pandas as pd
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib")); import deep as D
N = int(os.environ.get("N", 500)); INTO = np.array([1, -1, -1, 1])
@njit(parallel=True, cache=True)
def run(P, days, O, H, L, C, Cf, rv, ref, d, adr, lv):
    out = np.full((P.shape[0], len(days), 2, 4, 2), np.nan)            # 早盤/亞洲 × 價位 × (相對量, 60 分走勢)
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            for a in range(2):
                b0 = 0 if a else 930
                for t in range(4):
                    z = lv[i, t] if r == 0 else np.round((ref[i, a] + d[j, a, t] * adr[i]) * 4) / 4; sd = INTO[t]
                    s = D.sig_sweep(H[i], L[i], C[i], z, sd, a == 1)
                    if s < 0: continue
                    e = D._next(O[i], s, s + 60)
                    if e < 0: continue
                    q = -1
                    for k in range(b0, s):
                        if (L[i, k] < z if sd == 1 else H[i, k] > z): q = k; break
                    if q < 0 or not np.isfinite(rv[i, q]): continue
                    out[r, x, a, t, 0] = rv[i, q]; out[r, x, a, t, 1] = sd * (Cf[i, min(e + 59, 1439)] - O[i, e]) / adr[i] * 100
    return out
def stat(o, sel, full=False):
    hi, lo = [], []
    for a in range(2):
        v, m = o[sel, a, :, 0].ravel(), o[sel, a, :, 1].ravel(); k = np.isfinite(v) & np.isfinite(m); v, m = v[k], m[k]; h = v > np.median(v); hi.append(m[h]); lo.append(m[~h])
    return np.concatenate(hi).mean() - np.concatenate(lo).mean() if not full else (np.concatenate(hi), np.concatenate(lo), [x.mean() - y.mean() for x, y in zip(hi, lo)])
out = ["放量組 − 縮量組的 60 分鐘走勢（% ADR）", "| 商品 | 期間 | 筆數 | 放量 | 縮量 | 差 | 假價位的差：平均（5%～95%） | p | 早盤／亞洲的差 |", "|---|---|---:|---:|---:|---:|---|---:|---|"]; R = {}
for sym in ("NQ", "ES"):
    g = D.load(sym); b = D.levels(g)[:, :4]; first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in g.O[:, :60]]); ref = np.column_stack([g.O[:, 930], first]); d = (b[:, None, :] - ref[:, :, None]) / g.adr[:, None, None]
    ok = g.trad & np.isfinite(d).all((1, 2)) & (g.seg != ""); days = np.where(ok)[0]; Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); rv = g.V / pd.DataFrame(g.V).shift(1).rolling(20, min_periods=10).mean().to_numpy()
    pc = np.array([g.C[g.prev[i], 930 + g.last[g.prev[i]]] for i in days]); gap = (g.O[days, 930] - pc) / g.adr[days]; grp = np.empty(len(days), object)
    for s in set(g.seg[days]): w = np.where(g.seg[days] == s)[0]; grp[w] = [f"{s}{k}" for k in pd.qcut(pd.Series(gap[w]).rank(method="first"), 5, labels=False)]
    rng = np.random.default_rng(7); P = np.tile(days, (N + 1, 1))
    for q in sorted(set(grp)):
        w = np.where(grp == q)[0]
        for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
    o = run(P, days, g.O, g.H, g.L, g.C, Cf, rv, ref, d, g.adr, b)
    for n, ss in (("**S1～S3**", ["S1", "S2", "S3"]), ("S1", ["S1"]), ("S2", ["S2"]), ("S3", ["S3"]), ("S4", ["S4"])):
        sel = np.isin(g.seg[days], ss); h, l, e = stat(o[0], sel, True); f = np.array([stat(o[r], sel) for r in range(1, N + 1)]); t = h.mean() - l.mean(); p = (1 + (f >= t).sum()) / (N + 1); R[sym, n] = (t, p)
        out.append(f"| {sym} | {n} | {len(h)+len(l)} | {h.mean():+.2f} | {l.mean():+.2f} | {t:+.2f} | {f.mean():+.2f}（{np.quantile(f,.05):+.2f}～{np.quantile(f,.95):+.2f}） | {p:.3f} | {e[0]:+.1f}／{e[1]:+.1f} |")
a, e = R["NQ", "**S1～S3**"], R["ES", "**S1～S3**"]; out += ["", "判定：" + ("支持" if a[1] < .05 and e[0] > 0 else "放棄" if a[1] > .2 or e[0] < 0 else "不確定")]
open(os.path.join(HERE, "out_v7.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
