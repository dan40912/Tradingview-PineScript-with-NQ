"""V1a、V1b、V2、V3、V5 與 Holm。單位：基點。"""
from x_daily import *
S, Q = D['SPY'], D['QQQ']; idx = S.index
y = (TNX.reindex(idx.union(TNX.index)).ffill().reindex(idx)) / 100
def bond(mode='登記'):
    dy = y.diff(); return y.shift(1) / 252 - 8 * dy if mode == '登記' else (y / 252 - 8 * dy if mode == '當天殖利率' else (y.shift(1) / 252 - 8 * dy + 0.5 * 80 * dy**2))
def v1a(rb, last=5, off=0, incl_partial=False, start=0):
    """off=1：最後一天不算，往前數 5 天；start=1：漂移從當月第一個交易日收盤才開始"""
    rs = S.tot.to_numpy(); b = rb.to_numpy(); ym = idx.year * 12 + idx.month; w = np.full(len(idx), np.nan); gs = gb = np.nan
    for i in range(len(idx)):
        if i and ym[i] != ym[i - 1] and start == 0: gs, gb = .6, .4
        gs, gb = gs * (1 + rs[i]), gb * (1 + b[i])
        if i and ym[i] != ym[i - 1] and start == 1: gs, gb = .6, .4
        w[i] = gs / (gs + gb)
    w = pd.Series(w, idx); pos = pd.Series(ym, idx).groupby(ym).cumcount(ascending=False)
    use = (pos >= off) & (pos < last + off)
    if not incl_partial: use &= ~((idx.year == 2026) & (idx.month == 12))      # 資料只到 12-22，這個月的最後 5 天還沒到
    return (-np.sign(w.shift(1) - .6)).where(use), w
def v1b(rb, st='1993-02-01', reset='今天收盤', tol=(.005, .01, .015, .02, .025)):
    rs = S.tot.to_numpy(); b = rb.to_numpy(); i0 = idx.searchsorted(pd.Timestamp(st)); vote = np.zeros(len(idx)); cnt = np.zeros(len(idx))
    for t in tol:
        w = .6                                            # 起始日前一天收盤＝60/40
        for i in range(i0, len(idx)):
            hit = abs(w - .6) > t + 1e-12
            if hit: vote[i] -= np.sign(w - .6); cnt[i] += 1
            w0 = .6 if (hit and reset == '今天開盤前') else w
            w = w0 * (1 + rs[i]) / (w0 * (1 + rs[i]) + (1 - w0) * (1 + b[i]))
            if hit and reset == '今天收盤': w = .6
    d = pd.Series(np.sign(vote), idx); return d.where(d != 0), cnt
def strat(d, col='day'): return both(d * S[col] * 1e4, d * Q[col].reindex(idx) * 1e4), d * S[col] * 1e4, d * Q[col].reindex(idx) * 1e4
def rep(nm, d):
    m, s, q = strat(d); print(f'\n### {nm}\n合併 {line(m)}\nSPY {line(s)}\nQQQ {line(q)}')
    print('夜盤（合併，相減）', line(strat(d, 'night')[0])); print('夜盤 SPY', line(strat(d, 'night')[1])); print('夜盤 QQQ', line(strat(d, 'night')[2]))
    print('做多日', line(m[d > 0])); print('做空日', line(m[d < 0])); return m
