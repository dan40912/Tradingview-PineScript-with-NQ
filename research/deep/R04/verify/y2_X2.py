"""X2：凍結考試三題搬到 BTC、ETH：六點合併、I2 v1、順勢突破 IB30。用法：y2_X2.py 假價位次數 [只跑第幾種對調 0/1/2；不給＝三種都跑＋換選擇]"""
from y_core import *
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 200
KD = ['I2', '前高空', '前低多', '亞洲前低多', '亞洲VAL多', '早盤夜低多']
@nb.njit(cache=True)
def shock(cf, e):
    mx = 0.0
    for a in range(max(0, e - 30), e - 5):
        w = abs(cf[a + 5] - cf[a])
        if w > mx: mx = w
    return mx
@nb.njit(cache=True)
def first_low(c5, lm, lev, Q, skip5):
    for q in range(len(Q)):
        if skip5 and q == 5: continue
        if lm[Q[q]] < lev and c5[Q[q]] > lev: return q
    return -1
@nb.njit(cache=True)
def six(NL, EL, okd, op, o, h, l, c, c5, cf, vw, hm, lm, adr, vr, ec5, elm, QM, QA, shk, sync, vwm):
    """NL／EL（另一個幣）每天 [VAL, VAH, 前高, 前低, 夜低, 亞洲VAL, 亞洲前低]。sync：0 不看另一個幣、1 同時或更早、2 一定要更早。
    vwm：0 不看 VWAP、1 進場價比到前一分鐘為止的 VWAP、2 訊號收盤價比 VWAP"""
    out = []
    for k in range(len(okd)):
        if not okd[k]: continue
        u = adr[k] / 255.2; cand = [(0, 0, 0)]; cand.pop(); val, vah, pdh, pdl, onl, aval, apdl = NL[k]
        if not np.isnan(val) and not np.isnan(op[k]):
            d = -1 if op[k] > vah else (1 if op[k] < val else 0); cnt = 0
            if d != 0:
                for q in range(24):
                    x = c5[k, QM[q]]
                    if np.isnan(x): continue
                    cnt = cnt + 1 if val <= x <= vah else 0
                    if cnt >= 2:
                        if q != 5: cand.append((0, QM[q], d))
                        break
        for q in range(24):
            j = QM[q]
            if q != 5 and hm[k, j] > pdh and c5[k, j] < pdh:
                cand.append((1, j, -1)); break
        q = first_low(c5[k], lm[k], pdl, QM, True)
        if q >= 0: cand.append((2, QM[q], 1))
        for kd, lev, elev in ((3, apdl, EL[k, 6]), (4, aval, EL[k, 5])):
            q = first_low(c5[k], lm[k], lev, QA, False)
            if q < 0: continue
            e = first_low(ec5[k], elm[k], elev, QA, False)
            if sync == 0 or 0 <= e <= q - (sync - 1): cand.append((kd, QA[q], 1))
        q = first_low(c5[k], lm[k], onl, QM, True)
        if q >= 0 and vr[k] >= 1.2:
            e = first_low(ec5[k], elm[k], EL[k, 4], QM, True)
            if sync == 0 or 0 <= e <= q - (sync - 1): cand.append((5, QM[q], 1))
        for kd, j, d in cand:
            asia = kd == 3 or kd == 4; last = 539 if asia else 1109; e = nxt(o[k], j + 1, last)
            if e < 0 or (shk > 0 and shock(cf[k], e) >= shk * u): continue
            if (kd == 1 or kd == 2) and vwm > 0 and not (d * ((o[k, e] if vwm == 1 else c5[k, j]) - vw[k, e - 1]) > 0): continue
            p = sim(o[k], h[k], l[k], c[k], e, d, 55 * u, 145 * u, 0.0, last); r = sim(o[k], h[k], l[k], c[k], e, -d, 55 * u, 145 * u, 0.0, last)
            out.append((float(k), float(kd), float(d), float(e), p / u, (p - r) / 2 / u, 0.0))
    return out
