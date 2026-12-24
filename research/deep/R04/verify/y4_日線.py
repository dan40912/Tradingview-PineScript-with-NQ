"""X4 跳高做多、X5 夜盤累積 126 天、X6 月底再平衡 V1a：13 檔國外股市 ETF 日線。單位：基點。"""
import os, sys
sys.dont_write_bytecode = True
import warnings; warnings.simplefilter('ignore')
import numpy as np, pandas as pd
from scipy.stats import norm
DD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/daily/'
ET = ['EXS1.DE', 'ISF.L', 'CAC.PA', 'CSSMI.SW', '1321.T', '1306.T', '2800.HK', '069500.KS', '0050.TW', 'STW.AX', 'NIFTYBEES.NS', 'XIU.TO', 'BOVA11.SA']; END = '2026-12-22'
def rd(f): return pd.read_csv(DD + f + '.csv.gz', parse_dates=['date']).set_index('date').loc[:END]
YR = {}
def clean(d, union=True, lim=.10, start=None):
    d = d.copy(); d = d.loc[start:] if start else d; o, h, l, c = d.open, d.high, d.low, d.close; pc = c.shift(1); e = 1e-4
    bad = (o <= 0) | (o > h * (1 + e)) | (o < l * (1 - e)) | (c > h * (1 + e)) | (c < l * (1 - e)) | ((o / pc - 1).abs() > .15) | ((c / o - 1).abs() > .15) | o.isna() | c.isna()
    f1, f2 = o == pc, h == l; w = (f1 | f2 | bad) if union else f1.astype(int) + f2.astype(int) + bad.astype(int)
    yr = w.groupby(d.index.year).mean(); d['yok'] = d.index.year.isin(yr.index[yr <= lim]); d['bad'] = bad; d['ok'] = ~bad & d.yok
    rc = c.pct_change(fill_method=None); ra = d.adj.pct_change(fill_method=None); d['tot'] = np.where((d.adj <= 0) | (d.adj.shift(1) <= 0) | ((ra - rc).abs() >= .05) | ra.isna(), rc, ra)
    d['day'] = (c / o - 1).where(d.ok); d['night'] = (d.tot - (c / o - 1)).where(d.ok); d['night2'] = ((1 + d.tot) / (c / o) - 1).where(d.ok)
    d['ph'], d['pl'] = h.where(d.ok).shift(1), l.where(d.ok).shift(1); d['rg'] = (h - l).where(d.ok); YR[id(d)] = yr; return d
def nw(x, L):
    x = np.asarray(x, float); x = x[~np.isnan(x)]; n = len(x); e = x - x.mean(); s = e @ e
    for k in range(1, min(L, n - 1) + 1): s += 2 * (1 - k / (L + 1)) * (e[k:] @ e[:-k])
    return x.mean(), x.mean() / np.sqrt(s) * n, n
def tc(x, day):
    x = np.asarray(x, float); s = pd.Series(x - x.mean()).groupby(np.asarray(day)).sum().to_numpy(); G = len(s); return x.mean(), x.mean() * len(x) / np.sqrt((s ** 2).sum() * G / (G - 1)), len(x)
def judge(m, t, a, b, size, extra=True):
    s = a > 0 and b > 0
    if t >= 3 and s and extra: return '支持'
    if t >= 2 and s: return '弱支持'
    return '不支持' if m <= 0 or (t < 2 and m + 1.96 * abs(m / t) < size) else '看不出來'
CUT = pd.Timestamp('2017-01-01')
def pr(nm, x, f, L=None, show=True):
    """x：Series（索引＝日期）。L：Newey-West 落後期；None＝以日期為群"""
    g = (lambda s: nw(s.sort_index(), L)) if L else (lambda s: tc(s, s.index)); a, b, c = g(x), g(x[x.index < CUT]), g(x[x.index >= CUT])
    if show: print(f'{nm}：{a[0]:+.2f}（t {a[1]:.2f}，{a[2]}）｜～2016 {b[0]:+.2f}（{b[1]:.2f}，{b[2]}）｜2017～ {c[0]:+.2f}（{c[1]:.2f}，{c[2]}）')
    return a, b, c
def avg(r): return pd.concat(r, axis=1).mean(axis=1, skipna=True).dropna()
# ---------- X4
def x4(D, k=.3, side=1, ctrl='全期', minp=10):
    raw, exc = [], []
    for d in D.values():
        adr = d.rg.rolling(10, min_periods=minp).mean().shift(1); ok = d.ok & adr.notna() & d.ph.notna(); trg = d.open + side * k * adr
        hit = (d.high >= trg) if side == 1 else (d.low <= trg); r = (side * (d.close / trg - 1) * 1e4).where(ok & hit)
        out = d.open > d.ph if side == 1 else d.open < d.pl; ins = (d.open <= d.ph) & (d.open >= d.pl)
        if ctrl == '全期': x = r - r[ins].mean()
        else: h = d.index >= CUT; x = r - np.where(h, r[ins & h].mean(), r[ins & ~h].mean())
        raw.append(r[out].dropna()); exc.append(x[out].dropna())
    return pd.concat(exc), pd.concat(raw)
