"""獨立核對用核心：讀 1 分K → 每天的價位、每個 5 分K 檢查點的進場價與 55/145 損益 → 找訊號。
只依 00_事先登記.md、NQ_順勢多點_Tradovate.js、book6.py 寫成；沒有讀 lib/ 或 R01 其他程式。研究用途。"""
import os, glob
os.environ.setdefault('NUMBA_NUM_THREADS', '2'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
import numpy as np, pandas as pd, numba as nb
BASE = '/tmp/claude-0/s/680973199575/scratchpad/lab/base/data/'
TP, SL, BIN = 55.0, 145.0, 5.0
HOL = set('''2024-01-01 2024-01-15 2024-02-19 2024-03-29 2024-05-27 2024-06-19 2024-07-04 2024-09-02 2024-11-28 2024-12-25
2025-01-01 2025-01-09 2025-01-20 2025-02-17 2025-04-18 2025-05-26 2025-06-19 2025-07-04 2025-09-01 2025-11-27 2025-12-25
2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 2026-07-03 2026-09-07 2026-11-26 2026-12-25'''.split())
KINDS = ['I2', '前高空', '前低多', '亞洲前低多', '亞洲VAL多', '早盤夜低多']
SM = np.arange(574, 690, 5)                                        # 09:34 … 11:29（24 個檢查點）
SA = np.r_[np.arange(1084, 1440, 5), np.arange(4, 120, 5)]         # 18:04 … 01:59（96 個檢查點）

def load(sym):
    d = pd.concat([pd.read_csv(f, usecols=['timestamp_utc', 'open', 'high', 'low', 'close', 'volume', 'contract'])
                   for f in sorted(glob.glob(BASE + sym + '_1m_*.csv.gz'))])
    d = d.drop_duplicates('timestamp_utc').sort_values('timestamp_utc', ignore_index=True)
    t = pd.to_datetime(d.timestamp_utc, utc=True)
    loc = t.dt.tz_convert('America/New_York').dt.tz_localize(None)
    d['ut'] = (t - pd.Timestamp('1970-01-01', tz='UTC')) // pd.Timedelta(minutes=1)
    lm = (loc - pd.Timestamp('1970-01-01')) // pd.Timedelta(minutes=1)
    d['ld'] = lm // 1440; d['m'] = lm % 1440; d['td'] = (lm + 360) // 1440      # 美東日期、分鐘、CME 交易日
    return d

@nb.njit(cache=True)
def va(l, h, v):
    a0 = int(np.floor(l.min() / BIN)); a1 = int(np.floor(h.max() / BIN)); p = np.zeros(a1 - a0 + 1); seen = np.zeros(a1 - a0 + 1, nb.boolean)
    for i in range(len(l)):
        a = int(np.floor(l[i] / BIN)); b = int(np.floor(h[i] / BIN))
        for k in range(a, b + 1): p[k - a0] += v[i] / (b - a + 1); seen[k - a0] = True
    poc = int(np.argmax(p)); lo = hi = poc; acc = p[poc]; tot = p.sum(); n = len(p)
    while acc < 0.70 * tot and (lo > 0 or hi < n - 1):
        lv = p[lo - 1] if lo - 1 >= 0 and seen[lo - 1] else -1.0
        hv = p[hi + 1] if hi + 1 < n and seen[hi + 1] else -1.0
        if hv > lv: hi += 1; acc += max(0.0, hv)
        else: lo -= 1; acc += max(0.0, lv)
    return (a0 + lo) * BIN, (a0 + hi + 1) * BIN

@nb.njit(cache=True)
def bracket(i, d, asia, o, h, l, c, m, ld, tp, sl):
    """第 i 根開盤價進場；同一根先看止損。回傳點數與出場原因（1 止盈 2 止損 3 時間 4 同根兩邊都碰到→算止損）"""
    e = o[i]; n = len(o); j = i
    while j < n:
        if not asia and (ld[j] != ld[i] or m[j] < 570 or m[j] > 959): return d * (c[j - 1] - e), 3
        adv = e - l[j] if d == 1 else h[j] - e; fav = h[j] - e if d == 1 else e - l[j]
        if adv >= sl: return -sl, (4 if fav >= tp else 2)
        if fav >= tp: return tp, 1
        if (asia and m[j] >= 179 and m[j] < 1080) or (not asia and m[j] >= 749): return d * (c[j] - e), 3
        j += 1
    return d * (c[n - 1] - e), 3

@nb.njit(cache=True)
def shock(i, ut, c):
    a = max(0, i - 30); mx = 0.0
    while a < i and ut[a] < ut[i] - 30: a += 1
    for j in range(a, i - 5): mx = max(mx, abs(c[j + 5] - c[j]))
    return mx

def build(sym, trade=True):
    d = load(sym); o, h, l, c = (d[x].to_numpy(float) for x in ('open', 'high', 'low', 'close')); v = d.volume.to_numpy(float)
    ut, ld, m, td = (d[x].to_numpy(np.int64) for x in ('ut', 'ld', 'm', 'td'))
    rth = (m >= 570) & (m <= 959)
    # 每個盤中時段：價值區、高低、振幅
    ses = []
    ix = np.flatnonzero(rth); cut = np.flatnonzero(np.diff(ld[ix])) + 1
    for g in np.split(ix, cut):
        a, b = va(l[g], h[g], v[g]); ses.append((ld[g[0]], a, b, h[g].max(), l[g].min(), m[g[-1]] - 570))
    ses = pd.DataFrame(ses, columns=['ld', 'val', 'vah', 'pdh', 'pdl', 'lastI'])
    full = ses[ses.lastI > 209]
    days = np.unique(td); nd = len(days); pos = {}
    key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(ld, m))}
    out = dict(days=days); L = np.full((nd, 7), np.nan)            # val vah pdh pdl onlo adr | 09:30 開盤、18:00 開盤另存
    op = np.full((nd, 2), np.nan)
    Mc, Mh, Ml = (np.full((nd, 24), np.nan) for _ in range(3)); Ac, Al = (np.full((nd, 96), np.nan) for _ in range(2))
    Mi = np.full((nd, 24), -1, np.int64); Ai = np.full((nd, 96), -1, np.int64)   # 訊號 K 棒的位置
    eve_all = np.flatnonzero(m >= 1080)
    for k, D in enumerate(days):
        p = ses[ses.ld < D]
        if len(p): L[k, :4] = p.iloc[-1][['val', 'vah', 'pdh', 'pdl']].to_numpy(float)
        f = full[full.ld < D]
        if len(f) >= 10: L[k, 5] = (f.pdh - f.pdl).to_numpy()[-10:].mean()
        s = key.get((int(D), 570))
        if s is not None:
            op[k, 0] = o[s]
            # 夜盤最低：最近一次 18:00 起、到 09:29（盤中以外）的最低
            e = eve_all[eve_all < s]
            if len(e):
                last = e[-1]
                a = np.searchsorted(ld, ld[last]); w = np.arange(a, s); w = w[(ld[w] > ld[last]) | (m[w] >= 1080)]
                w = w[(m[w] >= 1080) | (m[w] < 570)]; L[k, 4] = l[w].min()
            hi, lo = -np.inf, np.inf; j = s; n = len(o)
            while j < n and ld[j] == D and m[j] <= SM[-1]:
                hi = max(hi, h[j]); lo = min(lo, l[j]); r = m[j] - 570
                if r % 5 == 4 and r >= 4:
                    q = (r - 4) // 5; Mc[k, q] = c[j]; Mh[k, q] = hi; Ml[k, q] = lo; Mi[k, q] = j
                j += 1
        w = np.arange(np.searchsorted(td, D), np.searchsorted(td, D, 'right'))
        w = w[(m[w] >= 1080) | (m[w] <= 179)]
        if len(w) and m[w[0]] >= 1080:
            op[k, 1] = o[w[0]]; lo = np.minimum.accumulate(l[w])
            q = (m[w] - 1084) % 1440
            ok = (q % 5 == 0) & (q // 5 < 96)
            Ac[k, q[ok] // 5] = c[w[ok]]; Al[k, q[ok] // 5] = lo[ok]; Ai[k, q[ok] // 5] = w[ok]
    out.update(L=L, op=op, Mc=Mc, Mh=Mh, Ml=Ml, Ac=Ac, Al=Al)
    def tm(I): return np.where(I >= 0, ut[np.maximum(I, 0)], -1)
    out.update(Mt=tm(Mi), At=tm(Ai))
    if trade:
        cum = {}
        pv = (h + l + c) / 3 * v
        for nm, I, asia in (('M', Mi, False), ('A', Ai, True)):
            sh = I.shape; E = np.full(sh, np.nan); P = np.full(sh + (2,), np.nan); X = np.zeros(sh + (2,), np.int64); S = np.full(sh, np.nan); W = np.full(sh, np.nan); T = np.full(sh, -1, np.int64); EI = np.full(sh, -1, np.int64)
            for k in range(sh[0]):
                s = key.get((int(days[k]), 570))
                for q in range(sh[1]):
                    i = I[k, q]
                    if i < 0 or i + 1 >= len(o): continue
                    e = i + 1; EI[k, q] = e; E[k, q] = o[e]; T[k, q] = ut[e]; S[k, q] = shock(e, ut, c)
                    for z, dr in ((0, 1), (1, -1)): P[k, q, z], X[k, q, z] = bracket(e, dr, asia, o, h, l, c, m, ld, TP, SL)
                    if not asia: vv = v[s:e].sum(); W[k, q] = pv[s:e].sum() / vv if vv > 0 else np.nan
            out.update({nm + 'E': E, nm + 'P': P, nm + 'X': X, nm + 'S': S, nm + 'W': W, nm + 'ET': T, nm + 'EI': EI})
        out.update(o=o, c=c, h=h, l=l, ut=ut, m=m, ld=ld)
    return out

ROLL = ['2024-03-12', '2024-06-18', '2024-09-17', '2024-12-17', '2025-03-18', '2025-06-17', '2025-09-16', '2025-12-16', '2026-03-17', '2026-06-16', '2026-09-15', '2026-12-15']
CACHE = '/tmp/claude-0/s/680973199575/scratchpad/r01_verify_cache/'

def data():
    """NQ、ES 對齊到 NQ 的交易日；回傳 dict N、E、日期字串、可交易旗標、段別（0 S1,1 S2,2 S3,3 S4）"""
    os.makedirs(CACHE, exist_ok=True); r = []
    for s in ('NQ', 'ES'):
        f = CACHE + s + '.npz'
        if not os.path.exists(f): np.savez(f, **build(s, s == 'NQ'))
        r.append(dict(np.load(f)))
    N, E = r; assert (N['days'] == E['days']).all()
    ds = np.array([str(pd.Timestamp('1970-01-01') + pd.Timedelta(days=int(x)))[:10] for x in N['days']])
    ok = np.array([x not in HOL and x not in ROLL and x != '2025-11-28' for x in ds])
    seg = np.where(ds < '2025-07-01', 0, np.where(ds < '2026-01-01', 1, np.where(ds < '2026-11-12', 2, 3)))
    return N, E, ds, ok, seg

@nb.njit(cache=True)
def first_low(c, lo, lev, s0, skip5):
    """第一個『最低 < 價位 且 收盤 > 價位』的檢查點"""
    for q in range(s0, len(c)):
        if skip5 and q == 5: continue                     # 09:59 檢查點 → 10:00 進場，不做
        if lo[q] < lev and c[q] > lev: return q
    return -1

@nb.njit(cache=True)
def find(NL, EL, ok, Nop, Mc, Mh, Ml, Ac, Al, ME, MS, MW, MET, AS, AET, eMc, eMl, eMt, eAc, eAl, eAt, adr):
    """NL、EL：每天 [VAL, VAH, 前高, 前低, 夜低, 亞洲用VAL, 亞洲用前低]。回傳 (日, 點, 檢查點, 方向)"""
    out = []
    for k in range(len(ok)):
        if not ok[k]: continue
        val, vah, pdh, pdl, onl, aval, apdl = NL[k]
        # I2
        if not np.isnan(val) and not np.isnan(Nop[k]):
            d = -1 if Nop[k] > vah else (1 if Nop[k] < val else 0)
            if d != 0:
                cnt = 0
                for q in range(24):
                    if np.isnan(Mc[k, q]): continue
                    cnt = cnt + 1 if val <= Mc[k, q] <= vah else 0
                    if cnt >= 2:
                        if q != 5 and MS[k, q] < 250: out.append((k, 0, q, d))
                        break
        # 前高空（VWAP 之下）、前低多（VWAP 之上）
        for q in range(24):
            if q != 5 and Mh[k, q] > pdh and Mc[k, q] < pdh:
                if ME[k, q] < MW[k, q] and MS[k, q] < 250: out.append((k, 1, q, -1))
                break
        q = first_low(Mc[k], Ml[k], pdl, 0, True)
        if q >= 0 and ME[k, q] > MW[k, q] and MS[k, q] < 250: out.append((k, 2, q, 1))
        # 三個要 ES 同步的點
        for kd, lev, elev in ((3, apdl, EL[k, 6]), (4, aval, EL[k, 5])):
            q = first_low(Ac[k], Al[k], lev, 0, False)
            if q < 0 or AS[k, q] >= 250: continue
            e = first_low(eAc[k], eAl[k], elev, 0, False)
            if e >= 0 and eAt[k, e] + 1 <= AET[k, q]: out.append((k, kd, q, 1))
        q = first_low(Mc[k], Ml[k], onl, 0, True)
        if q >= 0 and MS[k, q] < 250 and adr[k] / 255.2 >= 1.2:
            e = first_low(eMc[k], eMl[k], EL[k, 4], 0, True)
            if e >= 0 and eMt[k, e] + 1 <= MET[k, q]: out.append((k, 5, q, 1))
    return out

def signals(N, E, ok, NL=None, EL=None):
    if NL is None: NL = np.c_[N['L'][:, :5], N['L'][:, 0], N['L'][:, 3]]; EL = np.c_[E['L'][:, :5], E['L'][:, 0], E['L'][:, 3]]
    r = find(NL, EL, ok, N['op'][:, 0], N['Mc'], N['Mh'], N['Ml'], N['Ac'], N['Al'], N['ME'], N['MS'], N['MW'], N['MET'], N['AS'], N['AET'],
             E['Mc'], E['Ml'], E['Mt'], E['Ac'], E['Al'], E['At'], N['L'][:, 5])
    a = np.array(r, dtype=np.int64).reshape(-1, 4); asia = (a[:, 1] == 3) | (a[:, 1] == 4); z = (a[:, 3] == -1).astype(int)
    def g(x): return np.where(asia, N['A' + x][a[:, 0], np.minimum(a[:, 2], 95)], N['M' + x][a[:, 0], np.minimum(a[:, 2], 23)])
    pa = N['AP'][a[:, 0], a[:, 2]]; pm = N['MP'][a[:, 0], np.minimum(a[:, 2], 23)]
    P = np.where(asia[:, None], pa, pm); n = np.arange(len(a))
    return pd.DataFrame(dict(day=a[:, 0], kd=a[:, 1], q=a[:, 2], dir=a[:, 3], asia=asia, pts=P[n, z], opp=P[n, 1 - z], entry=g('E'), ei=g('EI'), et=g('ET'), shock=g('S')))

def tcl(x, day):
    """以天為單位的叢集 t：平均每筆 x，標準誤用每天合計"""
    x = np.asarray(x, float); mu = x.mean(); s = pd.Series(x - mu).groupby(np.asarray(day)).sum(); G = len(s)
    return mu, mu / np.sqrt((s**2).sum() * G / (G - 1)) * len(x)
def tday(x, day):
    """另一種：先算每天平均，再做單樣本 t"""
    s = pd.Series(np.asarray(x, float)).groupby(np.asarray(day)).mean(); return s.mean(), s.mean() / s.std(ddof=1) * np.sqrt(len(s))
