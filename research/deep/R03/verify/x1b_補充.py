"""V1、V5 的補充檢查：合併方式、是不是只是「跌深反彈」、是不是集中在 2008、月底是否特別。單位：基點。"""
import importlib
from x_daily import *
X = importlib.import_module('x1_方向題'); S, Q, idx = X.S, X.Q, X.idx
rb = X.bond(); da, w = X.v1a(rb); db, _ = X.v1b(rb); pool = lambda a, b: pd.concat([a.dropna(), b.dropna()]).sort_index()
def tc(x):                                                  # 每筆等重、以天叢集
    g = (x - x.mean()).groupby(level=0).sum(); return x.mean(), x.mean() * len(x) / np.sqrt((g**2).sum() * len(g) / (len(g) - 1)), len(x)
def lc(x): return '｜'.join(f'{s} {tc(x.loc[a:b])[0]:+.2f}（t {tc(x.loc[a:b])[1]:.2f}，{len(x.loc[a:b])}）' for s, (a, b) in SEG.items())
print('## V5 合併方式（0.3）'); D3 = D
def v5(k):
    raw, exc = {}, {}
    for s in D:
        d = D[s]; up, dn = d.open + k * d.adr, d.open - k * d.adr; L = ((d.close / up - 1) * 1e4).where(d.high >= up); H = ((1 - d.close / dn) * 1e4).where(d.low <= dn)
        hi, lo = d.open > d.ph, d.open < d.pl; ins = ~hi & ~lo & d.adr.notna(); R = L.where(hi).fillna(H.where(lo)); Y = pd.Series(np.nan, d.index)
        for a, b in (SEG['1999～2011'], SEG['2012～2023'], SEG['2024～2026-12']):
            j = slice(a, b); Y.loc[j] = (L - L[ins].loc[j].mean()).where(hi).fillna((H - H[ins].loc[j].mean()).where(lo)).loc[j]
        raw[s], exc[s] = R, Y
    return raw, exc
for k in (.3, .2, .4):
    r, e = v5(k); print(k, '每筆等重 減對照', lc(pool(e['SPY'], e['QQQ']))); print('   未減', lc(pool(r['SPY'], r['QQQ'])))
r, e = v5(.3); two = pd.concat([e['SPY'], e['QQQ']], axis=1).loc['1999':'2023']; n = two.notna().sum(axis=1)
print('兩檔都進場的日子', nw(two[n == 2].mean(axis=1)), '只有一檔進場的日子', nw(two[n == 1].mean(axis=1))); print('沒進場那檔當 0', line(two.fillna(0).mean(axis=1)[n > 0]))
for s in D:
    d = D[s]; k = .3; up, dn = d.open + k * d.adr, d.open - k * d.adr; hi, lo = d.open > d.ph, d.open < d.pl
    print(s, '多', nw(r[s][hi].loc['1999':'2023'].dropna()), '空', nw(r[s][lo].loc['1999':'2023'].dropna()))
print('\n## V1 是不是只是反轉、是不是集中在少數年')
m1, m2 = X.strat(da)[0], X.strat(db)[0]
for n, m in (('V1a', m1), ('V1b', m2)):
    z = m.dropna(); print(n, '拿掉 2000-03～2002-12 與 2008-09～2009-06', line(z[~(((z.index >= '2000-03') & (z.index < '2003-01')) | ((z.index >= '2008-09') & (z.index < '2009-07')))]))
    y = z.loc['1999':'2023']; print('   中位數', round(y.median(), 2), '賺的比例', round((y > 0).mean(), 3), '去頭尾各 1%', round(y[(y > y.quantile(.01)) & (y < y.quantile(.99))].mean(), 2)); a = z.groupby(z.index.year).mean(); print('   每年', a.round(1).to_dict())
r5 = -np.sign(S.adj / S.adj.shift(5) - 1).shift(1); r1 = -np.sign(S.tot).shift(1); r21 = -np.sign(S.adj / S.adj.shift(21) - 1).shift(1)
for n, x in (('前 1 天反著做', r1), ('前 5 天反著做', r5), ('前 21 天反著做', r21)):
    print(n, '全部日子', line(X.strat(x)[0])); print('   V1b 有訊號的日子', line(X.strat(x.where(db.notna()))[0])); print('   方向和 V1b 相同比例', round((x == db)[db.notna()].mean(), 3))
# 同樣規則放在月中
def win(lo, hi):
    ym = pd.Series(idx.year * 12 + idx.month, idx); p = ym.groupby(ym).cumcount(ascending=False); return (-np.sign(w.shift(1) - .6)).where((p >= lo) & (p < hi))
for a, b in ((0, 5), (5, 10), (10, 15), (15, 23)): print(f'V1a 規則放在倒數第 {a+1}～{b} 天', line(X.strat(win(a, b))[0]))
o = both(S.day * 1e4, Q.day.reindex(idx) * 1e4)
print('V1a 減去「每天做多」同方向同段平均'); 
for n, d, m in (('V1a', da, m1), ('V1b', db, m2)):
    y = pd.Series(np.nan, idx)
    for a, b in (SEG['1999～2011'], SEG['2012～2023'], SEG['2024～2026-12']): y.loc[a:b] = (m - d * o.loc[a:b].mean()).loc[a:b]
    print(n, line(y))
print('\n## V1b：同樣是「昨天大漲跌後反著做」，有沒有碰到再平衡門檻差在哪裡')
rv = S.tot.rolling(20).std().shift(1); g = X.strat(r1)[0]; hit = db.notna()
for a, b in ((0, .005), (.005, .01), (.01, .015), (.015, .02), (.02, 1)):
    q = (S.tot.shift(1).abs() >= a) & (S.tot.shift(1).abs() < b); print(f'昨天 SPY 漲跌 {a*100:.1f}～{b*100:.1f}%：有訊號', *[round(float(v), 2) for v in nw(g[q & hit].loc['1999':'2023'].dropna())], '｜沒訊號', *[round(float(v), 2) for v in nw(g[q & ~hit].loc['1999':'2023'].dropna())])
print('\n## V1 的 t 換算法（1999～2023）')
for n, d, m in (('V1a', da, m1), ('V1b', db, m2)):
    z = m.loc['1999':'2023'].dropna(); g = (z - z.mean()).groupby(z.index.year * 12 + z.index.month).sum(); c = m.loc['1999':'2023'].fillna(0).to_numpy(); hit = m.loc['1999':'2023'].notna().to_numpy(); e = np.where(hit, c - z.mean(), 0); s = e @ e
    for k in range(1, 6): s += 2 * (1 - k / 6) * (e[k:] @ e[:-k])
    print(n, '不修正', round(nw(z, 0)[1], 2), 'NW5 接起來', round(nw(z, 5)[1], 2), 'NW5 用真實日曆間隔', round(z.sum() / np.sqrt(s), 2), '以月叢集', round(z.sum() / np.sqrt((g**2).sum() * len(g) / (len(g) - 1)), 2), '｜2012～2023 以月叢集', end=' ')
    z = z.loc['2012':]; g = (z - z.mean()).groupby(z.index.year * 12 + z.index.month).sum(); print(round(z.sum() / np.sqrt((g**2).sum() * len(g) / (len(g) - 1)), 2))