# ---------- X5
def x5(D, L=126, z=.84, miss=.10, nc='night', hist='今天為止'):
    r = {}
    for s, d in D.items():
        n = d[nc]; c = n.rolling(L, min_periods=int(np.ceil(L * (1 - miss)))).sum().shift(1)          # 到昨天為止的夜盤
        h = c if hist == '今天為止' else c.shift(1); q = (c - h.expanding(252).mean()) / h.expanding(252).std()
        g = pd.Series(np.where(q > z, -1., np.where(q < -z, 1., np.nan)), d.index); r[s] = (g * d.day * 1e4).dropna()
    return avg(list(r.values())), r
# ---------- X6
y_ = rd('TNX').close.where(lambda x: x > 0).dropna() / 100
def pos(ix): ym = ix.year * 12 + ix.month; return pd.Series(ym, ix).groupby(ym).cumcount(ascending=False).to_numpy(), ym
def x6sig(d, start=0, stock=False, last=5, lag=0, first=0):
    ix = d.index; y = y_.reindex(ix.union(y_.index)).ffill().shift(lag).reindex(ix); b = (y.shift(1) / 252 - 8 * y.diff()).fillna(0).to_numpy(); r = np.nan_to_num(d.tot.to_numpy()); p, ym = pos(ix); w = np.full(len(ix), np.nan); gs = gb = np.nan
    for i in range(len(ix)):
        new = i and ym[i] != ym[i - 1]
        if new and not start: gs, gb = .6, .4
        gs *= 1 + r[i]; gb *= 1 + (0 if stock else b[i])
        if new and start: gs, gb = .6, .4
        w[i] = gs / (gs + gb)
    w = pd.Series(w, ix); use = (p >= first) & (p < last) & (ym != 2026 * 12 + 12); return (-np.sign(w.shift(1) - .6)).where(use & (w.shift(1).notna())), pd.Series(p, ix)
def x6(D, col='day', keep=None, **kw):
    r = []
    for s, d in D.items():
        g, p = x6sig(d, **kw); x = (g * (d[col] if col != 'tot' else d.tot.where(d.ok)) * 1e4); r.append(x.where(keep(p)) if keep else x)
    return avg([v.dropna().rename(i) for i, v in enumerate(r)]), r
