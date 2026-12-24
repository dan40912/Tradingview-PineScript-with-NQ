"""第 2 輪獨立核對共用：沿用 R01/verify/v_core.py 的讀資料與六點訊號，出場改成自己寫的通用版。研究用途，不下單。
沒有讀 research/deep/lib/、R02 的程式與輸出。快取放自己的暫存資料夾，不碰別人的檔案。"""
import os, sys
S = '/tmp/claude-0/s/680973199575/scratchpad/r02_verify_cache/'; os.makedirs(S + 'nb', exist_ok=True)
sys.dont_write_bytecode = True; os.environ['NUMBA_CACHE_DIR'] = S + 'nb'
HERE = os.path.dirname(os.path.abspath(__file__)); DEEP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, DEEP + '/R01/verify')
import numpy as np, pandas as pd, numba as nb
import v_core as V
V.CACHE = S; COST = 2.4

@nb.njit(cache=True)
def sim(i, e, d, asia, tp, sl, be, tpfirst, o, h, l, c, m, ld):
    """第 i 根起、成本價 e。同一根先看停損（用這根開始前的停損），再看停利，最後才看要不要保本。
    be>0：浮盈達 be 點後停損移到進場價。tpfirst=False：第 i 根不算停利（限價成交那一分鐘）。
    回傳 點數、原因（1 停利 2 停損 3 時間 4 保本）、最大浮盈、最大浮虧（正數）"""
    n = len(o); j = i; st = -sl; mf = 0.0; ma = 0.0
    while j < n:
        if not asia and (ld[j] != ld[i] or m[j] < 570 or m[j] > 959): return d * (c[j - 1] - e), 3, mf, ma
        lo = l[j] - e if d == 1 else e - h[j]; hi = h[j] - e if d == 1 else e - l[j]
        if lo <= st: return st, (4 if st == 0 else 2), mf, max(ma, -st)
        ma = max(ma, -lo)
        if hi >= tp and (j > i or tpfirst): return tp, 1, tp, ma
        mf = max(mf, min(hi, tp))
        if be > 0 and hi >= be and (j > i or tpfirst): st = 0.0
        if (asia and m[j] >= 179 and m[j] < 1080) or (not asia and m[j] >= 749): return d * (c[j] - e), 3, mf, ma
        j += 1
    return d * (c[n - 1] - e), 3, mf, ma

@nb.njit(cache=True)
def many(I, D, A, TP, SL, BE, o, h, l, c, m, ld):
    r = np.empty((len(I), 4))
    for k in range(len(I)):
        i = I[k]
        if i < 0: r[k, :] = np.nan; continue
        r[k, 0], r[k, 1], r[k, 2], r[k, 3] = sim(i, o[i], D[k], A[k], TP[k], SL[k], BE[k], True, o, h, l, c, m, ld)
    return r

def px(X): return tuple(X[k] for k in ('o', 'h', 'l', 'c', 'm', 'ld'))
def run(X, I, D, tp, sl, be=0.0, asia=False):
    n = len(I); f = lambda x: np.broadcast_to(np.asarray(x, float), n).copy()
    return many(np.asarray(I, np.int64), np.asarray(D, np.int64), np.broadcast_to(np.asarray(asia, bool), n).copy(), f(tp), f(sl), f(be), *px(X))

def data():
    """V.data()，再補上 ES 的原始 K 棒"""
    f = S + 'ES_raw.npz'
    N, E, ds, ok, seg = V.data()
    if not os.path.exists(f):
        d = V.load('ES'); np.savez(f, o=d.open.to_numpy(float), h=d.high.to_numpy(float), l=d.low.to_numpy(float), c=d.close.to_numpy(float), v=d.volume.to_numpy(float), m=d.m.to_numpy(np.int64), ld=d.ld.to_numpy(np.int64), ut=d.ut.to_numpy(np.int64))
    E.update(dict(np.load(f)))
    return N, E, ds, ok, seg

def at(X, days, mins):
    """每天每個分鐘的 K 棒位置（沒有＝-1）：回傳 [天, 分鐘]"""
    k = X['ld'] * 1440 + X['m']; q = np.asarray(days)[:, None] * 1440 + np.asarray(mins)[None, :]
    i = np.searchsorted(k, q); i2 = np.minimum(i, len(k) - 1); return np.where(k[i2] == q, i2, -1)

def tc(x, day):
    """每筆等重，以天叢集的平均與 t"""
    x = np.asarray(x, float); s = pd.Series(x - x.mean()).groupby(np.asarray(day)).sum().to_numpy(); G = len(s)
    return x.mean(), x.mean() * len(x) / np.sqrt((s ** 2).sum() * G / (G - 1))

SEGS = (('S1+S2', (0, 1)), ('S3', (2,)), ('S1～S3', (0, 1, 2)), ('S4', (3,)))
def everyday(N, ok, seg, tp, sl, cache={}):
    """每天都做：可交易日、09:45／10:15／10:45／11:15、多空各一。回傳 day、結果[點、原因、浮盈、浮虧]"""
    k = np.flatnonzero(ok); I = at(N, N['days'][k], [585, 615, 645, 675]); K = np.repeat(k, 8); I = np.repeat(I.ravel(), 2); D = np.tile([1, -1], len(I) // 2)
    g = I >= 0; r = run(N, I[g], D[g], tp, sl); return K[g], D[g], I[g], r
