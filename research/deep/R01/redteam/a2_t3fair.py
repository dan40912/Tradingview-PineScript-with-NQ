"""攻擊 2a：T3 真假價位的訊號，在進場時間、進場前走勢、波動、跳空上差多少？再換三種更公平的假價位。"""
from rt import *
from numba import njit, prange
N = int(os.environ.get("N", 1000))
g, e = D.load("NQ"), D.load("ES")
ei = {d: i for i, d in enumerate(e.dates)}
J = np.array([ei.get(d, -1) for d in g.dates])
def norm(q):
    lv = D.levels(q)
    first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in q.O[:, :60]])
    ref = np.column_stack([np.repeat(q.O[:, [D.RTH]], 5, 1), first, first])
    return lv, ref, (lv - ref) / q.adr[:, None]
lv, ref, d = norm(g); elv, eref, ed = norm(e)
elv, eref, ed, eadr = elv[J], eref[J], ed[J], e.adr[J]
ok = g.trad & (J >= 0) & np.isfinite(d).all(1) & np.isfinite(ed).all(1) & np.isin(g.seg, IN)
days = np.where(ok)[0]
eH, eL, eC = e.H[J], e.L[J], e.C[J]
seg = np.array([{"S1": 0, "S2": 0, "S3": 1}.get(s, -1) for s in g.seg])
Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
pc = np.array([g.C[p, D.RTH + g.last[p]] if p >= 0 else np.nan for p in g.prev])
gap = (g.O[:, D.RTH] - pc) / g.adr
NF = 9   # 損益、反向、slot、前30分走勢、前60分走勢、前30分波動、跳空×方向、ADR/255、60 分後走勢
@njit(parallel=True, cache=True)
def run(P, SH, mode, days, O, H, L, C, Cf, vw, eH, eL, eC, ref, d, adr, eref, ed, eadr, lv, elv, seg, gap):
    R = P.shape[0]
    out = np.full((R, len(days), 6, NF), np.nan, np.float32)
    for r in prange(R):
        for x in range(len(days)):
            i, j = days[x], P[r, x]
            if mode == 0 and r == 0 or mode == 1 and SH[r, x] == 0:
                a, b = lv[i], elv[i]
            elif mode == 0:
                a = np.round((ref[i] + d[j] * adr[i]) * 4) / 4; b = np.round((eref[i] + ed[j] * eadr[i]) * 4) / 4
            else:                                       # 同一天的真價位整組平移 SH×ADR，NQ、ES 同步移
                a = np.round((lv[i] + SH[r, x] * adr[i]) * 4) / 4; b = np.round((elv[i] + SH[r, x] * eadr[i]) * 4) / 4
            es, di = D.day_events(O[i], H[i], L[i], C[i], vw[i], a, O[i, 930], adr[i] / 255.2, eH[i], eL[i], eC[i], b, True)
            for k in range(6):
                s = es[k]
                if s < 0: continue
                end = 539 if k >= 4 else 1109
                f = out[r, x, k]
                f[0] = D.sim(O[i], H[i], L[i], C[i], s, di[k], 55.0, 145.0, end)[0]
                f[1] = D.sim(O[i], H[i], L[i], C[i], s, -di[k], 55.0, 145.0, end)[0]
                f[2] = s
                f[3] = di[k] * (Cf[i, s - 1] - Cf[i, max(0, s - 31)]) / adr[i] * 100
                f[4] = di[k] * (Cf[i, s - 1] - Cf[i, max(0, s - 61)]) / adr[i] * 100
                v = 0.0
                for y in range(max(1, s - 30), s): v += abs(Cf[i, y] - Cf[i, y - 1])
                f[5] = v / adr[i] * 100
                f[6] = di[k] * gap[i] * 100
                f[7] = adr[i] / 255.2
                f[8] = di[k] * (Cf[i, s + 59] - O[i, s]) / adr[i] * 100
    return out
