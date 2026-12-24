"""1 分K 共用：沿用 R01/verify/v_core.py 的讀檔與價位（快取放自己的暫存夾），另做 [天, 分鐘] 方陣。"""
import os, sys
S = '/tmp/claude-0/s/680973199575/scratchpad/r03_verify_cache/'; os.makedirs(S + 'nb', exist_ok=True)
sys.dont_write_bytecode = True; os.environ['NUMBA_CACHE_DIR'] = S + 'nb'
DEEP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, DEEP + '/R01/verify')
import numpy as np, pandas as pd, numba as nb
import v_core as V
V.CACHE = S
def grid(sym, days):
    """RTH：09:30～15:59（390 分）；ASIA：18:00～次日 02:59（540 分）。回傳 dict：R[o,h,l,c,v]、A[...]，形狀 [天, 分]"""
    f = S + sym + '_grid.npz'
    if not os.path.exists(f):
        d = V.load(sym); ld, m, td = (d[x].to_numpy(np.int64) for x in ('ld', 'm', 'td')); k = np.searchsorted(days, td); out = {}
        for nm, off, n in (('R', 570, 390), ('A', 1080, 540)):
            j = (m - off) % 1440; w = np.flatnonzero((j < n) & ((ld == td) if nm == 'R' else True)); a = np.full((5, len(days), n), np.nan)
            for q, col in enumerate(('open', 'high', 'low', 'close', 'volume')): a[q, k[w], j[w]] = d[col].to_numpy(float)[w]
            out[nm] = a
        np.savez(f, **out)
    return dict(np.load(f))
def data():
    N, E, ds, ok, seg = V.data(); return N, E, ds, ok, seg, grid('NQ', N['days']), grid('ES', N['days'])
def tc(x, day):
    x = np.asarray(x, float); s = pd.Series(x - x.mean()).groupby(np.asarray(day)).sum().to_numpy(); G = len(s)
    return x.mean(), x.mean() * len(x) / np.sqrt((s**2).sum() * G / (G - 1)), len(x)
SEGS = (('S1～S3', (0, 1, 2)), ('S1', (0,)), ('S2', (1,)), ('S3', (2,)), ('S4', (3,)))
