"""U2 口數：動態規劃 vs 固定口數 vs 現行公式。
世界＝「每天都做」的 (損益、最大浮盈、最大浮虧) 分布，用指數傾斜調到指定平均（和 U3 同理，避免平移超出止盈止損）。
帳戶：最高點含浮盈；浮虧碰到最高點 −6,000 就出局；+9,000 過關；最多 250 筆；每天一筆（DP），日順序重抽時照真實每日筆數並套單日 −3,000。"""
from common import *
from scipy.optimize import brentq
ST, GOAL, CUSH, T, QM = 100.0, 9000.0, 6000.0, 250, 10
NE, ND = 150, 60                              # e = -6000 + ST*a；dd = ST*b
g = D.load("NQ"); ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); r = run(g, ev)
z = pd.DataFrame({"p": np.where(np.isin(r[:, 1], [1, 2]), r[:, 0], np.round(r[:, 0] / 20) * 20), "u": np.round(r[:, 2] / 27.5) * 27.5, "d": np.round(r[:, 3] / 36.25) * 36.25})
z["u"] = np.maximum(z.u, np.maximum(z.p, 0)); z["d"] = np.maximum(z.d, np.maximum(-z.p, 0)); A = z.groupby(["p", "u", "d"]).size().reset_index(name="n"); A["w"] = A.n / A.n.sum()
ap, au, ad = A.p.to_numpy(float), A.u.to_numpy(float), A.d.to_numpy(float)
def tilt(m):                                  # m = 每筆淨點
    f = lambda a: (lambda w: w / w.sum())(A.w.to_numpy() * np.exp(a * ap / 100))
    a = brentq(lambda a: (f(a) * ap).sum() - 2.4 - m, -10, 10); return f(a)
@njit(cache=True)
def look(V, e, dd):
    x = (e + CUSH) / ST; y = dd / ST; a = int(np.floor(x)); b = int(np.floor(y)); fx, fy = x - a, y - b
    a1, b1 = min(a + 1, NE), min(b + 1, ND)
    return (1-fx)*((1-fy)*V[a, b] + fy*V[a, b1]) + fx*((1-fy)*V[a1, b] + fy*V[a1, b1])
@njit(cache=True)
def step(V, e, dd, q, p, u, d):
    if d * 2 * q >= CUSH - dd: return 0.0            # 浮虧先算：出局
    ne = e + q * (2 * p - 4.8); pk = max(e + dd, e + 2 * q * u); nd = pk - ne
    if ne >= GOAL: return 1.0
    if nd >= CUSH: return 0.0
    return look(V, ne, max(nd, 0.0))
@njit(parallel=True, cache=True)
def solve(ap, au, ad, w, pol):
    """pol 為 None 對應全 -1 → 求最佳；否則評估固定策略。回傳 V0、策略表。"""
    opt = pol[0, 0, 0] < 0; V = np.zeros((NE + 1, ND + 1)); V[NE] = 1.0; best = np.zeros((T, NE + 1, ND + 1), np.int8)
    for t in range(T - 1, -1, -1):
        N = np.zeros((NE + 1, ND + 1)); N[NE] = 1.0
        for a in prange(NE):
            for b in range(ND):
                e, dd = -CUSH + ST * a, ST * b
                if e + dd < 0: continue
                bv, bq = -1.0, 0
                for q in (range(0, QM + 1) if opt else range(pol[t, a, b], pol[t, a, b] + 1)):
                    if q == 0: v = V[a, b]
                    else:
                        v = 0.0
                        for k in range(len(w)): v += w[k] * step(V, e, dd, q, ap[k], au[k], ad[k])
                    if v > bv + 1e-9: bv, bq = v, q
                N[a, b] = bv; best[t, a, b] = bq
        for a in range(NE):                              # 紅隊抓到：最高點至少 $0，不可能的格子要借用最近的可行格，不能當 0
            m = int(-(-CUSH + ST * a) / ST)
            for b in range(min(max(m, 0), ND)): N[a, b] = N[a, m] if m < ND else 0.0; best[t, a, b] = best[t, a, m] if m < ND else 0
        V = N
    return V[int(CUSH / ST), 0], best
@njit(cache=True)
def mc(pol, P, U, Dd, cp, n, seed):
    np.random.seed(seed); res = np.zeros(4); used = 0.0
    for r in range(n):
        e = pk = 0.0; st = 3
        for t in range(T):
            a = int((e + CUSH) / ST + .5); b = int((pk - e) / ST + .5); q = pol[t, min(max(a, 0), NE - 1), min(b, ND - 1)]
            if q == 0: continue
            k = np.searchsorted(cp, np.random.random()); k = min(k, len(cp) - 1); used += 1
            if e - Dd[k] * 2 * q <= pk - CUSH: st = 1; break
            pk = max(pk, e + 2 * q * U[k]); e += q * (2 * P[k] - 4.8); pk = max(pk, e)
            if e >= GOAL: st = 0; break
            if e <= pk - CUSH: st = 1; break
        res[0 if st == 0 else 1 if st == 1 else 2] += 1; res[3] += t + 1
    return res / n
def table(f):
    P = np.zeros((T, NE + 1, ND + 1), np.int64)
    for b in range(ND + 1): P[:, :, b] = f(ST * b)
    return P