args = (days, g.O, g.H, g.L, g.C, Cf, g.vwap, eH, eL, eC, ref, d, g.adr, eref, ed, eadr, lv, elv, seg, gap)
rng = np.random.default_rng(20261224)
Z = np.zeros((N + 1, len(days)))
def perm(strata):
    P = np.tile(days, (N + 1, 1))
    for s in np.unique(strata):
        w = np.where(strata == s)[0]
        for r in range(1, N + 1): P[r, w] = rng.permutation(days[w])
    return P
sg = g.seg[days].astype(str)
gq = pd.Series(gap[days]).groupby(sg).transform(lambda x: pd.qcut(x, 5, labels=False)).to_numpy().astype(int)
def stat(o, ks):
    q = o[:, :, list(ks)]; m = np.isfinite(q[..., 0]); n = m.sum((1, 2))
    return n, np.nansum(q[..., 0], (1, 2)) / n - 2.4, np.nansum(q[..., 0] - q[..., 1], (1, 2)) / 2 / n, np.nansum(q[..., 8], (1, 2)) / n
def pv(x): return (1 + (x[1:] >= x[0]).sum()) / len(x)
L = ["# 攻擊 2a T3 的假價位公平嗎"]
o = run(perm(sg), Z, 0, *args)
nm = ["", "", "進場 slot", "前 30 分帶方向走勢 %ADR", "前 60 分帶方向走勢 %ADR", "前 30 分路徑長 %ADR", "跳空×方向 %ADR", "ADR÷255"]
L += ["## 真假訊號的條件（平均；括號＝假價位 1,000 次的 5%～95%；★＝真的落在範圍外）", "| 點 | " + " | ".join(nm[2:]) + " |", "|---|" + "---:|" * 6]
for k in range(6):
    c = []
    for f in range(2, 8):
        x = np.nanmean(o[:, :, k, f], 1); a, b = np.quantile(x[1:], [.05, .95])
        c.append(f"{x[0]:.0f} vs {x[1:].mean():.0f}（{a:.0f}～{b:.0f}）{'★' if x[0] < a or x[0] > b else ''}" if f != 7 else f"{x[0]:.2f} vs {x[1:].mean():.2f}（{a:.2f}～{b:.2f}）{'★' if x[0] < a or x[0] > b else ''}")
    L.append(f"| {D.KINDS[k]} | " + " | ".join(c) + " |")
# 用迴歸把條件拿掉：在假訊號上配 edge ~ 條件（各點分開），再看真訊號的殘差
def feats(q): 
    t = q[..., 2]; return np.stack([np.ones_like(t), t / 100, (t / 100) ** 2, q[..., 3] / 10, (q[..., 3] / 10) ** 2, q[..., 4] / 10, q[..., 5] / 50, q[..., 6] / 50, (q[..., 6] / 50) ** 2, q[..., 7]], -1)
num = np.zeros(N + 1); cnt = np.zeros(N + 1); raw = np.zeros(N + 1)
for k in range(6):
    q = o[:, :, k].astype(float); m = np.isfinite(q).all(-1); y = (q[..., 0] - q[..., 1]) / 2; X = feats(q)
    fk = m.copy(); fk[0] = False
    X_, y_ = X[fk], y[fk]; mu, sd = X_.mean(0), X_.std(0); mu[0], sd[0] = 0, 1
    B = np.linalg.lstsq(np.clip((X_ - mu) / sd, -5, 5), y_, rcond=None)[0]
    res = np.where(m, y - np.clip((np.nan_to_num(X) - mu) / sd, -5, 5) @ B, 0)
    num += res.sum(1); cnt += m.sum(1); raw += np.where(m, y, 0).sum(1)
