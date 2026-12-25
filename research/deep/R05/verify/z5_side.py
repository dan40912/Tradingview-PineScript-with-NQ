"""順便報告（A 資料）：順勢突破 IB30、六個點合併。同步對象登記沒寫，這裡用 BTC（考 BTC 時用 ETH）。"""
from z_core import *
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 500; days = spy_days(); L = []
def P(x): print(x, flush=True); L.append(x)
M = {s: Mkt(coin(s), days) for s in COINS}; dd = np.array(days); w = np.where(dd >= "2024-01-01")[0]; lo = didx(["2023-12-30"])[0] * 1440
O, H, Lo, C, V = (np.array([getattr(M[s], k)[lo:] for s in COINS]) for k in "ohlcv"); S = M["BTC"].s0[w] - lo; f = np.array([M[s].f[w] for s in COINS])
def prevhl(m):
    r = np.array([[np.nanmax(m.h[a:a + 390]), np.nanmin(m.l[a:a + 390])] if m.has[i] else [np.nan] * 2 for i, a in enumerate(m.s0)]); return r[m.prev[w]]
ph = np.array([prevhl(M[s]) for s in COINS]); val = np.array([M[s].val[w] for s in COINS]); vah = np.array([M[s].vah[w] for s in COINS]); K = len(COINS); N = len(w)
onl = np.array([[np.nanmin(Lo[k, s - 930:s]) for s in S] for k in range(K)]); op = np.array([O[k, S] for k in range(K)]); first = np.array([[O[k, s - 930 + np.argmax(np.isfinite(O[k, s - 930:s]))] for s in S] for k in range(K)])
vr = np.array([(lambda a: (a / a.rolling(250, min_periods=60).median().shift(1)).to_numpy()[w])(pd.Series(M[s].adr)) for s in COINS]); pc = np.array([M[s].pc[w] for s in COINS])
LV = np.stack([val, vah, ph[..., 0], ph[..., 1], onl, ph[..., 1], val], 2); REF = np.stack([op] * 5 + [first] * 2, 2); REL = (LV - REF) * f[..., None]; par = np.array([1] + [0] * (K - 1))
@nb.njit(cache=True)
def ib30(o, h, l, c, s, va, vh, p1, p0, f):
    q = o[s]; d = 1 if (q > vh and q > p1) else (-1 if (q < va and q < p0) else 0)
    if d == 0: return -1, 0, 0.0, 0.0
    a, b = -np.inf, np.inf
    for i in range(s, s + 30):
        if h[i] == h[i]: a = max(a, h[i]); b = min(b, l[i])
    for k in range(30):
        x = c[s + 5 * k + 4]
        if x != x: continue
        if (d > 0 and x <= vh) or (d < 0 and x >= va): return -1, 0, 0.0, 0.0
        if k >= 6 and ((d > 0 and x > a) or (d < 0 and x < b)):
            e = s + 5 * k + 5
            while e < s + 5 * k + 10 and o[e] != o[e]: e += 1
            if o[e] != o[e]: return -1, 0, 0.0, 0.0
            sl = min(max(abs(o[e] - (a + b) / 2) * f, 30.0), 80.0) / f; return e - s, d, be(o, h, l, c, e, s + 179, d, sl) * f, be(o, h, l, c, e, s + 179, -d, sl) * f
    return -1, 0, 0.0, 0.0
@nb.njit(cache=True)
def be(o, h, l, c, e, end, d, sl):
    """止損 sl、止盈 2 倍、浮盈 1 倍後（下一根起）停損移到進場價；跳過停損用開盤價成交。"""
    p = o[e]; mv = False; x = p
    for i in range(e, end + 1):
        if c[i] != c[i]: continue
        adv = p - l[i] if d > 0 else h[i] - p; fav = h[i] - p if d > 0 else p - l[i]
        if mv:
            if adv >= 0: return min(0.0, d * (o[i] - p))
        elif adv >= sl: return -sl
        if fav >= 2 * sl: return 2 * sl
        if fav >= sl: mv = True
        x = c[i]
    return d * (x - p)
@nb.njit(cache=True)
def sweep(h, l, c, a, n, lev, side, asia):
    if lev != lev: return -1
    m = -np.inf
    for i in range(n):
        x = h[a + i] if side < 0 else -l[a + i]
        if x > m: m = x
        if i % 5 != 4 or c[a + i] != c[a + i] or (not asia and 28 <= i + 1 <= 32): continue
        y = lev if side < 0 else -lev; z = c[a + i] if side < 0 else -c[a + i]
        if m > y and z < y: return a + i + 1
    return -1
