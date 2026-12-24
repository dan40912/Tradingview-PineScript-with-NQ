"""第 2 輪紅隊共用。只讀 ../common.py、../u5.py 的規則；不改原檔。
順勢突破的進場只由（日子、IB 長度、方向）決定，前日價位只決定「哪些日子做、方向、有沒有作廢」，
所以先把每個（日子×IB×方向×出場）的損益算好，假價位就只是查表，可以做很大的家族。"""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "2"); os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(os.environ["W"], "cache", "nb_redteam2"))
HERE2 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE2, ".."))
from common import *
IBN = np.array([15, 30, 60]); TPM = np.array([1., 1.5, 2., 3.]); SLR = np.array([[20., 60.], [30., 80.], [40., 120.], [10., 400.]]); END = np.array([1109, 1309])
@njit(cache=True)
def trade(O, H, L, C, e, d, sl, tp, be, end):          # 和 u5.py 相同；多回傳出場 slot
    p = O[e]; stop = p - d * sl; last = p; moved = False; ls = e
    for s in range(e, end + 1):
        if not np.isfinite(C[s]): continue
        if (L[s] <= stop if d == 1 else H[s] >= stop):
            x = stop if not moved else (min(O[s], stop) if d == 1 else max(O[s], stop))
            return d * (x - p), s
        if (H[s] >= p + tp if d == 1 else L[s] <= p - tp): return tp, s
        if be and not moved and (H[s] >= p + sl if d == 1 else L[s] <= p - sl): stop = p; moved = True
        last = C[s]; ls = s
    return d * (last - p), ls
@njit(cache=True)
def table(O, H, L, C, k, delay):
    """每天 × IB × 方向(0 多、1 空)：進場 slot、IB 中點、進場前 5 分K 收盤的最低／最高（用來判斷有沒有收回）、損益[停損×倍數×保本×出場時間]、反方向損益。"""
    n = O.shape[0]; E = np.full((n, 3, 2), -1); X = np.full((n, 3, 2, 2), np.nan); P = np.full((n, 3, 2, 4, 4, 2, 2), np.nan); Q = P.copy()
    for i in range(n):
        for a in range(3):
            m = IBN[a]; ih, il = -np.inf, np.inf
            for s in range(930, 930 + m):
                if np.isfinite(H[i, s]): ih = max(ih, H[i, s]); il = min(il, L[i, s])
            for z in range(2):
                d = 1 if z == 0 else -1; lo, hi = np.inf, -np.inf
                for j in range(4, 150, 5):
                    c = C[i, 930 + j]
                    if not np.isfinite(c): continue
                    lo = min(lo, c); hi = max(hi, c)
                    if j >= m + 4 and (c > ih if d == 1 else c < il):
                        e = D._next(O[i], 930 + j + 1, 930 + j + 5)
                        if e < 0: break
                        if delay:
                            e = D._next(O[i], e + delay, e + delay + 5)
                            if e < 0: break
                        E[i, a, z] = e; X[i, a, z, 0] = lo; X[i, a, z, 1] = hi; mid = (ih + il) / 2
                        for u in range(4):
                            sl = min(max(abs(O[i, e] - mid), SLR[u, 0] * k), SLR[u, 1] * k)
                            for v in range(4):
                                for b in range(2):
                                    for t in range(2):
                                        P[i, a, z, u, v, b, t] = trade(O[i], H[i], L[i], C[i], e, d, sl, sl * TPM[v], b == 1, END[t])[0]
                                        Q[i, a, z, u, v, b, t] = trade(O[i], H[i], L[i], C[i], e, -d, sl, sl * TPM[v], b == 1, END[t])[0]
                        break
    return E, X, P, Q
def setup(sym, delay=0):
    g = D.load(sym); g.k = 1.0 if sym == "NQ" else float(np.nanmedian(g.adr[-600:]) / np.nanmedian(D.load("NQ").adr[-600:]))
    b = D.levels(g)[:, :4]; pc = np.array([g.C[j, 930 + g.last[j]] if j >= 0 and g.last[j] >= 0 else np.nan for j in g.prev])
    g.lev = np.column_stack([b, pc]); g.op = g.O[:, 930]; g.rel = (g.lev - g.op[:, None]) / g.adr[:, None]      # VAL VAH 前高 前低 前收
    g.sg = np.array([{"S1": 0, "S2": 1, "S3": 2}.get(s, 3) for s in g.seg]); g.ok = g.trad & np.isfinite(g.rel).all(1) & (g.seg != "")
    g.E, g.X, g.P, g.Q = table(g.O, g.H, g.L, g.C, g.k, delay); g.cost = 2.4 if sym == "NQ" else 0.48
    return g
LOC = ["價值區外", "前日高低外", "兩者都要", "都不要（只看跳空方向）"]
@njit(cache=True)
def pick(r, loc):
    """r＝價位相對開盤（ADR）。回傳方向與「收回」的界線（相對值）。"""
    val, vah, ph, pl, pc = r
    if loc == 0: return (1, vah) if vah < 0 else ((-1, val) if val > 0 else (0, 0.))
    if loc == 1: return (1, ph) if ph < 0 else ((-1, pl) if pl > 0 else (0, 0.))
    if loc == 2: return (1, vah) if vah < 0 and ph < 0 else ((-1, val) if val > 0 and pl > 0 else (0, 0.))
    return (1, pc) if pc < 0 else ((-1, pc) if pc > 0 else (0, 0.))
@njit(cache=True)
def valid(d, lim, op, adr, E, X, a, ret):
    z = 0 if d == 1 else 1
    if E[a, z] < 0: return False
    if not ret: return True
    y = op + lim * adr
    return X[a, z, 0] > y if d == 1 else X[a, z, 1] < y
def real(g, loc=2, ret=True, a=1, u=1, v=2, b=1, t=0):
    """真價位的交易表（預設＝登記的主要版本）。"""
    R = []
    for i in np.where(g.ok)[0]:
        d, lim = pick(g.rel[i], loc)
        if d == 0 or not valid(d, lim, g.op[i], g.adr[i], g.E[i], g.X[i], a, ret): continue
        z = 0 if d == 1 else 1; R.append((i, g.dates[i], g.seg[i], d, g.E[i, a, z], g.P[i, a, z, u, v, b, t], g.Q[i, a, z, u, v, b, t], g.adr[i], -g.rel[i, 4]))
    return pd.DataFrame(R, columns="i date seg d e p q adr gap".split())
def tt(x): x = np.asarray(x, float); return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 else np.nan
def md(name, L):
    open(os.path.join(HERE2, name), "w").write("\n".join(L) + "\n"); print("\n".join(L))
