"""核對 5（T5 的 D1、D5）：QQQ 日線。資料用 curl 另外抓：v4_T5.py <Yahoo chart JSON 路徑>"""
import sys, json, numpy as np, pandas as pd
r = json.load(open(sys.argv[1]))['chart']['result'][0]; q = r['indicators']['quote'][0]
d = pd.DataFrame({k: q[k] for k in ('open', 'high', 'low', 'close')}, dtype=float)
d.index = pd.to_datetime(np.array(r['timestamp']) + r['meta']['gmtoffset'], unit='s').strftime('%Y-%m-%d'); n0 = len(d); d = d.dropna()
print('日數', n0, '去空值', len(d), d.index[0], d.index[-1], '重複', d.index.duplicated().sum(), '開盤超出高低範圍', int(((d.open > d.high + .005) | (d.open < d.low - .005)).sum()))
rg = d.high - d.low; adr = rg.rolling(10).mean().shift(1)
d['x'] = (d.close - d.open) / adr; ph, pl, pc = d.high.shift(1), d.low.shift(1), d.close.shift(1)
d['d1'] = np.where(d.open > ph, -1, np.where(d.open < pl, 1, 0)); d['d5'] = ((pc - pl) / (ph - pl) <= 0.2)
d = d.dropna(subset=['x', 'd1'])
def t(v): return f'{v.mean()*100:+.2f}% ADR t={v.mean()/v.std(ddof=1)*np.sqrt(len(v)):.2f} n={len(v)}'
def welch(a, b): return (a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))
for nm, a, b in (('1999～2023', '1999', '2024'), ('1999～2011', '1999', '2012'), ('2012～2023', '2012', '2024'), ('2024 以後', '2024', '2099')):
    w = d[(d.index >= a) & (d.index < b)]; mu = w.x.mean(); print(f'\n{nm} 全部日子 {t(w.x)}')
    g = w[w.d1 != 0]
    print('  D1 反向做、減全部日子平均', t(g.d1 * (g.x - mu)), '｜不減平均', t(g.d1 * g.x))
    print('     開高於前高（做空）', t(-(g.x - mu)[g.d1 == -1]), '｜開低於前低（做多）', t((g.x - mu)[g.d1 == 1]))
    k = w[w.d5]; print('  D5 減全部日子平均', t(k.x - mu), '｜不減平均', t(k.x), f'｜對其他日子 Welch t={welch(k.x, w.x[~w.d5]):.2f}')