@nb.njit(cache=True)
def ib30(NL, okd, op, o, h, l, c, c5, adr, lo_, hi_, last, raw):
    """順勢突破 IB30：停損＝IB 中點，距離限 lo_～hi_ 點（×比例）；停利 2 倍；浮盈 1 倍後保本；12:29 出場"""
    out = []
    for k in range(len(okd)):
        if not okd[k]: continue
        val, vah, pdh, pdl = NL[k, 0], NL[k, 1], NL[k, 2], NL[k, 3]; u = adr[k] / 255.2
        if np.isnan(val) or np.isnan(op[k]): continue
        d = 1 if (op[k] > vah and op[k] > pdh) else (-1 if (op[k] < val and op[k] < pdl) else 0)
        if d == 0: continue
        H = -np.inf; L = np.inf
        for j in range(930, 960):
            if not np.isnan(h[k, j]): H = max(H, h[k, j]); L = min(L, l[k, j])
        for j in range(934, last + 1, 5):
            x = c5[k, j]
            if np.isnan(x): continue
            if (d == 1 and x < vah) or (d == -1 and x > val): break
            if j >= 960 and ((d == 1 and x > H) or (d == -1 and x < L)):
                e = nxt(o[k], j + 1, 1109)
                if e < 0: break
                sl = abs(o[k, e] - (H + L) / 2); w = 1.0 if raw else u; sl = min(max(sl, lo_ * w), hi_ * w)
                p = sim(o[k], h[k], l[k], c[k], e, d, 2 * sl, sl, sl, 1109); r = sim(o[k], h[k], l[k], c[k], e, -d, 2 * sl, sl, sl, 1109)
                out.append((float(k), 6.0, float(d), float(e), p / u, (p - r) / 2 / u, sl / u)); break
    return out
def prep(X, minh=60, win=252):
    a = X['adr']; X['okd'] = ~np.isnan(a); X['vr'] = a / pd.Series(a).rolling(win, min_periods=minh).median().shift(1).to_numpy(); X['vr'][np.isnan(X['vr'])] = 0
    L = X['L']; X['lev'] = np.c_[L, L[:, 0], L[:, 3]]; X['yr'] = dates(X['days']).year.to_numpy(); r = np.repeat(X['op'], [5, 2], 1); X['refs'] = r
    X['rel'] = (X['lev'] - r) / a[:, None]; X['gap'] = (X['op'] - X['pc'][:, None]) / a[:, None]; return X
def both(X, E, LX, LE, sync=1, vwm=1, shk=250.0, lim=(30., 80.), last=1079, raw=False):
    a = six(LX, LE, X['okd'], X['op'][:, 0], X['o'], X['h'], X['l'], X['c'], X['c5'], X['cf'], X['vw'], X['hm'], X['lm'], X['adr'], X['vr'], E['c5'], E['lm'], QM, QA, shk, sync, vwm)
    b = ib30(LX, X['okd'], X['op'][:, 0], X['o'], X['h'], X['l'], X['c'], X['c5'], X['adr'], lim[0], lim[1], last, raw)
    r = np.array(a + b).reshape(-1, 7); return np.c_[r, X['days'][r[:, 0].astype(int)]]
def fake(XX, rng, joint=False, one=False):
    """整組價位在同一年、跳空五等分內對調。one：早盤和亞洲用同一次對調；另一個幣跟著換成同一天的價位"""
    pm = {}
    for s, X in XX.items():
        g0 = np.mean([Z['gap'] for Z in XX.values()], 0) if joint else X['gap']; ps = []
        for z in range(2):
            ok = np.all([Z['okd'] & ~np.isnan(Z['rel'][:, :5] if z == 0 else Z['rel'][:, 5:]).any(1) for Z in XX.values()], 0) & ~np.isnan(g0[:, z])
            ps.append((shuffle(rng, quint(np.where(ok, g0[:, z], np.nan), X['yr']), ok), ok))
        pm[s] = [ps[0], ps[0]] if one else ps
        if joint: pm = {t: pm[s] for t in XX}; break
    def lv(X, P):
        F = np.full_like(X['lev'], np.nan)
        for (p, ok), c in zip(P, (slice(0, 5), slice(5, 7))): w = np.flatnonzero(ok); F[w, c] = X['rel'][p[w], c] * X['adr'][w, None] + X['refs'][w, c]
        return F
    return {(t, s): lv(XX[t], pm[s]) for s in XX for t in XX}   # 考 s 時，兩個幣都用 s 的對調
SET = {'六點合併': lambda t: t[:, 1] < 6, 'I2 v1': lambda t: t[:, 1] == 0, '順勢突破 IB30': lambda t: t[:, 1] == 6}
def rep(nm, t, show=True):
    d = t[:, 7]; H = dates(d).year <= 2020; n = tc(t[:, 4] - COST, d); a = tc(t[:, 5], d); b = tc(t[H, 5], d[H]); c = tc(t[~H, 5], d[~H])
    if show: print(f'{nm}：{a[2]} 筆 淨 {n[0]:+.2f}（t {n[1]:.2f}）優勢 {a[0]:+.2f}（t {a[1]:.2f}）｜2017～20 {b[0]:+.2f}（{b[1]:.2f}，{b[2]}）｜2021～23 {c[0]:+.2f}（{c[1]:.2f}，{c[2]}）')
    return n, a, b, c
