"""T8 回到區間內 vs 離開區間：NQ、ES 各用自己的價位，真 vs 假價位。見 02_追加登記2.md。"""
import os, sys
import numpy as np, pandas as pd
from numba import njit, prange
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import deep as D
HERE = os.path.dirname(os.path.abspath(__file__)); N = int(os.environ.get("N", 1000))
# 價位欄：VAL、VAH、前日高、前日低；回區方向：VAL 多、VAH 空、前日高 空、前日低 多
INTO = np.array([1, -1, -1, 1])
@njit(parallel=True, cache=True)
def run(P, days, O, H, L, C, Cf, ref, d, adr, lv, seg, tp, sl):
    out = np.zeros((P.shape[0], 2, 4, 2, 4, 3))             # 早盤/亞洲 × 價位 × 回區/離區 × 段 × (筆數, 60 分走勢, 方向優勢)
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            for a in range(2):
                for t in range(4):
                    z = lv[i, t] if r == 0 else np.round((ref[i, a] + d[j, a, t] * adr[i]) * 4) / 4
                    for w in range(2):
                        sd = INTO[t] if w == 0 else -INTO[t]
                        s = D.sig_sweep(H[i], L[i], C[i], z, sd, a == 1)
                        if s < 0: continue
                        s = D._next(O[i], s, s + 60)
                        if s < 0: continue
                        end = 539 if a else 1109
                        p = D.sim(O[i], H[i], L[i], C[i], s, sd, tp, sl, end)[0]; q = D.sim(O[i], H[i], L[i], C[i], s, -sd, tp, sl, end)[0]
                        o = out[r, a, t, w, seg[i]]
                        o[0] += 1; o[1] += sd * (Cf[i, s + 59] - O[i, s]) / adr[i] * 100; o[2] += (p - q) / 2
    return out
adr_nq = None; res = {}; T = []
for sym in ("NQ", "ES"):
    g = D.load(sym); b = D.levels(g)[:, [0, 1, 2, 3]]
    if sym == "NQ": adr_nq = pd.Series(g.adr, g.dates); k = 1.0
    else: k = float((pd.Series(g.adr, g.dates) / adr_nq).median())
    first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in g.O[:, :60]])
    ref = np.column_stack([g.O[:, D.RTH], first]); d = (b[:, None, :] - ref[:, :, None]) / g.adr[:, None, None]
    ok = g.trad & np.isfinite(d).all((1, 2)) & (g.seg != ""); days = np.where(ok)[0]
    seg = np.array([{"S1": 0, "S2": 1, "S3": 2, "S4": 3}.get(s, -1) for s in g.seg])
    Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); rng = np.random.default_rng(8); P = np.tile(days, (N + 1, 1))
    for s in range(4):
        w = np.where(seg[days] == s)[0]
        for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
    res[sym] = run(P, days, g.O, g.H, g.L, g.C, Cf, ref, d, g.adr, b, seg, 55 * k, 145 * k)
    print(sym, "天數", len(days), "止盈止損倍率", round(k, 3))
def m(o, c): return o[..., c].reshape(len(o), -1).sum(1) / np.maximum(o[..., 0].reshape(len(o), -1).sum(1), 1)
def row(n, x, cnt): return f"| {n} | {cnt} | {x[0]:+.2f} | {x[1:].mean():+.2f}（{np.quantile(x[1:],.05):+.2f}～{np.quantile(x[1:],.95):+.2f}） | {(1+(x[1:]>=x[0]).sum())/len(x):.3f} |"
SS = [("S1～S3", slice(0, 3)), ("S1", slice(0, 1)), ("S2", slice(1, 2)), ("S3", slice(2, 3)), ("S4", slice(3, 4))]
for c, lab in ((1, "60 分鐘走勢（ADR 的 %）"), (2, "55／145 方向優勢（點；ES 為 ES 點）")):
    T += [f"## {lab}", "| 組 | 筆數 | 真 | 假：平均（5%～95%） | p |", "|---|---:|---:|---|---:|"]
    for sym in ("NQ", "ES"):
        o = res[sym]
        for sn, ss in SS:
            q = o[:, :, :, :, ss]; T.append(row(f"**{sym} {sn} 回區−離區**", m(q[:, :, :, 0], c) - m(q[:, :, :, 1], c), int(q[0, ..., 0].sum())))
        q = o[:, :, :, :, slice(0, 3)]
        for w, wn in ((0, "回區"), (1, "離區")):
            T.append(row(f"{sym} S1～S3 只看{wn}", m(q[:, :, :, w], c), int(q[0, :, :, w, :, 0].sum())))
            for a, an in ((0, "早盤"), (1, "亞洲")): T.append(row(f"{sym} S1～S3 {an}{wn}", m(q[:, a, :, w], c), int(q[0, a, :, w, :, 0].sum())))
        T.append(row(f"{sym} S4 只看回區", m(o[:, :, :, 0, 3:4], c), int(o[0, :, :, 0, 3, 0].sum())))
    T.append("")
open(os.path.join(HERE, "out_t8.md"), "w").write("\n".join(T)); print("\n".join(T))
