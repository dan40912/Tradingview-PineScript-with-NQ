"""攻擊 2c：T3 的通過是不是只在 55／145 這組出場成立？換出場重做真假比較。"""
from rt import *
from numba import njit, prange
N = int(os.environ.get("N", 1000))
g, e = D.load("NQ"), D.load("ES")
ei = {d: i for i, d in enumerate(e.dates)}; J = np.array([ei.get(d, -1) for d in g.dates])
def norm(q):
    lv = D.levels(q); first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in q.O[:, :60]])
    ref = np.column_stack([np.repeat(q.O[:, [D.RTH]], 5, 1), first, first]); return lv, ref, (lv - ref) / q.adr[:, None]
lv, ref, d = norm(g); elv, eref, ed = norm(e); elv, eref, ed, eadr = elv[J], eref[J], ed[J], e.adr[J]
ok = g.trad & (J >= 0) & np.isfinite(d).all(1) & np.isfinite(ed).all(1) & np.isin(g.seg, IN); days = np.where(ok)[0]
Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
EX = [(55, 145, 0), (40, 145, 0), (70, 145, 0), (100, 145, 0), (145, 145, 0), (55, 100, 0), (55, 55, 0), (100, 100, 0), (145, 55, 0), (55, 250, 0), (.2, .5, 1), (.3, .3, 1), (.5, .5, 1), (1e9, 1e9, 0)]
E = np.array(EX, float); HS = np.array([15, 30, 60, 120, 180])
@njit(parallel=True, cache=True)
def run(P, days, O, H, L, C, Cf, vw, eH, eL, eC, ref, d, adr, eref, ed, eadr, lv, elv, E, HS):
    out = np.zeros((P.shape[0], len(E) + len(HS), 2))
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            if r == 0: a, b = lv[i], elv[i]
            else: a = np.round((ref[i] + d[j] * adr[i]) * 4) / 4; b = np.round((eref[i] + ed[j] * eadr[i]) * 4) / 4
            es, di = D.day_events(O[i], H[i], L[i], C[i], vw[i], a, O[i, 930], adr[i] / 255.2, eH[i], eL[i], eC[i], b, True)
            for k in range(6):
                if es[k] < 0: continue
                end = 539 if k >= 4 else 1109
                for m in range(len(E)):
                    z = adr[i] if E[m, 2] == 1 else 1.0
                    p = D.sim(O[i], H[i], L[i], C[i], es[k], di[k], E[m, 0] * z, E[m, 1] * z, end)[0]
                    q = D.sim(O[i], H[i], L[i], C[i], es[k], -di[k], E[m, 0] * z, E[m, 1] * z, end)[0]
                    out[r, m, 0] += 1; out[r, m, 1] += (p - q) / 2
                for h in range(len(HS)):
                    out[r, len(E) + h, 0] += 1; out[r, len(E) + h, 1] += di[k] * (Cf[i, es[k] + HS[h] - 1] - O[i, es[k]]) / adr[i] * 100
    return out
rng = np.random.default_rng(9); P = np.tile(days, (N + 1, 1))
for s in IN:
    w = np.where(g.seg[days] == s)[0]
    for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
o = run(P, days, g.O, g.H, g.L, g.C, Cf, g.vwap, e.H[J], e.L[J], e.C[J], ref, d, g.adr, eref, ed, eadr, lv, elv, E, HS)
x = o[..., 1] / o[..., 0]
nm = [("抱到時間出場" if a > 1e8 else f"{a:g}／{b:g}" + ("×ADR" if c else "")) for a, b, c in EX] + [f"固定 {h} 分鐘（%ADR）" for h in HS]
L = ["# 攻擊 2c 換出場方式後，真價位還贏假價位嗎（方向優勢＝（本方向−反方向）÷2，S1～S3）", f"假價位對調 {N} 次", "| 出場（止盈／止損） | 真 | 假（5%～95%） | 差 | p |", "|---|---:|---|---:|---:|"]
for m, n_ in enumerate(nm):
    f = x[1:, m]; L.append(f"| {n_} | {x[0, m]:+.1f} | {f.mean():+.1f}（{np.quantile(f,.05):+.1f}～{np.quantile(f,.95):+.1f}） | {x[0,m]-f.mean():+.1f} | {(1+(f>=x[0,m]).sum())/(N+1):.3f} |")
md("out_a2_exit.md", L)
