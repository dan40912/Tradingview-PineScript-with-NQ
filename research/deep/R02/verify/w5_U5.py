"""U5：IB30／2 倍／保本 的順勢突破。真實成績、同一分鐘對照、假價位對調、ES。"""
from w_core import *
N, E, ds, ok, seg = data(); nd = len(ds); FM = np.arange(570, 725)

@nb.njit(cache=True)
def sigs(op, val, vah, pdh, pdl, H, L, C, ok, ib, last, strict):
    """5 分K 收盤分鐘＝574、579…；回傳每天 訊號分鐘（-1 沒有）、方向、IB 中點"""
    n = len(op); q = np.full(n, -1, np.int64); d = np.zeros(n, np.int64); mid = np.full(n, np.nan)
    for k in range(n):
        if not ok[k] or np.isnan(op[k]) or np.isnan(vah[k]): continue
        if op[k] > vah[k] and op[k] > pdh[k]: s = 1
        elif op[k] < val[k] and op[k] < pdl[k]: s = -1
        else: continue
        hi = -np.inf; lo = np.inf
        for j in range(ib):
            if not np.isnan(H[k, j]): hi = max(hi, H[k, j]); lo = min(lo, L[k, j])
        for j in range(4, last - 570 + 1, 5):                # j＝這根 5 分K 的最後一分鐘
            c = C[k, j]
            if np.isnan(c): continue
            if (s == 1 and (c < vah[k] or (not strict and c == vah[k]))) or (s == -1 and (c > val[k] or (not strict and c == val[k]))): break
            if j >= ib and ((s == 1 and c > hi) or (s == -1 and c < lo)): q[k] = j; d[k] = s; mid[k] = (hi + lo) / 2; break
    return q, d, mid

def grid(X):
    I = at(X, N['days'], FM); g = lambda a: np.where(I >= 0, a[np.maximum(I, 0)], np.nan)
    return I, g(X['h']), g(X['l']), g(X['c'])

def trades(X, G, op, lev, okk, lim, R=2.0, be=True, ib=30, last=719, strict=True):
    q, d, mid = sigs(op, *lev, G[1], G[2], G[3], okk, ib, last, strict); k = np.flatnonzero(q >= 0)
    e = G[0][k, q[k]] + 1; g = (X['ld'][e] == N['days'][k]) & (X['m'][e] <= 749); k, e = k[g], e[g]
    sl = np.clip(np.abs(X['o'][e] - mid[k]), *lim); dd = d[k]
    r = run(X, e, dd, R * sl, sl, sl if be else 0.0)
    return pd.DataFrame(dict(day=k, i=e, m=X['m'][e], d=dd, sl=sl, pts=r[:, 0], why=r[:, 1]))

def control(X, t, okk, R=2.0, be=True, pool=False):
    """同一段期間每個可交易日、同一分鐘、同方向、同樣停損停利的平均"""
    um = np.unique(t.m); A = at(X, N['days'], um); out = np.empty(len(t)); sg = np.where(seg < 3, 0, 3) if pool else seg
    for n, (dy, m, d, sl) in enumerate(zip(t.day, t.m, t.d, t.sl)):
        I = A[okk & (sg == sg[dy]), np.searchsorted(um, m)]; I = I[I >= 0]
        out[n] = run(X, I, np.full(len(I), d), R * sl, sl, sl if be else 0.0)[:, 0].mean()
    return out

def show(X, t, okk, cost, nm):
    t = t.copy(); t['ctl'] = control(X, t, okk); t['ctl2'] = control(X, t, okk, pool=True); print('\n' + nm)
    for s, g in SEGS:
        w = t[np.isin(seg[t.day], g)]; x = w.pts - cost
        if len(w) < 3: print(s, len(w)); continue
        print(f'{s} n={len(w)} 勝率(扣成本>0)={100*(x>0).mean():.1f}% 每筆淨={x.mean():+.2f} t={tc(x, w.day)[1]:.2f}｜對照(淨)={w.ctl.mean()-cost:+.2f} 差={tc(w.pts-w.ctl, w.day)[0]:+.2f} t={tc(w.pts-w.ctl, w.day)[1]:.2f}｜S1~S3 合成一段的對照 差={ (w.pts-w.ctl2).mean():+.2f} t={tc(w.pts-w.ctl2, w.day)[1]:.2f}｜停利 {100*(w.why==1).mean():.0f}% 停損 {100*(w.why==2).mean():.0f}% 保本 {100*(w.why==4).mean():.0f}% 時間 {100*(w.why==3).mean():.0f}% 停損中位 {w.sl.median():.1f} 多單 {100*(w.d==1).mean():.0f}%')
    return t

