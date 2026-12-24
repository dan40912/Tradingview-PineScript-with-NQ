"""第 4 輪獨立核對共用（K：BTC、ETH 1 分 K）。只依登記文件寫成；沒讀 lib/、exam.py、R04 的程式與輸出。研究用途，不下單。
每個交易日一列、1440 分鐘（第 0 分＝前一天 18:00 美東，930＝09:30，1319＝15:59）。快取放自己的暫存夾。"""
import os, sys
S = '/tmp/claude-0/s/680973199575/scratchpad/r04_verify_cache/'; os.makedirs(S + 'nb', exist_ok=True); sys.dont_write_bytecode = True
os.environ['NUMBA_CACHE_DIR'] = S + 'nb'
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS'): os.environ[k] = '2'
import numpy as np, pandas as pd, numba as nb
RAW = '/tmp/claude-0/s/680973199575/scratchpad/lab/crypto/'; REF = 255.2; COST = 2.4
RO, RC = 930, 1319                                        # 09:30、15:59
QM = np.arange(934, 1050, 5); QA = np.arange(4, 480, 5)   # 檢查點：早盤 09:34…11:29、亞洲 18:04…01:59（收盤那一分鐘）

def grid(sym):
    f = S + sym + '_g.npz'
    if not os.path.exists(f):
        d = pd.read_csv(RAW + sym + '.csv.gz').drop_duplicates('timestamp_utc').sort_values('timestamp_utc', ignore_index=True)
        t = pd.to_datetime(d.timestamp_utc, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None)
        lm = ((t - pd.Timestamp('1970-01-01')) // pd.Timedelta(minutes=1)).to_numpy() + 360
        td = lm // 1440; j = lm % 1440; days = np.unique(td); k = np.searchsorted(days, td)
        G = np.full((5, len(days), 1440), np.nan)
        for q, c in enumerate(('open', 'high', 'low', 'close', 'volume')): G[q, k, j] = d[c].to_numpy(float)
        np.savez(f, days=days, G=G)
    z = np.load(f); return z['days'], z['G']

@nb.njit(cache=True)
def va(l, h, v, B):
    """同 R01 核對版的價值區算法，格子大小 B：整根均分、從最大量往兩邊擴到 70%"""
    a0 = int(np.floor(l.min() / B)); a1 = int(np.floor(h.max() / B)); p = np.zeros(a1 - a0 + 1); seen = np.zeros(a1 - a0 + 1, nb.boolean)
    for i in range(len(l)):
        a = int(np.floor(l[i] / B)); b = int(np.floor(h[i] / B))
        for k in range(a, b + 1): p[k - a0] += v[i] / (b - a + 1); seen[k - a0] = True
    poc = int(np.argmax(p)); lo = hi = poc; acc = p[poc]; tot = p.sum(); n = len(p)
    while acc < 0.70 * tot and (lo > 0 or hi < n - 1):
        lv = p[lo - 1] if lo - 1 >= 0 and seen[lo - 1] else -1.0
        hv = p[hi + 1] if hi + 1 < n and seen[hi + 1] else -1.0
        if hi < n - 1 and (hv > lv or lo == 0): hi += 1; acc += max(0.0, hv)   # lo==0：下面沒了就往上（中間有沒成交的格子時原寫法會卡住）
        else: lo -= 1; acc += max(0.0, lv)
    return (a0 + lo) * B, (a0 + hi + 1) * B

@nb.njit(cache=True)
def nxt(o, j, end):
    """第 j 分鐘起第一根有成交的 K 棒（到 end 為止），沒有＝-1"""
    while j <= end:
        if not np.isnan(o[j]): return j
        j += 1
    return -1

@nb.njit(cache=True)
def sim(o, h, l, c, i, d, tp, sl, be, last):
    """第 i 分鐘開盤進場，到 last 分鐘收盤出場。同一根先看停損；be>0 時浮盈達 be 後停損移到進場價（下一根起算）"""
    e = o[i]; st = -sl; px = e
    for j in range(i, last + 1):
        if np.isnan(o[j]): continue
        lo = l[j] - e if d == 1 else e - h[j]; hi = h[j] - e if d == 1 else e - l[j]
        if lo <= st: return st
        if hi >= tp: return tp
        if be > 0 and hi >= be: st = 0.0
        px = c[j]
    return d * (px - e)

def ff(a): return pd.DataFrame(a).ffill(axis=1).to_numpy()
def load(sym, vabin='當天', exact=False, B0=5.0):
    """回傳 dict：價格方陣、每天價位 L=[VAL,VAH,前高,前低,夜低]、adr、op（09:30 開盤、18:00 開盤）、前收、vwap、暴衝等。
    vabin：價值區格子用『當天』（使用那天的 ADR）或『那天』（價值區那天自己的 ADR）的比例"""
    days, G = grid(sym); o, h, l, c, v = G; n = len(days); R = slice(RO, RC + 1)
    cnt = (~np.isnan(o[:, R])).sum(1); lastm = np.where(cnt > 0, 389 - np.argmax(~np.isnan(o[:, R])[:, ::-1], 1), -1); full = lastm > 209
    import warnings; warnings.simplefilter('ignore')
    H, Lw = np.nanmax(h[:, R], 1), np.nanmin(l[:, R], 1); rg = np.where(full, H - Lw, np.nan)
    adr = np.full(n, np.nan)
    for k in range(n):
        p = rg[:k]; p = p[~np.isnan(p)]
        if len(p) >= 10: adr[k] = p[-10:].mean()
    L = np.full((n, 5), np.nan); pc = np.full(n, np.nan); cr = ff(c[:, R])[:, -1]
    for k in range(1, n):
        a = adr[k] if vabin == '當天' else (adr[k - 1] if vabin == '那天' else REF); q = k - 1
        while q >= 0 and cnt[q] == 0: q -= 1                # 前一天整段停機 → 再往前找
        if np.isnan(a) or q < 0: continue
        g = ~np.isnan(o[q, R]); L[k, 0], L[k, 1] = va(l[q, R][g], h[q, R][g], v[q, R][g], B0 * a / REF)
        L[k, 2], L[k, 3], pc[k] = H[q], Lw[q], cr[q]
    with np.errstate(all='ignore'):
        L[:, 4] = np.nanmin(l[:, :RO], 1)
    op = np.full((n, 2), np.nan)
    for k in range(n):
        for z, (a, b) in enumerate(((RO, RO + 4), (0, 4))):
            i = nxt(o[k], a, b)
            if i >= 0: op[k, z] = o[k, i]
    # 5 分 K 收盤：那 5 分鐘裡最後一筆（exact＝只認最後一分鐘有成交）
    c5 = c.copy() if exact else pd.DataFrame(c).ffill(axis=1, limit=4).to_numpy()
    tpv = np.nan_to_num((h + l + c) / 3 * v); vv = np.nan_to_num(v); vw = np.full((n, 1440), np.nan)
    a = np.cumsum(tpv[:, R], 1); b = np.cumsum(vv[:, R], 1); vw[:, R] = np.where(b > 0, a / np.maximum(b, 1e-12), np.nan)   # 到該分鐘為止
    hm, lm_ = np.full_like(h, np.nan), np.full_like(l, np.nan)
    for a, b in ((0, 540), (RO, RC + 1)):
        hm[:, a:b] = np.fmax.accumulate(h[:, a:b], 1); lm_[:, a:b] = np.fmin.accumulate(l[:, a:b], 1)
    return dict(days=days, o=o, h=h, l=l, c=c, c5=c5, cf=ff(c), vw=vw, hm=hm, lm=lm_, L=L, adr=adr, op=op, pc=pc, cnt=cnt, u=adr / REF)

def dates(days): return pd.to_datetime(days, unit='D')
def tc(x, day):
    """每筆等重、以日期為群"""
    x = np.asarray(x, float); s = pd.Series(x - x.mean()).groupby(np.asarray(day)).sum().to_numpy(); G = len(s)
    return x.mean(), x.mean() * len(x) / np.sqrt((s ** 2).sum() * G / (G - 1)), len(x)
def ci(m, t): return m - 1.96 * abs(m / t), m + 1.96 * abs(m / t)
def quint(x, g):
    """在每個 g 組內把 x 分五等分，回傳組號（NaN＝-1）"""
    s = pd.DataFrame(dict(x=x, g=g)); q = s.groupby('g').x.transform(lambda z: pd.qcut(z, 5, labels=False, duplicates='drop'))
    return np.where(np.isnan(q), -1, s.g * 10 + q).astype(np.int64)
def shuffle(rng, b, ok):
    pm = np.arange(len(b)); w = np.flatnonzero(ok & (b >= 0)); r = rng.permutation(w); s = np.argsort(b[w], kind='stable'); q = np.argsort(b[r], kind='stable')
    pm[w[s]] = r[q]; return pm
def judge(m, t, a, b, size, p=None, extra=True):
    same = a * b > 0 and a * m > 0
    if m > 0 and t >= 3 and same and extra and (p is None or p <= .002): return '支持'
    if m > 0 and t >= 2 and same and (p is None or p <= .05): return '弱支持'
    if m <= 0 or (t < 2 and ci(m, t)[1] < size): return '不支持'
    return '看不出來'