@nb.njit(cache=True)
def six(o, h, l, c, v, H2, L2, C2, s, lv, lv2, f, vr, out):
    """回傳六點的（有沒有, 做, 反做）寫進 out。"""
    out[:] = 0; e0, d, a, b = i2(o, h, l, c, s, lv[0], lv[1], f, 1, True)
    if e0 >= 0: out[0, 0] = 1; out[0, 1] = a; out[0, 2] = b
    for k in range(1, 6):
        asia = k >= 4; st = s - 930 if asia else s; n = 480 if asia else 120; side = -1 if k == 1 else 1; e = sweep(h, l, c, st, n, lv[k + 1], side, asia)
        if e < 0: continue
        if k >= 3:
            q = sweep(H2, L2, C2, st, n, lv2[k + 1], side, asia)
            if q < 0 or q > e or (k == 3 and not vr >= 1.2): continue
        lim = e + 60
        while e <= lim and o[e] != o[e]: e += 1
        if e > lim: continue
        if k <= 2:
            pv = vv = 0.0
            for i in range(s, e):
                if c[i] == c[i]: pv += (h[i] + l[i] + c[i]) / 3 * v[i]; vv += v[i]
            if not (vv > 0 and (o[e] < pv / vv if k == 1 else o[e] > pv / vv)): continue
        if jump(c, e, 1) * f >= 250: continue
        end = s - 930 + 539 if asia else s + 179
        if e > end: continue
        out[k, 0] = 1; out[k, 1] = trade(o, h, l, c, e, end, side, 55 / f, 145 / f)[0] * f; out[k, 2] = trade(o, h, l, c, e, end, -side, 55 / f, 145 / f)[0] * f
@nb.njit(parallel=True, cache=True)
def allrun(O, H, Lo, C, V, S, f, vr, REF, REL, par, P1, P2, keep):
    R, D = P1.shape; K = O.shape[0]; out = np.zeros((R, D if keep else 1, K, 7, 3))
    for r in nb.prange(R):
        lv = np.empty((K, 7)); t = np.empty((6, 3))
        for x in range(D):
            y = x if keep else 0
            for k in range(K):
                for q in range(7): lv[k, q] = REF[k, x, q] + REL[k, P1[r, x] if q < 5 else P2[r, x], q] / f[k, x]
            for k in range(K):
                six(O[k], H[k], Lo[k], C[k], V[k], H[par[k]], Lo[par[k]], C[par[k]], S[x], lv[k], lv[par[k]], f[k, x], vr[k, x], t)
                for q in range(6):
                    for z in range(3): out[r, y, k, q, z] += t[q, z]
                e, d, a, b = ib30(O[k], H[k], Lo[k], C[k], S[x], lv[k, 0], lv[k, 1], lv[k, 2], lv[k, 3], f[k, x])
                if e >= 0: out[r, y, k, 6, 0] += 1; out[r, y, k, 6, 1] += a; out[r, y, k, 6, 2] += b
    return out
def groups(g):
    yr = np.array([int(x[:4]) for x in dd[w]]); o = np.zeros(N, int)
    for y in np.unique(yr): q = np.where(yr == y)[0]; o[q] = y * 10 + np.argsort(np.argsort(g[q], kind="stable"), kind="stable") * 5 // len(q)
    return o
g1, g2 = groups(np.nanmean((op - pc) * f, 0)), groups(np.nanmean((first - pc) * f, 0)); rng = np.random.default_rng(9); P1 = np.tile(np.arange(N), (NP + 1, 1)); P2 = P1.copy()
for r in range(1, NP + 1):
    for q in np.unique(g1): z = np.where(g1 == q)[0]; P1[r, z] = rng.permutation(z)
    for q in np.unique(g2): z = np.where(g2 == q)[0]; P2[r, z] = rng.permutation(z)
real = allrun(O, H, Lo, C, V, S, f, vr, REF, REL, par, P1[:1], P2[:1], True)[0]; tot = allrun(O, H, Lo, C, V, S, f, vr, REF, REL, par, P1, P2, False)[:, 0].sum(1)      # 次 × 規則 × 3
for n, ks in (("順勢突破 IB30", [6]), ("六個點合併", list(range(6))), ("I2（對帳）", [0])) + tuple((n, [k + 1]) for k, n in enumerate(["前高空", "前低多", "早盤夜低多", "亞洲前低多", "亞洲VAL多"])):
    z = real[:, :, ks]; m = z[..., 0] > 0; t = pd.DataFrame(dict(date=dd[w][np.where(m)[0]], pts=z[..., 1][m], rev=z[..., 2][m])); t["net"] = t.pts - COST; t["edge"] = (t.pts - t.rev) / 2; q = tot[:, ks].sum(1); v = (q[:, 1] - q[:, 2]) / 2 / q[:, 0]; assert abs(v[0] - t.edge.mean()) < 1e-6
    L.append(show(n, t, (1 + (v[1:] >= v[0] - 1e-12).sum()) / (NP + 1), f"假價位 {v[1:].mean():+.2f}"))
open(f"{CACHE}/z5.txt", "w").write("\n".join(L))