if __name__ == '__main__':
    OT = {'BTC': 'ETH', 'ETH': 'BTC'}
    def build(pk={}, **kw): return {s: prep(load(s, **kw), **pk) for s in OT}
    def go(XX, **kw): return {s: both(XX[s], XX[OT[s]], XX[s]['lev'], XX[OT[s]]['lev'], **kw) for s in OT}
    XX = build(); R = go(XX); RR = np.concatenate(list(R.values())); J = {}
    for n, f in SET.items():
        J[n] = rep(n + '（合併）', RR[f(RR)])
        for s in R: rep('   ' + s, R[s][f(R[s])])
    print('六點各自：'); [rep('   ' + k, RR[RR[:, 1] == i]) for i, k in enumerate(KD)]
    y = dates(RR[:, 7]).year; print('各年淨點：', {n: {int(z): round((RR[f(RR) & (y == z), 4] - COST).mean(), 1) for z in np.unique(y)} for n, f in SET.items()})
    if len(sys.argv) < 3:
        print('--- 換選擇')
        def alt(nm, r):
            t = np.concatenate(list(r.values())); print(nm, end='：'); [print(f'{n} {len(t[f(t)])} 筆 淨 {x[0][0]:+.2f} 優勢 {x[1][0]:+.2f}（{x[1][1]:.2f}）半 {x[2][0]:+.1f}/{x[3][0]:+.1f}', end='｜') for n, f in SET.items() for x in [rep('', t[f(t)], False)]]; print()
        alt('價值區格子用價值區那天的 ADR', go(build(vabin='那天'))); alt('格子減半', go(build(B0=2.5))); alt('格子加倍', go(build(B0=10.0))); alt('5 分 K 只認最後一分鐘有成交', go(build(exact=True)))
        alt('不看另一個幣', go(XX, sync=0)); alt('另一個幣一定要更早', go(XX, sync=2)); alt('不看 VWAP', go(XX, vwm=0)); alt('VWAP 用訊號收盤價比', go(XX, vwm=2)); alt('不套暴衝過濾', go(XX, shk=0.0)); alt('波動和滿 252 天的中位數比', go(build(dict(minh=252)))); alt('波動和前 120 天中位數比', go(build(dict(minh=20, win=120))))
        Z = build(); [Z[s].update(vr=Z[s]['u'] * 0 + 9) for s in Z]; alt('早盤夜低不看波動', go(Z))
        alt('停損範圍不設上下限', go(XX, lim=(0., 1e9))); alt('停損範圍 20～120', go(XX, lim=(20., 120.))); alt('停損範圍 30～80 直接用美元、不縮放', go(XX, raw=True)); alt('IB30 最晚 12:05 進場', go(XX, last=1084))
    def stat(t): return [(t[f(t), 5].mean(), f(t).sum(), t[f(t), 4].mean() - COST) for f in SET.values()]
    m = stat(RR); ms = {s: stat(R[s]) for s in R}
    for lab, kw in [('各幣各自對調', {}), ('兩個幣同一組對調', dict(joint=True)), ('早盤亞洲同一次對調', dict(one=True))][slice(None) if len(sys.argv) < 3 else slice(int(sys.argv[2]), int(sys.argv[2]) + 1)]:
        rng = np.random.default_rng(21); F = []; FS = {s: [] for s in OT}
        for _ in range(NP):
            L = fake(XX, rng, **kw); r = {s: both(XX[s], XX[OT[s]], L[s, s], L[OT[s], s]) for s in OT}; F.append(stat(np.concatenate(list(r.values())))); [FS[s].append(stat(r[s])) for s in OT]
        F = np.array(F); FS = {s: np.array(v) for s, v in FS.items()}; pv = lambda x, a: (1 + (a >= x).sum()) / (NP + 1)
        for i, n in enumerate(SET):
            p = pv(m[i][0], F[:, i, 0]); print(f'假價位 {lab} {NP} 次 {n}：真 {m[i][0]:+.2f} 假 {F[:,i,0].mean():+.2f}（標準差 {F[:,i,0].std():.2f}，{F[:,i,1].mean():.0f} 筆）p={p:.3f}｜淨點 p={pv(m[i][2], F[:,i,2]):.3f}｜' + ' '.join(f'{s} p={pv(ms[s][i][0], FS[s][:,i,0]):.3f}' for s in OT), flush=True)
            if not kw: j = J[n]; print('   判定', n, judge(j[1][0], j[1][1], j[2][0], j[3][0], 5, p, j[0][0] > 0), '95% 區間', np.round(ci(j[1][0], j[1][1]), 2))