if __name__ == '__main__':
    base = both(S.day * 1e4, Q.day.reindex(idx) * 1e4); print('每天白天做多（對照）', line(base))
    rb = bond(); da, w = v1a(rb); db, cnt = v1b(rb)
    A = rep('V1a 月底版', da); B = rep('V1b 門檻版（1993 起跑、今天收盤調回）', db)
    print('\n### V1 換讀法（合併白天）')
    for n, x in (('債券用當天殖利率當利息', bond('當天')if 0 else bond('當天殖利率')), ('債券加凸性', bond('凸性'))):
        print('V1a', n, line(strat(v1a(x)[0])[0])); print('V1b', n, line(strat(v1b(x)[0])[0]))
    print('V1a 不含月底最後一天、往前數 5 天', line(strat(v1a(rb, off=1)[0])[0]))
    print('V1a 漂移從當月第一天收盤才開始', line(strat(v1a(rb, start=1)[0])[0]))
    print('V1a 含未完的 2026-12', line(strat(v1a(rb, incl_partial=True)[0])[0]))
    print('V1a 最後 4／3 天', line(strat(v1a(rb, last=4)[0])[0]), '\n   ', line(strat(v1a(rb, last=3)[0])[0]))
    for st, rs in (('1999-01-04', '今天收盤'), ('1999-03-10', '今天收盤'), ('1993-02-01', '今天開盤前'), ('1999-01-04', '今天開盤前')): print('V1b 起跑', st, rs, line(strat(v1b(rb, st, rs)[0])[0]))
    # V2
    def v2(L, today=False, own1999=False, nc='night'):
        r = {}
        for k in D:
            n = D[k][nc]; n = n.loc['1999':] if own1999 else n
            s = n.rolling(L).sum(); s = s if today else s.shift(1)
            h = s.expanding(252).mean().shift(1); g = -np.sign(s - h); r[k] = (g * D[k].day * 1e4).dropna()
        return both(r['SPY'], r['QQQ']), r
    print('\n### V2')
    for L in (63, 21, 252): m, r = v2(L); print(L, '合併', line(m, 63)); print('   SPY', line(r['SPY'], 63)); print('   QQQ', line(r['QQQ'], 63))
    C, rC = v2(63)
    print('63 用 NW5', line(C)); print('63 今晚夜盤也算', line(v2(63, True)[0], 63)); print('63 SPY 也從 1999 起', line(v2(63, own1999=True)[0], 63)); print('63 夜盤用複利拆', line(v2(63, nc='night2')[0], 63))
    # V3
    S3 = {'2005～2011': ('2005-01-01', '2011-12-31'), '2012～2023': SEG['2012～2023'], '2005～2023': ('2005-01-01', '2023-12-31'), '2024～2026-12': SEG['2024～2026-12']}
    def v3(zero='算跌', nc='night'):
        r = {}; f = None
        for k in ('QQQ', 'SPY'):
            d = D[k]; a, b = d.day.shift(1), d[nc]; ok = a.notna() & b.notna()
            if zero == '不算': ok &= (a != 0) & (b != 0)
            c = ((a > 0) * 2 + (b > 0) * 1).where(ok)
            if f is None: g = (d.day * 1e4).loc['1999':'2004'].groupby(c); f = np.sign(g.mean()); info = [(('昨漲' if j >= 2 else '昨跌') + ('夜漲' if j % 2 else '夜跌'), round(g.mean()[j], 2), int(g.count()[j]), '多' if f[j] > 0 else '空') for j in (3, 2, 1, 0)]
            r[k] = (c.map(f) * d.day * 1e4).dropna()
        return both(r['SPY'], r['QQQ']), r, info
    print('\n### V3'); E3, rE, info = v3(); print(info); print('合併', line(E3, 5, S3)); print('SPY', line(rE['SPY'], 5, S3)); print('QQQ', line(rE['QQQ'], 5, S3))
    for z, n in (('不算', 'night'), ('算跌', 'night2')): m, r, i = v3(z, n); print('換', z, n, i, line(m, 5, S3))
    # V5
    def v5(k, ctrl='分段', edge=False):
        raw, exc = {}, {}
        for s in D:
            d = D[s]; up, dn = d.open + k * d.adr, d.open - k * d.adr
            L = ((d.close / up - 1) * 1e4).where(d.high >= up); H = ((1 - d.close / dn) * 1e4).where(d.low <= dn)
            hi, lo = d.open > d.ph, d.open < d.pl; ins = ~hi & ~lo & d.adr.notna() & d.ph.notna()
            if edge: ins &= (d.open < d.ph) & (d.open > d.pl)
            R = L.where(hi).fillna(H.where(lo)); X = pd.Series(np.nan, d.index)
            ps = [SEG['1999～2011'], SEG['2012～2023'], SEG['2024～2026-12']] if ctrl == '分段' else [SEG['1999～2023'], SEG['2024～2026-12']]
            for a, b in ps:
                j = slice(a, b); X.loc[j] = (L - L[ins].loc[j].mean()).where(hi).fillna((H - H[ins].loc[j].mean()).where(lo)).loc[j]
            raw[s], exc[s] = R.dropna(), X.dropna()
        return both(raw['SPY'], raw['QQQ']), both(exc['SPY'], exc['QQQ']), raw, exc
    print('\n### V5')
    for k in (.3, .2, .4):
        R, X, r, x = v5(k); print(k, '減對照', line(X)); print('   未減', line(R))
        for s in ('SPY', 'QQQ'): print('  ', s, '減對照', line(x[s])); print('  ', s, '未減', line(r[s]))
    print('0.3 對照整段 1999～2023 合算', line(v5(.3, '整段')[1]))
    R5, X5, r5, x5 = v5(.3)
    # Holm
    rows = {'V1a': (A, None, strat(da), S3 and SEG, 5), 'V1b': (B, None, strat(db), SEG, 5), 'V2': (C, None, (C, rC['SPY'], rC['QQQ']), SEG, 63), 'V3': (E3, None, (E3, rE['SPY'], rE['QQQ']), S3, 5), 'V5': (X5, R5, (X5, x5['SPY'], x5['QQQ']), SEG, 5)}
    out = []
    for n, (m, raw, tr, sg, L) in rows.items():
        k = list(sg); a, b, c = (nw(m.loc[slice(*sg[z])], L) for z in k[:3]); net = nw((m if raw is None else raw).loc[slice(*sg[k[2]])])[0] - 1
        sy = [nw(z.loc[slice(*sg[k[2]])])[0] for z in tr[1:]]; out.append([n, c[0], c[1], norm.sf(c[1]), a[0], b[0], net, *sy])
    o = pd.DataFrame(out, columns='題 合併 t p 前半 後半 扣成本 SPY QQQ'.split()).sort_values('p'); o['Holm'] = np.minimum(1, np.maximum.accumulate(o.p * np.arange(5, 0, -1)))
    def j(r):
        if r.Holm < .05 and min(r.前半, r.後半, r.SPY, r.QQQ) > 0 and r.扣成本 >= 3: return '候選'
        return '淘汰' if (r.合併 <= 1 or r.前半 * r.後半 < 0) else '證據不足'
    o['判定'] = o.apply(j, axis=1); print('\n### Holm\n', o.round(4).to_string(index=False))
