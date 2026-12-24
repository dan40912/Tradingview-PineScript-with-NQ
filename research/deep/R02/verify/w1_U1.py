"""U1：振幅預測。係數只用 QQQ 1999～2011，凍結後考 QQQ 2012～2023、NQ S1／S2／S3。"""
from w_core import *
N, E, ds, ok, seg = data(); rd = lambda s: pd.read_csv(f'{DEEP}/daily/{s}.csv.gz', index_col='date').dropna()
vix = np.log(rd('^VIX').close); vd = vix.index.to_numpy()
def feat(d):
    rg = d.high - d.low; y = np.log(rg / d.open); f = pd.DataFrame(index=d.index); f['y'] = y; L = y.shift(1)
    f['m1'] = np.log(rg.rolling(10).mean().shift(1) / d.open); f['m2'] = np.log((rg / d.open).rolling(10).mean().shift(1)); f['m3'] = y.rolling(10).mean().shift(1)
    f['a1'], f['a5'], f['a22'] = L, L.rolling(5).mean(), L.rolling(22).mean()
    k = np.searchsorted(vd, d.index.to_numpy()) - 1; f['v'] = np.where(k >= 0, vix.to_numpy()[np.maximum(k, 0)], np.nan)      # 嚴格早於當天的最後一個 VIX 收盤
    f['g'] = np.log(1 + (d.open - d.close.shift(1)).abs() / rg.rolling(10).mean().shift(1)); return f.replace([np.inf, -np.inf], np.nan)
q = feat(rd('QQQ')); T = q[q.index < '2012'].dropna()
A, B = ['a1', 'a5', 'a22', 'v'], ['a1', 'a5', 'a22', 'v', 'g']; fit = lambda c: np.linalg.lstsq(np.c_[np.ones(len(T)), T[c]], T.y, rcond=None)[0]
bA, bB = fit(A), fit(B); bias = {k: (T.y - T[k]).mean() for k in ('m1', 'm2', 'm3')}; print('估計筆數', len(T), 'A', bA.round(4), 'B', bB.round(4), '現行校正', {k: round(v, 4) for k, v in bias.items()})
def ev(f, nm):
    f = f.dropna(); e = lambda p: (f.y - p).abs()
    r = {k + '校正': e(f[k] + bias[k]) for k in bias}; r['m1未校正'] = e(f.m1); r['A'] = e(bA[0] + f[A] @ bA[1:]); r['B'] = e(bB[0] + f[B] @ bB[1:]); m0 = r['m1校正']
    print(f'{nm} n={len(f)} 現行={m0.mean():.4f} A={r["A"].mean():.4f}（少 {100*(1-r["A"].mean()/m0.mean()):.1f}%）B={r["B"].mean():.4f}（少 {100*(1-r["B"].mean()/m0.mean()):.1f}%）｜其他現行算法：先除開盤再平均 {r["m2校正"].mean():.4f}、log 平均 {r["m3校正"].mean():.4f}、未校正 {r["m1未校正"].mean():.4f}')
ev(q[q.index < '2012'], 'QQQ 1999～2011（估計段）'); ev(q[(q.index >= '2012') & (q.index < '2024')], 'QQQ 2012～2023'); ev(q[q.index >= '2024'], 'QQQ 2024～26')
r = (N['m'] >= 570) & (N['m'] <= 959); w = pd.DataFrame({k: N[k][r] for k in ('ld', 'o', 'h', 'l', 'c', 'm')}); g = w.groupby('ld'); d = pd.DataFrame(dict(open=g.o.first(), high=g.h.max(), low=g.l.min(), close=g.c.last(), last=g.m.last()))
d.index = [str(pd.Timestamp('1970-01-01') + pd.Timedelta(days=int(x)))[:10] for x in d.index]; tr = set(ds[ok]); sg = dict(zip(ds, seg))
for nm, dd in (('歷史只用完整日（13:00 後收盤）', d[d['last'] - 570 > 209]), ('歷史用全部盤中日', d)):
    f = feat(dd); f = f[[x in tr for x in f.index]]; s = np.array([sg[x] for x in f.index]); print('\nNQ，' + nm)
    for i, n in enumerate(('S1', 'S2', 'S3', 'S4')): ev(f[s == i], n)
    h = dd.reindex(f.index)['last'].to_numpy() >= 955; print('只考收滿 16:00 的日子'); [ev(f[(s == i) & h], n) for i, n in enumerate(('S1', 'S2', 'S3'))]
