"""V6：前 5 天同一個半小時的平均方向，今天照做。單位：點，未扣成本。"""
from x_core import *
import warnings; warnings.filterwarnings('ignore')
N, E, ds, ok, seg, gn, ge = data()
def run(g, how='前5個交易日', unit='點', only=None):
    o, c = g['R'][0], g['R'][3]; n = len(ds); full = ~np.isnan(c[:, 385:]).all(axis=1)      # 沒有提早收盤
    op = np.array([[o[k, 30*b] for b in range(13)] for k in range(n)]); cl = np.array([[c[k, 30*b+29] for b in range(13)] for k in range(n)])
    r = cl - op; u = r / op if unit == '%' else r; has = full if how == '前5個交易日' else ok; r2 = np.where(has[:, None], u, np.nan); out = []
    ix = np.flatnonzero(has)
    for z in range(5, len(ix)):
        k = ix[z]
        if not ok[k]: continue
        d = np.sign(r2[ix[z-5:z]].mean(axis=0)); x = d * r[k]
        for b in range(13):
            if d[b] != 0 and not np.isnan(x[b]): out.append((k, b, x[b], d[b]))
    return pd.DataFrame(out, columns=['k', 'b', 'x', 'd'])
for nm, g, cost in (('NQ', gn, 2.4), ('ES', ge, .48)):
    for how, unit in (('前5個交易日', '點'), ('前5個可交易日', '點'), ('前5個交易日', '%')):
        t = run(g, how, unit); print(nm, how, '方向用' + unit, '｜'.join(f'{s} {tc(q.x, q.k)[0]:+.2f}（t {tc(q.x, q.k)[1]:.2f}，{len(q)}）' for s, z in SEGS for q in [t[np.isin(seg[t.k], z)]]))
    t = run(g); t = t[seg[t.k] < 3]; print('  每個半小時', {f'{9+(b+1)//2}:{"30" if b%2==0 else "00"}': (round(q.x.mean(), 1), round(tc(q.x, q.k)[1], 1)) for b, q in t.groupby('b')}); print('  多', tc(t.x[t.d > 0], t.k[t.d > 0]), '空', tc(t.x[t.d < 0], t.k[t.d < 0]))
