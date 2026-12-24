"""U4 限價單：改善來自成交假設嗎。"""
from common import *
@njit(cache=True)
def limit(O, H, L, C, e, d, thru, end):
    """回傳 (淨點, 有沒有成交)。限價＝C[e-1]。"""
    lim = np.nan
    for s in range(e - 1, max(e - 6, 0), -1):
        if np.isfinite(C[s]): lim = C[s]; break
    if not np.isfinite(lim): return 0.0, 0
    f = -1
    for s in range(e, min(e + 15, end + 1)):
        if not np.isfinite(C[s]): continue
        hit = L[s] <= lim - thru if d == 1 else H[s] >= lim + thru
        if hit: f = s; break
        if (H[s] >= lim + 55 if d == 1 else L[s] <= lim - 55): return 0.0, 0
    if f < 0: return 0.0, 0
    last = lim
    for s in range(f, end + 1):
        if not np.isfinite(C[s]): continue
        if (L[s] <= lim - 145 if d == 1 else H[s] >= lim + 145): return -147.4, 1
        if s > f and (H[s] >= lim + 55 if d == 1 else L[s] <= lim - 55): return 52.6, 1
        last = C[s]
    return d * (last - lim) - 2.4, 1
g = D.load("NQ"); sx = six(); ev = every(g); out = []
for nm, e in (("六點", sx), ("每天都做", ev)):
    e = e.reset_index(drop=True); en = ends(e); m0 = run(g, e)[:, 0] - 2.4
    l8 = e.copy(); l8["slot"] = [D._next(g.O[i], s + 1, s + 30) for i, s in zip(e.i, e.slot)]; m1 = run(g, l8)[:, 0] - 2.4
    out += [f"## {nm}（每個訊號的淨點；沒成交＝0）", "| 做法 | 成交率 | S1+S2 | S3 | S1～S3 | 成交單每筆 | S4 | 比市價晚 1 分：S1+S2／S3／S1～S3（t） | 沒成交的如果用市價（準時） |", "|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    M = {k: e.seg.isin(v).to_numpy() for k, v in SEGS.items()}
    def row(n, x, f, cmp=True):
        a = M["S1～S3"]; c = f"{(x-m1)[M['S1+S2']].mean():+.2f}／{(x-m1)[M['S3']].mean():+.2f}／{(x-m1)[a].mean():+.2f}（{D.tday((x-m1)[a], e.i[a]):.2f}）" if cmp else "—"
        nf = a & ~f; z = f"{m0[nf].mean():+.1f}（{nf.sum()} 筆）" if nf.any() else "—"
        out.append(f"| {n} | {f[a].mean()*100:.0f}% | {x[M['S1+S2']].mean():+.1f} | {x[M['S3']].mean():+.1f} | {x[a].mean():+.1f} | {x[a&f].mean():+.1f} | {x[M['S4']].mean():+.1f} | {c} | {z} |")
    al = np.ones(len(e), bool); row("市價準時", m0, al); row("市價晚 1 分", m1, al, False)
    for thru, lab in ((0., "限價：碰到就算"), (.25, "限價：穿過 1 跳"), (.5, "限價：穿過 2 跳")):
        r = np.array([limit(g.O[i], g.H[i], g.L[i], g.C[i], s, d, thru, x) for i, s, d, x in zip(e.i, e.slot, e.dir, en)]); row(lab, r[:, 0], r[:, 1] > 0)
    out.append("")
save("u4", out)
