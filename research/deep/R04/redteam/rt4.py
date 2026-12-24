"""紅隊共用（X1、X2）：加密貨幣連續 1 分 K、任意時鐘的網格、縮放、I2 與 IB30 訊號（自己重寫，不呼叫 exam.py）。"""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "2")
import numpy as np, pandas as pd
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.environ["W"]; sys.path.insert(0, os.path.join(HERE, "..", "..", "lib")); import deep as D
RTH = 930
def flat(sym):
    """連續分鐘序列：索引 0 = 2017-08-01 00:00（美東牆上時間）。"""
    p = os.path.join(W, "cache", "rt4", f"flat_{sym}.npz"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        z = dict(np.load(os.path.join(W, "cache", "crypto", f"{sym}.npz"))); d0 = pd.Timestamp("2017-08-01"); n = (pd.Timestamp("2024-01-05") - d0).days * 1440; out = {c: np.full(n, np.nan) for c in ("open", "high", "low", "close", "volume")}
        for i, d in enumerate(z["dates"]):
            a = ((pd.Timestamp(str(d)) - d0).days - 1) * 1440 + 1080
            for c in out: out[c][a:a + 1440] = z[c][i]
        np.savez(p, **out)
    z = np.load(p); return {c: z[c] for c in z.files}
SPYD = pd.read_csv(os.path.join(HERE, "..", "..", "daily", "SPY_adj.csv.gz")).date.to_numpy()
def grid(sym, clock=570, F=None):
    """假開盤在 clock（分鐘，570＝09:30）。每天取 [clock−930, clock+510)。日期＝假開盤那天，只取 SPY 交易日。"""
    f = F or flat(sym); d0 = pd.Timestamp("2017-08-01"); ds = [d for d in SPYD if "2017-08-17" <= d <= "2023-12-29"]; O, H, L, C, V = (np.full((len(ds), 1440), np.nan) for _ in range(5))
    for i, d in enumerate(ds):
        a = (pd.Timestamp(str(d)) - d0).days * 1440 + clock - 930
        for A, c in ((O, "open"), (H, "high"), (L, "low"), (C, "close"), (V, "volume")): A[i] = f[c][a:a + 1440]
    return mk(sym, np.array(ds), O, H, L, C, V)
def mk(sym, dates, O, H, L, C, V):
    g = D.Grid(); g.sym, g.dates, g.O, g.H, g.L, g.C, g.V = sym, dates, O, H, L, C, V; s = slice(930, 1320); n = len(dates); fin = np.isfinite(C[:, s]); g.last = np.where(fin.any(1), 389 - np.argmax(fin[:, ::-1], 1), -1); g.trad = g.last > 209
    g.prev = np.full(n, -1); j = -1
    for i in range(n):
        g.prev[i] = j
        if g.last[i] >= 0: j = i
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore"); g.dh, g.dl = np.nanmax(H[:, s], 1), np.nanmin(L[:, s], 1)
    r = g.dh - g.dl; g.adr = np.full(n, np.nan); q = []
    for i in range(n):
        if len(q) >= 10: g.adr[i] = np.mean(q[-10:])
        if g.trad[i]: q.append(r[i])
    g.f = 255.2 / g.adr; k = g.f[:, None]; g.o, g.h, g.l, g.c = O * k, H * k, L * k, C * k; g.yr = np.array([int(d[:4]) for d in dates])
    p = g.prev; g.pc = np.array([C[p[i], 930 + g.last[p[i]]] * g.f[i] if p[i] >= 0 else np.nan for i in range(n)]); g.ph = np.where(p >= 0, g.dh[p], np.nan) * g.f; g.pl = np.where(p >= 0, g.dl[p], np.nan) * g.f; g.op = g.o[:, 930]; g.gap = g.op - g.pc
    return g
def va(g, bin_=5.0, frac=.7, alloc=0):
    """前一天價值區（換成今天的縮放）。格子＝bin_ × 前一天的 ADR ÷ 255.2。"""
    s = slice(930, 1320); n = len(g.dates); a = np.full((n, 2), np.nan)
    for i in range(n):
        if g.last[i] >= 0 and np.isfinite(g.f[i]): v = D._va(g.h[i, s], g.l[i, s], g.c[i, s], np.where(np.isfinite(g.c[i, s]), g.V[i, s], np.nan), bin_, frac, alloc); a[i] = v[0], v[2]
    o = np.full((n, 2), np.nan); k = g.prev >= 0; o[k] = a[g.prev[k]] / g.f[g.prev[k], None] * g.f[k, None]; return o[:, 0], o[:, 1]
@njit(cache=True)
def i2(C, op, val, vah, need=2, last=120, skip=True):
    d = -1 if op > vah else (1 if op < val else 0)
    if d == 0 or not np.isfinite(val): return -1, 0
    k = 0
    for i in range(4, last, 5):
        c = C[930 + i]; k = k + 1 if (np.isfinite(c) and val <= c <= vah) else 0
        if k >= need: return (-1, 0) if (skip and 28 <= i + 1 <= 32) else (931 + i, d)
    return -1, 0
@njit(cache=True)
def edge(O, H, L, C, e, d, tp=55.0, sl=145.0, end=1109):
    a = D.sim(O, H, L, C, e, d, tp, sl, end)[0]; b = D.sim(O, H, L, C, e, -d, tp, sl, end)[0]; return (a - b) / 2, a - 2.4
SHOCK = 250.0
def i2_trades(g, VA=None, need=2, last=120, skip=True, delay=0, tp=55.0, sl=145.0, end=1109, shock=SHOCK, ok=None):
    val, vah = VA if VA is not None else va(g); R = []
    for i in np.where(g.trad & np.isfinite(val) & np.isfinite(g.op) & (np.ones(len(g.dates), bool) if ok is None else ok))[0]:
        e, d = i2(g.c[i], g.op[i], val[i], vah[i], need, last, skip)
        if e < 0: continue
        e = D._next(g.o[i], e, e + 60)
        if e < 0 or D.shock(g.c[i], e) >= shock: continue
        if delay:
            e = D._next(g.o[i], e + delay, e + delay + 60)
            if e < 0: continue
        x, nt = edge(g.o[i], g.h[i], g.l[i], g.c[i], e, d, tp, sl, end); lc = g.c[i, e:1110]; lc = lc[np.isfinite(lc)]
        R.append((g.dates[i], g.sym, i, g.yr[i], e, d, x, nt, d * (lc[-1] - g.o[i, e]) if len(lc) else 0.0))
    return pd.DataFrame(R, columns="date sym i yr e d x net hold".split())
def okday(syms=("BTC", "ETH")):
    """和 exam 同樣的可考日：兩個商品都有 7 個價位、都可交易、過去 60 天以上的波動。直接讀 x2 的日期。"""
    return {s: set(np.load(os.path.join(W, "cache", f"x2_{s}.npz"))["dates"]) for s in syms}
def t(x, d): return D.tday(np.asarray(x, float), np.asarray(d)) if len(x) > 5 else np.nan
def fm(T, c="x"): return f"{len(T)} | {T[c].mean():+.1f}（{t(T[c], T.date):.2f}）" if len(T) > 5 else f"{len(T)} | —"
def save(name, out): open(os.path.join(HERE, name), "w").write("\n".join(out) + "\n"); print("\n".join(out))
@njit(cache=True)
def ib_ev(O, H, L, C, op, val, vah, ph, pl, mode, ib=30):
    """順勢突破 IB30（抄 exam.ibrk、bt）。mode 0＝登記版（開在外面、沒收回）；1＝開在前一天高低之內，往上突破；-1＝往下突破；2＝不管開在哪，第一個突破的方向。
    回傳 (進場, 方向, 停損距離)。"""
    if mode == 0: d = 1 if (op > vah and op > ph) else (-1 if (op < val and op < pl) else 0)
    elif mode == 2: d = 2
    else: d = mode if pl <= op <= ph else 0
    if d == 0: return -1, 0, 0.0
    ih, il = -np.inf, np.inf
    for s in range(930, 930 + ib):
        if np.isfinite(H[s]): ih = max(ih, H[s]); il = min(il, L[s])
    for i in range(4, 150, 5):
        c = C[930 + i]
        if not np.isfinite(c): continue
        if mode == 0 and (c <= vah if d == 1 else c >= val): return -1, 0, 0.0
        if i >= ib + 4:
            q = d if d != 2 else (1 if c > ih else -1)
            if (c > ih if q == 1 else c < il):
                e = D._next(O, 931 + i, 935 + i)
                return (e, q, min(max(abs(O[e] - (ih + il) / 2), 30.0), 80.0)) if e >= 0 else (-1, 0, 0.0)
    return -1, 0, 0.0
@njit(cache=True)
def ib_bt(O, H, L, C, e, d, sl):
    p = O[e]; stop = p - d * sl; last = p; mv = False
    for s in range(e, 1110):
        if not np.isfinite(C[s]): continue
        if (L[s] <= stop if d == 1 else H[s] >= stop): return d * ((stop if not mv else (min(O[s], stop) if d == 1 else max(O[s], stop))) - p)
        if (H[s] >= p + 2 * sl if d == 1 else L[s] <= p - 2 * sl): return 2 * sl
        if not mv and (H[s] >= p + sl if d == 1 else L[s] <= p - sl): stop = p; mv = True
        last = C[s]
    return d * (last - p)
def ib_trades(g, VA=None, mode=0, ok=None, ib=30):
    val, vah = VA if VA is not None else va(g); R = []
    for i in np.where(g.trad & np.isfinite(val) & np.isfinite(g.op) & np.isfinite(g.ph) & (np.ones(len(g.dates), bool) if ok is None else ok))[0]:
        a = (g.o[i], g.h[i], g.l[i], g.c[i]); e, d, sl = ib_ev(*a, g.op[i], val[i], vah[i], g.ph[i], g.pl[i], mode, ib)
        if e < 0: continue
        p, q = ib_bt(*a, e, d, sl), ib_bt(*a, e, -d, sl); lc = g.c[i, e:1110]; lc = lc[np.isfinite(lc)]; lz = g.c[i, e:1320]; lz = lz[np.isfinite(lz)]
        R.append((g.dates[i], g.sym, i, g.yr[i], e, d, (p - q) / 2, p - 2.4, d * (lc[-1] - g.o[i, e]) if len(lc) else 0.0, d * (lz[-1] - g.o[i, e]) if len(lz) else 0.0, sl))
    return pd.DataFrame(R, columns="date sym i yr e d x net hold close sl".split())
