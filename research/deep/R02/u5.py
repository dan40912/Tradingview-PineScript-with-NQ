"""U5 IB 順勢突破：同一分鐘對照、假價位（含家族）、ES。"""
from common import *
N = int(os.environ.get("N", 1000)); IBN = np.array([15, 30, 60]); TPM = np.array([1., 1.5, 2., 3.])
@njit(cache=True)
def trade(O, H, L, C, e, d, sl, tp, be, end):
    p = O[e]; stop = p - d * sl; last = p; moved = False
    for s in range(e, end + 1):
        if not np.isfinite(C[s]): continue
        if (L[s] <= stop if d == 1 else H[s] >= stop):
            x = stop if not moved else (min(O[s], stop) if d == 1 else max(O[s], stop))
            return d * (x - p)
        if (H[s] >= p + tp if d == 1 else L[s] <= p - tp): return tp
        if be and not moved and (H[s] >= p + sl if d == 1 else L[s] <= p - sl): stop = p; moved = True
        last = C[s]
    return d * (last - p)
@njit(cache=True)
def signal(O, H, L, C, val, vah, ph, pl, m, lo, hi):
    """(進場 slot, 方向, 停損距離)"""
    op = O[930]
    if not (np.isfinite(op) and np.isfinite(val)): return -1, 0, 0.0
    d = 1 if (op > vah and op > ph) else (-1 if (op < val and op < pl) else 0)
    if d == 0: return -1, 0, 0.0
    ih, il = -np.inf, np.inf
    for s in range(930, 930 + m):
        if np.isfinite(H[s]): ih = max(ih, H[s]); il = min(il, L[s])
    for i in range(4, 150, 5):
        c = C[930 + i]
        if not np.isfinite(c): continue
        if (c <= vah if d == 1 else c >= val): return -1, 0, 0.0
        if i >= m + 4 and (c > ih if d == 1 else c < il):
            e = D._next(O, 930 + i + 1, 930 + i + 5)
            if e < 0: return -1, 0, 0.0
            return e, d, min(max(abs(O[e] - (ih + il) / 2), lo), hi)
    return -1, 0, 0.0
@njit(parallel=True, cache=True)
def perm(P, days, seg, O, H, L, C, rel, adr, lo, hi):
    out = np.zeros((P.shape[0], 3, 4, 2, 2, 3))       # IB × 倍數 × 保本 × (S1+S2, S3) × (筆數, 點, 方向優勢)
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j = days[x], P[r, x]; op = O[i, 930]; k = 1 if seg[i] == 2 else 0
            for a in range(3):
                e, d, sl = signal(O[i], H[i], L[i], C[i], op + rel[j, 0] * adr[i], op + rel[j, 1] * adr[i], op + rel[j, 2] * adr[i], op + rel[j, 3] * adr[i], IBN[a], lo, hi)
                if e < 0: continue
                for b in range(4):
                    for c in range(2):
                        p = trade(O[i], H[i], L[i], C[i], e, d, sl, sl * TPM[b], c == 1, 1109); q = trade(O[i], H[i], L[i], C[i], e, -d, sl, sl * TPM[b], c == 1, 1109)
                        o = out[r, a, b, c, k]; o[0] += 1; o[1] += p; o[2] += (p - q) / 2
    return out
