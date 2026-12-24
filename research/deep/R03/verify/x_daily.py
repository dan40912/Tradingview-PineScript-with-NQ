"""第 3 輪獨立核對：日線共用（讀檔、報酬、Newey-West t）。只依登記文件寫成，沒讀 lib/ 與 R03 的程式、輸出。研究用途，不下單。"""
import os, sys
sys.dont_write_bytecode = True
for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'NUMBA_NUM_THREADS'): os.environ.setdefault(k, '2')
import numpy as np, pandas as pd
from scipy.stats import norm
DD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/daily/'
def rd(f): return pd.read_csv(DD + f + '.csv.gz', parse_dates=['date']).set_index('date')
SPY, QQQ = rd('SPY_adj'), rd('QQQ_adj'); TNX = rd('TNX').close; VIX = rd('^VIX').close
def prep(d):
    d = d.copy(); d['day'] = d.close / d.open - 1; d['tot'] = d.adj.pct_change(fill_method=None)
    d['night'] = d.tot - d.day                              # 登記：含息收盤到收盤「扣掉」白天那段（相減）
    d['night2'] = (1 + d.tot) / (1 + d.day) - 1            # 另一種：複利拆開
    d['rng'] = d.high - d.low; d['adr'] = d.rng.rolling(10).mean().shift(1)
    d['ph'], d['pl'], d['pc'] = d.high.shift(1), d.low.shift(1), d.close.shift(1); return d
D = {'SPY': prep(SPY), 'QQQ': prep(QQQ)}
SEG = {'1999～2011': ('1999-01-01', '2011-12-31'), '2012～2023': ('2012-01-01', '2023-12-31'), '1999～2023': ('1999-01-01', '2023-12-31'), '2024～2026-12': ('2024-01-01', '2026-12-31')}
def nw(x, L=5):
    """平均與 Newey-West t（Bartlett 權重，落後 L 期；只把有訊號的日子接起來）"""
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x)
    if n < 3: return np.nan, np.nan, n
    e = x - x.mean(); s = e @ e
    for k in range(1, min(L, n - 1) + 1): s += 2 * (1 - k / (L + 1)) * (e[k:] @ e[:-k])
    return x.mean(), x.mean() / np.sqrt(s) * n, n
def both(a, b):
    """SPY、QQQ 每天平均成一個數字；只有一檔有資料就用那一檔"""
    return pd.concat([a, b], axis=1).mean(axis=1, skipna=True)
def line(x, L=5, segs=SEG):
    r = []
    for s, (a, b) in segs.items(): m, t, n = nw(x.loc[a:b].dropna(), L); r.append(f'{s} {m:+.2f}（t {t:.2f}，{n}）')
    return '｜'.join(r)