adj = num / cnt
L += ["", f"迴歸校正（進場時間、前 30／60 分走勢、路徑長、跳空、ADR，各點分開配在假訊號上）：真訊號超出 {adj[0]:+.1f} 點（未校正 {raw[0]/cnt[0]-np.mean(raw[1:]/cnt[1:]):+.1f}），p＝{pv(adj):.3f}"]
L += ["", "## 換成更公平的假價位（六點合併、S1～S3）", "| 假價位 | 真筆數 | 假筆數 | 淨點 真 vs 假 | p | 方向優勢 真 vs 假（5%～95%） | p | 60 分走勢 真 vs 假 %ADR | p |", "|---|---:|---:|---|---:|---|---:|---|---:|"]
def row(name, o, ks=range(6)):
    n, a, b, c = stat(o, ks)
    L.append(f"| {name} | {n[0]} | {n[1:].mean():.0f} | {a[0]:+.1f} vs {a[1:].mean():+.1f} | {pv(a):.3f} | {b[0]:+.1f} vs {b[1:].mean():+.1f}（{np.quantile(b[1:],.05):+.1f}～{np.quantile(b[1:],.95):+.1f}） | {pv(b):.3f} | {c[0]:+.1f} vs {c[1:].mean():+.1f} | {pv(c):.3f} |")
def per(name, o):
    r = []
    for k in range(6):
        b = stat(o, (k,))[2]; r.append((D.KINDS[k], b[0] - b[1:].mean(), pv(b)))
    od = sorted(range(6), key=lambda k: r[k][2]); h = [0] * 6; m = 0
    for z, k in enumerate(od): m = max(m, min(1, r[k][2] * (6 - z))); h[k] = m
    PP.append(f"| {name} | " + " | ".join(f"{a[1]:+.1f}（p {a[2]:.3f}、Holm {b:.2f}）" for a, b in zip(r, h)) + " |")
PP = ["", "## 各點分開：真－假的方向優勢（事先登記說要做 Holm 校正，out_t3.md 沒列）", "| 假價位 | " + " | ".join(D.KINDS) + " |", "|---|" + "---|" * 6]
q = o; m_ = np.isfinite(q[..., 0]); bs = np.nansum((q[..., 0] + q[..., 1]) / 2, (1, 2)) / m_.sum((1, 2))
L_both = f"\n非方向的部分（本方向與反方向的平均，未扣成本）：真 {bs[0]:+.1f}、假 {bs[1:].mean():+.1f}（{np.quantile(bs[1:],.05):+.1f}～{np.quantile(bs[1:],.95):+.1f}），p＝{pv(bs):.3f}"
row("原版 T3：同段對調", o); per("原版", o); del o
row("只在跳空大小相近的日子間對調（五等分）", o2 := run(perm(np.char.add(sg, gq.astype(str))), Z, 0, *args)); per("跳空相近對調", o2); del o2
for lo, hi in ((.05, .15), (.15, .30), (.30, .60)):
    S = rng.uniform(lo, hi, Z.shape) * rng.choice([-1, 1], Z.shape); S[0] = 0
    o3 = run(np.tile(days, (N + 1, 1)), S, 1, *args); row(f"同一天真價位平移 ±{lo:.2f}～{hi:.2f} ADR", o3); per(f"平移 ±{lo:.2f}～{hi:.2f}", o3); del o3
L += [L_both] + PP
# 固定平移的曲線
G = np.round(np.arange(-.5, .501, .05), 2); S = np.repeat(G[:, None], len(days), 1)
o4 = run(np.tile(days, (len(G), 1)), S, 1, *args)
n, a, b, c = stat(o4, range(6))
L += ["", "## 整組價位固定平移的曲線（0＝真價位；真有特殊性的話 0 附近應該是尖峰）", "| 平移 ADR | " + " | ".join(f"{x:+.2f}" for x in G) + " |", "|---|" + "---:|" * len(G), "| 筆數 | " + " | ".join(map(str, n)) + " |", "| 方向優勢 | " + " | ".join(f"{x:+.1f}" for x in b) + " |", "| 淨點 | " + " | ".join(f"{x:+.1f}" for x in a) + " |", "| 60 分 %ADR | " + " | ".join(f"{x:+.1f}" for x in c) + " |"]
for k in range(6):
    b_ = stat(o4, (k,))[2]; L.append(f"| {D.KINDS[k]} 方向優勢 | " + " | ".join(f"{x:+.0f}" for x in b_) + " |")
md("out_a2_t3fair.md", L)