G = {s: D.load(s) for s in ("NQ", "ES")}; K = {"NQ": 1.0, "ES": float(np.nanmedian(G["ES"].adr[-600:]) / np.nanmedian(G["NQ"].adr[-600:]))}
COST = {"NQ": 2.4, "ES": 0.48 + 0.25 * 0}                # ES：$24 ÷ $50
out = []
for sym in ("NQ", "ES"):
    g = G[sym]; k = K[sym]; b = D.levels(g)[:, :4]; rel = (b - g.O[:, [930]]) / g.adr[:, None]
    ok = g.trad & np.isfinite(rel).all(1) & (g.seg != ""); seg = np.array([{"S1": 0, "S2": 1, "S3": 2}.get(s, 3) for s in g.seg]); days = np.where(ok & (seg < 3))[0]
    rng = np.random.default_rng(5); P = np.tile(days, (N + 1, 1))
    for s in range(3):
        w = np.where(seg[days] == s)[0]
        for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
    o = perm(P, days, seg, g.O, g.H, g.L, g.C, rel, g.adr, 30 * k, 80 * k)
    f = lambda z: z[..., 2].reshape(len(z), -1).sum(1) / np.maximum(z[..., 0].reshape(len(z), -1).sum(1), 1); h = lambda z: z[..., 1].reshape(len(z), -1).sum(1) / np.maximum(z[..., 0].reshape(len(z), -1).sum(1), 1) - COST[sym]
    pv = lambda v: (1 + (v[1:] >= v[0]).sum()) / len(v)
    out += [f"## {sym}（停損範圍 {30*k:.1f}～{80*k:.1f} 點）", "| 假價位檢定 | 筆數 | 真：方向優勢 | 假：平均（5%～95%） | p | 真：淨點 | 假：淨點 | p |", "|---|---:|---:|---|---:|---:|---:|---:|"]
    for nm, z in (("主要：IB30／2 倍／保本", o[:, 1, 2, 1]), ("同上 S1+S2", o[:, 1, 2, 1, 0:1]), ("同上 S3", o[:, 1, 2, 1, 1:2]), ("24 種合併", o)):
        u, v = f(z), h(z); out.append(f"| {nm} | {z[0,...,0].sum():.0f} | {u[0]:+.2f} | {u[1:].mean():+.2f}（{np.quantile(u[1:],.05):+.2f}～{np.quantile(u[1:],.95):+.2f}） | {pv(u):.3f} | {v[0]:+.2f} | {v[1:].mean():+.2f} | {pv(v):.3f} |")
    best = np.array([(z[..., 2].sum(-1) / np.maximum(z[..., 0].sum(-1), 1)).max() for z in o]); out.append(f"| 24 種各自挑最好 | — | {best[0]:+.2f} | {best[1:].mean():+.2f}（{np.quantile(best[1:],.05):+.2f}～{np.quantile(best[1:],.95):+.2f}） | {pv(best):.3f} | | | |")
    T = []
    for i in np.where(ok)[0]:
        e, d, sl = signal(g.O[i], g.H[i], g.L[i], g.C[i], *b[i], 30, 30 * k, 80 * k)
        if e >= 0: T.append((i, g.seg[i], e, d, sl, trade(g.O[i], g.H[i], g.L[i], g.C[i], e, d, sl, 2 * sl, True, 1109)))
    T = pd.DataFrame(T, columns="i seg e d sl p".split()); base = []
    for t in T.itertuples():
        z = [trade(g.O[i], g.H[i], g.L[i], g.C[i], t.e, t.d, t.sl, 2 * t.sl, True, 1109) for i in np.where(ok & (g.seg == t.seg))[0] if np.isfinite(g.O[i, t.e])]; base.append(np.mean(z))
    T["b"] = base; T["x"] = T.p - T.b
    out += ["", "| 同一分鐘每天都做的對照（IB30／2 倍／保本） | 筆數 | 勝率 | 每筆淨點（t） | 對照淨點 | 差（t） |", "|---|---:|---:|---:|---:|---:|"]
    for nm, ss in SEGS.items():
        q = T[T.seg.isin(ss)]; c = COST[sym]; out.append(f"| {nm} | {len(q)} | {(q.p>c).mean()*100:.0f}% | {q.p.mean()-c:+.2f}（{D.tstat(q.p-c):.2f}） | {q.b.mean()-c:+.2f} | {q.x.mean():+.2f}（{D.tstat(q.x):.2f}） |")
    out.append("")
save("u5", out)