def line6(nm, m, L=5): return pr(nm, m, None, L)
if __name__ == '__main__':
    D = {s: clean(rd('F_' + s)) for s in ET}
    for s, d in D.items(): y = YR[id(d)]; print(s, d.index[0].date(), d.index[-1].date(), len(d), '不用的天', int(d.bad.sum()), '整年不用', [int(z) for z in y.index[y > .1]], f'{d.ok.mean():.2f}')
    alt = {'三種各自計數相加': {s: clean(rd('F_' + s), False) for s in ET}, '不排除任何年份': {s: clean(rd('F_' + s), lim=9) for s in ET}, '年份門檻 5%': {s: clean(rd('F_' + s), lim=.05) for s in ET}, '加拿大也從 2008 起': {s: clean(rd('F_' + s), start='2008-01-01') for s in ET}}
    print('\n### X4'); e, r = x4(D); M, a, b = pr('減對照（主統計）', e, None); R = pr('未減', r, None); print('扣 1 基點後', round(R[0][0] - 1, 2), '判定', judge(M[0], M[1], a[0], b[0], 4, R[0][0] - 1 >= 3), '95% 上限', round(M[0] + 1.96 * M[0] / M[1], 2))
    for n, kw in (('對照分前後段', dict(ctrl='分段')), ('0.2 倍', dict(k=.2)), ('0.4 倍', dict(k=.4)), ('ADR 只要 8 天', dict(minp=8)), ('跳低做空（只報告）', dict(side=-1))): e, r = x4(D, **kw); pr('  ' + n + ' 減對照', e, None); pr('  ' + n + ' 未減', r, None)
    for n, Z in alt.items(): e, r = x4(Z); pr('  ' + n + ' 減對照', e, None)
    e, r = x4(D); m = e.groupby(level=0).mean(); pr('  先每天平均再 t', m, None)
    print('\n### X5'); m, rs = x5(D); M, a, b = pr('主統計（NW126）', m, None, 126); print('判定', judge(M[0], M[1], a[0], b[0], 4), '95% 上限', round(M[0] + 1.96 * abs(M[0] / M[1]), 2)); pr('  NW5', m, None, 5); w = pd.concat(rs.values()); pr('  每檔每天等重、以日期為群', w, None)
    L_ = pd.concat([x[x.index.isin(x.index)] for x in rs.values()])
    for n, kw in (('63 天', dict(L=63)), ('252 天', dict(L=252)), ('夜盤用複利拆', dict(nc='night2')), ('歷史平均不含今天的合計', dict(hist='昨天為止')), ('不准缺', dict(miss=0.)), ('門檻 0', dict(z=0.)), ('門檻 1.28', dict(z=1.28))): pr('  ' + n, x5(D, **kw)[0], None, 126)
    for n, Z in alt.items(): pr('  ' + n, x5(Z)[0], None, 126)
    print('\n### X6'); m, rs = x6(D); M, a, b = line6('主統計（白天，NW5）', m); print('判定', judge(M[0], M[1], a[0], b[0], 4), '95% 上限', round(M[0] + 1.96 * abs(M[0] / M[1]), 2))
    m1, _ = x6(D, stock=True); line6('  只看股票本月漲跌', m1); line6('  收盤到收盤', x6(D, col='tot')[0]); line6('  夜盤', x6(D, col='night')[0]); line6('  只看股票＋收盤到收盤', x6(D, col='tot', stock=True)[0])
    line6('  每月最後一天', x6(D, keep=lambda p: p == 0)[0]); line6('  其餘四天', x6(D, keep=lambda p: p > 0)[0]); line6('  做多日', avg([x.where(x6sig(d)[0] > 0) for x, d in zip(rs, D.values())])); line6('  做空日', avg([x.where(x6sig(d)[0] < 0) for x, d in zip(rs, D.values())]))
    print('  --- 換選擇'); line6('  漂移從當月第一天收盤才開始', x6(D, start=1)[0]); line6('  殖利率再晚一天', x6(D, lag=1)[0]); line6('  最後 4 天', x6(D, last=4)[0]); line6('  最後 3 天', x6(D, last=3)[0]); pr('  每檔每天等重、以日期為群', pd.concat([x.dropna() for x in rs]), None)
    for n, Z in alt.items(): line6('  ' + n, x6(Z)[0])
    line6('  對照：同一規則放在倒數第 6～10 天', x6(D, first=5, last=10)[0]); line6('  對照：倒數第 11～15 天', x6(D, first=10, last=15)[0])
    # 和 SPY 訊號相反的日子
    sp = rd('SPY_adj'); sp['tot'] = sp.adj.pct_change(fill_method=None); g0 = x6sig(sp)[0]; line6('  方向和 SPY 相反的日子', avg([x.where(x6sig(d)[0] * g0.reindex(d.index) < 0) for x, d in zip(rs, D.values())])); line6('  方向和 SPY 相同的日子', avg([x.where(x6sig(d)[0] * g0.reindex(d.index) > 0) for x, d in zip(rs, D.values())]))
    print('  各檔', {s: tuple(np.round(nw(x.dropna(), 5)[:2], 2)) for s, x in zip(D, rs)})
    base = avg([d.day.where(x6sig(d)[1] < 5).mul(1e4) for d in D.values()]); line6('  對照：最後 5 天每天做多', base)
    # NIFTYBEES 的開盤價不可信（2017 年起四成的日子開盤＝最高；2021-03-17 開 183.5、前收 159.8）
    print('\n### 拿掉 NIFTYBEES（事後，資料品質）'); Z = {k: v for k, v in D.items() if k != 'NIFTYBEES.NS'}
    pr('X4 減對照', x4(Z)[0], None); pr('X4 未減', x4(Z)[1], None); pr('X5', x5(Z)[0], None, 126); pr('X5 不排除任何年份', x5({k: v for k, v in alt['不排除任何年份'].items() if k in Z})[0], None, 126); pr('X5 加拿大從 2008', x5({k: v for k, v in alt['加拿大也從 2008 起'].items() if k in Z})[0], None, 126)
    line6('X6 白天', x6(Z)[0]); line6('X6 只看股票', x6(Z, stock=True)[0]); line6('X6 收盤到收盤', x6(Z, col='tot')[0]); line6('X6 每月最後一天', x6(Z, keep=lambda p: p == 0)[0]); line6('X6 其餘四天', x6(Z, keep=lambda p: p > 0)[0]); line6('X6 漂移從當月第一天收盤才開始', x6(Z, start=1)[0]); line6('X6 倒數第 6～10 天', x6(Z, first=5, last=10)[0])
    w = pd.concat([x.dropna() for x in x5(D)[1].values()]); n = x5(D)[1]['NIFTYBEES.NS']; print('X5 NIFTYBEES 單獨', np.round(nw(n, 126), 2), '其他 12 檔各檔 t', {k: round(nw(v, 126)[1], 1) for k, v in x5(Z)[1].items()})
    for k in ('NIFTYBEES.NS', 'XIU.TO', 'EXS1.DE', 'BOVA11.SA'): d = D[k]; d = d[d.ok & (d.index >= '2017')]; print(k, '2017 起 開盤＝最高', f'{(d.open >= d.high * (1 - 1e-6)).mean():.0%}', '白天平均', round(d.day.mean() * 1e4, 1), '夜盤平均', round(d.night.mean() * 1e4, 1), '白天夜盤相關', round(d.day.corr(d.night), 2))