if __name__ == '__main__':
    GN, GE = grid(N), grid(E); on, oe = N['op'][:, 0], E['op'][:, 0]
    LN = [N['L'][:, i] for i in range(4)]; LE = [E['L'][:, i] for i in range(4)]; aN, aE = N['L'][:, 5], E['L'][:, 5]
    t = trades(N, GN, on, LN, ok, (30, 80)); show(N, t, ok, COST, 'NQ IB30 2倍 保本（進場 10:05～12:00）').to_pickle(S + 'u5.pkl')
    for nm, kw in (('最後一根 11:54（進場到 11:55）', dict(last=714)), ('最後一根 12:04（進場到 12:05）', dict(last=724)), ('剛好等於 VAH 也算收回', dict(strict=False)), ('不保本', dict(be=False))):
        u = trades(N, GN, on, LN, ok, (30, 80), **kw); w = u[seg[u.day] < 3]; x = w.pts - COST; print(f'  變化：{nm} S1～S3 n={len(w)} 每筆 {x.mean():+.2f} t={tc(x, w.day)[1]:.2f}')
    ra = aE / aN; g = ok & (seg < 3) & ~np.isnan(ra); rt = ra[g].mean(); print('\nES÷NQ ADR 比例 平均', rt, '中位', np.median(ra[g]), '分段', [round(ra[g & (seg == i)].mean(), 4) for i in range(3)])
    for nm, f in (('平均比例', rt), ('0.19', .19)):
        te = trades(E, GE, oe, LE, ok, (30 * f, 80 * f)); show(E, te, ok, 0.48, f'ES 自己的價位，停損範圍 {30*f:.1f}～{80*f:.1f}（{nm}）')
    # 每天用當天的比例
    q = np.where(np.isnan(ra), rt, ra); lo, hi = 30 * q, 80 * q
    qq, d, mid = sigs(oe, *LE, *GE[1:], ok, 30, 719, True); k = np.flatnonzero(qq >= 0); e = GE[0][k, qq[k]] + 1; sl = np.clip(np.abs(E['o'][e] - mid[k]), lo[k], hi[k]); r = run(E, e, d[k], 2 * sl, sl, sl)[:, 0] - .48
    print('ES 每天用當天的 ADR 比例：', [(s, int(np.isin(seg[k], g).sum()), round(r[np.isin(seg[k], g)].mean(), 2)) for s, g in SEGS])
    # 假價位
    base = ok & (seg < 3) & ~np.isnan(aN) & ~np.isnan(on) & ~np.isnan(LN[0]); rel = [(x - on) / aN for x in LN]
    def adv(lev, okk):
        u = trades(N, GN, on, lev, okk, (30, 80)); r = run(N, u.i, -u.d, 2 * u.sl, u.sl, u.sl)[:, 0]
        a = (u.pts.to_numpy() - r) / 2; return a, u, len(u), u.pts.mean() - COST
    a, u, n0, p0 = adv(LN, base); nS = int(__import__('sys').argv[1]) if len(sys.argv) > 1 else 300
    for sd in (11, 12):
        rng = np.random.default_rng(sd); F = []
        for _ in range(nS):
            pm = np.arange(nd)
            for s in range(3): z = np.flatnonzero(base & (seg == s)); pm[z] = rng.permutation(z)
            f, w, n, p = adv([on + x[pm] * aN for x in rel], base); sg = seg[w.day] < 2
            F.append((f.mean(), n, p, f[sg].mean(), f[~sg].mean()))
        F = np.array(F); sg = seg[u.day] < 2; pv = lambda x, j: (1 + (F[:, j] >= x).sum()) / (nS + 1)
        print(f'\n假價位 seed={sd} {nS} 次：真 方向優勢 {a.mean():+.2f}（{n0} 筆，淨 {p0:+.2f}）假 平均 {F[:,0].mean():+.2f} 標準差 {F[:,0].std():.2f}（{F[:,1].mean():.0f} 筆，淨 {F[:,2].mean():+.2f}）單尾 p={pv(a.mean(),0):.3f}｜淨損益 p={pv(p0,2):.3f}｜S1+S2 p={pv(a[sg].mean(),3):.3f} S3 p={pv(a[~sg].mean(),4):.3f}')
    # 其他讀法
    r = (E['m'] >= 570) & (E['m'] <= 959); ix = np.flatnonzero(r); cut = np.flatnonzero(np.diff(E['ld'][ix])) + 1; va = {}
    for z in np.split(ix, cut): a, b = V.va(E['l'][z] * 4, E['h'][z] * 4, E['v'][z]); va[int(E['ld'][z[0]])] = (a / 4, b / 4)
    dk = np.array(sorted(va)); L2 = np.array([va[int(dk[np.searchsorted(dk, D) - 1])] if D > dk[0] else (np.nan,) * 2 for D in N['days']])
    te = trades(E, GE, oe, [L2[:, 0], L2[:, 1], LE[2], LE[3]], ok, (30 * .19, 80 * .19)); w = te[seg[te.day] < 3]; print('\nES 價值區改用 1.25 點一格：', [(s, int(np.isin(seg[te.day], g).sum()), round((te.pts[np.isin(seg[te.day], g)] - .48).mean(), 2)) for s, g in SEGS], 't', round(tc(w.pts - .48, w.day)[1], 2))
    print('ES 各段：', [(i + 1, int((seg[te.day] == i).sum()), round((te.pts[seg[te.day] == i] - .48).mean(), 2)) for i in range(4)]); w = t[seg[t.day] < 3]
    print('NQ 各段：', [(i + 1, int((seg[t.day] == i).sum()), round((t.pts[seg[t.day] == i] - COST).mean(), 2)) for i in range(4)], '｜多空', [(d, int((w.d == d).sum()), round((w.pts[w.d == d] - COST).mean(), 2)) for d in (1, -1)])
    x = np.sort((w.pts - COST).to_numpy()); print('拿掉最賺的 5 筆後每筆', x[:-5].mean().round(2)); s6 = V.signals(N, E, ok); print('同一天也有六點訊號的筆數', int(w.day.isin(s6.day).sum()), '／', len(w))
