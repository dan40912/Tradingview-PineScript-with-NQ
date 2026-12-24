"""U7：12 檔 ETF 日線 D1、D5，每天把 12 檔平均成一個數字。"""
from w_core import *
T = 'XLK XLF XLE XLV XLI XLY XLP XLU XLB EWJ EWG EWU'.split()
def rd(s): return pd.read_csv(f'{DEEP}/daily/{s}.csv.gz', index_col='date').dropna()
PER = (('1999～2011', '1999', '2012'), ('2012～2023', '2012', '2024'), ('1999～2023', '1999', '2024'), ('2024～26', '2024', '2099'))
def feats(s):
    d = rd(s); rg = d.high - d.low; adr = rg.rolling(10).mean().shift(1); adr = adr.where(adr > 0); d['x'] = (d.close - d.open) / adr
    ph, pl, pc = d.high.shift(1), d.low.shift(1), d.close.shift(1); d['d1'] = np.where(d.open > ph, -1, np.where(d.open < pl, 1, 0)); d['d5'] = (ph > pl) & ((pc - pl) <= 0.2 * (ph - pl)); d['bad'] = (d.open > d.high + 1e-6) | (d.open < d.low - 1e-6) | (rg <= 0)
    d['same'] = d.open == pc
    return d.dropna(subset=['x'])
def t1(v): v = v.dropna(); return f'{100*v.mean():+.2f}% t={v.mean()/v.std(ddof=1)*np.sqrt(len(v)):+.2f} 天={len(v)}'
D = {s: feats(s) for s in T}
for s in T: d = D[s]; w = d[(d.index >= '1999') & (d.index < '2024')]; print(s, d.index[0], len(w), '開盤在高低外或零振幅', int(w.bad.sum()), '開盤=前收', int(w.same.sum()), end='｜')
print()
for dm in ('該區間平均', '1999～2023 平均', '不減'):
    print(f'\n[減去：{dm}]（% ADR）')
    for nm, a, b in PER:
        r1, r5 = {}, {}
        for s in T:
            w = D[s]; f = w[(w.index >= a) & (w.index < b)]; z = w[(w.index >= '1999') & (w.index < '2024')]
            mu = {'該區間平均': f.x.mean(), '1999～2023 平均': z.x.mean(), '不減': 0.0}[dm]; y = f.x - mu
            r1[s] = (f.d1 * y)[f.d1 != 0]; r5[s] = y[f.d5]
        A, B = pd.DataFrame(r1), pd.DataFrame(r5)
        k = lambda M: int((M.mean() > 0).sum())
        print(f'{nm}  D1 {t1(A.mean(axis=1))}（{k(A)}/12 檔為正）｜D5 {t1(B.mean(axis=1))}（{k(B)}/12）')
print('\n[D1 早期為什麼那麼強：開盤價可信嗎]（減該區間平均）')
Q = {s: feats(s) for s in ('SPY', 'QQQ')}; sp = Q['SPY'].d1
for a, b in (('1999', '2003'), ('2003', '2009'), ('2009', '2012'), ('2012', '2024')):
    r = {'全部': {}, 'SPY 同方向也超出': {}, 'SPY 沒有超出': {}}
    for s in T:
        w = D[s]; f = w[(w.index >= a) & (w.index < b)]; y = (f.d1 * (f.x - f.x.mean()))[f.d1 != 0]; z = sp.reindex(y.index); same = z == f.d1.reindex(y.index)
        r['全部'][s] = y; r['SPY 同方向也超出'][s] = y[same]; r['SPY 沒有超出'][s] = y[z == 0]
    q = lambda s: (lambda f: t1((f.d1 * (f.x - f.x.mean()))[f.d1 != 0]))(Q[s][(Q[s].index >= a) & (Q[s].index < b)])
    print(f'{a}～{int(b)-1}  ' + '｜'.join(f'{k} {t1(pd.DataFrame(v).mean(axis=1))}' for k, v in r.items()) + f'｜對照 SPY {q("SPY")}、QQQ {q("QQQ")}｜開盤價剛好＝當天最高或最低 {100*np.mean([((D[s].open==D[s].high)|(D[s].open==D[s].low))[(D[s].index>=a)&(D[s].index<b)].mean() for s in T]):.0f}%')