cur = lambda base: table(lambda dd: max(1, round(base * (0.25 if dd / CUSH > 2/3 else 0.5 if dd / CUSH > 1/3 else 1))))
W4 = {"沒有優勢 −2.4": -2.4, "+3": 3.0, "+7（約一半）": 7.0, "+15（歷史）": 15.0}; WT = {k: tilt(v) for k, v in W4.items()}
pols = {f"固定 {k} 口": table(lambda dd, k=k: k) for k in (2, 3, 4, 5, 6)}; pols["現行（4 口、隨回撤縮）"] = cur(4); pols["同公式 6 口"] = cur(6); pols["同公式 8 口"] = cur(8); V = {}
FREE = -np.ones((T, NE + 1, ND + 1), np.int64)
for k, w in WT.items(): v, b = solve(ap, au, ad, w, FREE); pols[f"最佳表：為「{k}」設計"] = b.astype(np.int64); V[k] = v
n = int(os.environ.get("N", 20000))
out = [f"母體 {len(ev)} 筆「每天都做」，{len(A)} 種結果；每格＝過關％／出局％／平均用掉幾筆（{n:,} 次模擬，最多 {T} 筆；誤差約 ±0.7 個百分點）", "| 口數規則 | " + " | ".join(W4) + " |", "|---|" + "---:|" * 4]; R = {}
for nm, p in pols.items():
    c = []
    for i, (k, w) in enumerate(WT.items()):
        x = mc(p, ap, au, ad, np.cumsum(w), n, 11 + i); R[nm, k] = x; c.append(f"{100*x[0]:.0f}／{100*x[1]:.0f}／{x[3]:.0f}")
    out.append(f"| {nm} | " + " | ".join(c) + " |")
out += ["", "動態規劃算出的理論過關率（和上表核對）：" + "、".join(f"{k} {100*v:.0f}%" for k, v in V.items())]
k7, k0, c = "+7（約一半）", "沒有優勢 −2.4", "現行（4 口、隨回撤縮）"
for nm in pols:
    if nm.startswith("最佳表") or "同公式" in nm:
        a, b = R[nm, k7][0] - R[c, k7][0], R[nm, k0][1] - R[c, k0][1]; out.append(f"- {nm}：+7 世界過關率比現行 {100*a:+.0f} 個百分點、沒有優勢時出局率 {100*b:+.0f} → {'可用' if a > .05 and b <= .05 else '不可用'}")
B = pols["最佳表：為「+7（約一半）」設計"]; out += ["", "為 +7 設計的最佳口數（剩 200 筆時；列＝目前損益，欄＝離最高點多遠）", "| 損益＼回撤 | $0 | $1,000 | $2,000 | $3,000 | $4,000 | $5,000 |", "|---|" + "---:|" * 6]
for e in (0, 1500, 3000, 4500, 6000, 7500, 8500): out.append(f"| +${e:,} | " + " | ".join(str(B[50, int((e + CUSH) / ST), int(d / ST)]) for d in (0, 1000, 2000, 3000, 4000, 5000)) + " |")
# 真實日順序重抽
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].sort_values(["i", "slot"]).reset_index(drop=True); q = run(g, sx); vol = np.clip(np.nan_to_num(sx.adr.to_numpy() / 255.2, nan=1), 1, 3); allday = [i for i in range(len(g.dates)) if g.trad[i] and g.seg[i] in ("S1", "S2", "S3") and np.isfinite(g.adr[i])]
by = {i: [] for i in allday}
for k, i in enumerate(sx.i):
    if i in by: by[i].append(k)
def boot(pol, shift, usevol, reps=2000, seed=1):
    rg = np.random.default_rng(seed); s = np.zeros(3); nd = len(allday)
    for _ in range(reps):
        e = pk = 0.0; t = 0; st = 2
        for blk in range(40):                            # 紅隊抓到：13 塊平均只有 224 筆，要抽到滿 250 筆
            j = rg.integers(0, nd - 20)
            for dday in allday[j:j+20]:
                d0 = e
                for k in by[dday]:
                    if t >= T or e - d0 <= -3000: break
                    a = min(max(int((e + CUSH) / ST + .5), 0), NE - 1); m = pol[t, a, min(int((pk - e) / ST + .5), ND - 1)]; t += 1
                    if usevol: m = max(1, round(m / vol[k]))
                    if m == 0: continue
                    if e - q[k, 3] * 2 * m <= pk - CUSH: st = 1; break
                    pk = max(pk, e + 2 * m * q[k, 2]); e += max(m * (2 * (q[k, 0] + shift) - 4.8), -3000 - (e - d0)); pk = max(pk, e)
                    if e >= GOAL: st = 0; break
                    if e <= pk - CUSH: st = 1; break
                if st < 2 or t >= T: break
            if st < 2 or t >= T: break
        s[st] += 1
    return s / reps
mean = q[:, 0].mean() - 2.4; out += ["", "六點真實日順序重抽（20 天一塊、最多 250 筆、2,000 次）；過關％／出局％", "| 口數規則 | 沒有優勢 | 剩一半 | 歷史 |", "|---|---:|---:|---:|"]
for nm, p, uv in [("現行（4 口、隨回撤縮、再除以波動倍數）", pols[c], True), (c, pols[c], False), ("固定 4 口", pols["固定 4 口"], False), ("最佳表：+7", B, False), ("最佳表：沒有優勢", pols["最佳表：為「沒有優勢 −2.4」設計"], False)]:
    out.append(f"| {nm} | " + " | ".join((lambda s: f"{100*s[0]:.0f}／{100*s[1]:.0f}")(boot(p, m - mean, uv)) for m in (-2.4, mean / 2, mean)) + " |")
save("u2", out); np.save(os.path.join(HERE, "u2_policy7.npy"), B.astype(np.int8)[::10])
