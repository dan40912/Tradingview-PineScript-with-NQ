"""X1：回到區間 8 個組合（BTC、ETH）。55／145 方向優勢、60 分鐘走勢、假價位。用法：y1_X1.py [假價位次數]"""
from y_core import *
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
# 價位順序：VAL、前低（回區＝做多）、VAH、前高（回區＝做空）
@nb.njit(cache=True)
def scan(lev, okd, o, h, l, c, c5, cf, hm, lm, adr, QM, QA, skip5, shock, side):
    """lev[天, 時段, 4]。side=1 回區、-1 離區。回傳 [天, 時段, 價位, 方向, 進場分, 優勢(NQ點), 淨前點數, 60分%ADR]"""
    out = []
    for k in range(len(okd)):
        if not okd[k]: continue
        u = adr[k] / 255.2
        for s in range(2):
            Q = QM if s == 0 else QA; last = 1109 if s == 0 else 539
            for z in range(4):
                L = lev[k, s, z]; d = (1 if z < 2 else -1) * side
                if np.isnan(L): continue
                for q in range(len(Q)):
                    if s == 0 and skip5 and q == 5: continue
                    j = Q[q]; x = c5[k, j]
                    if np.isnan(x): continue
                    if (d == 1 and lm[k, j] < L and x > L) or (d == -1 and hm[k, j] > L and x < L):
                        e = nxt(o[k], j + 1, last)
                        if e < 0: break
                        if shock > 0:
                            mx = 0.0
                            for a in range(max(0, e - 30), e - 5):
                                w = abs(cf[k, a + 5] - cf[k, a])
                                if w > mx: mx = w
                            if mx >= shock * u: break
                        p = sim(o[k], h[k], l[k], c[k], e, d, 55 * u, 145 * u, 0.0, last); r = sim(o[k], h[k], l[k], c[k], e, -d, 55 * u, 145 * u, 0.0, last)
                        out.append((float(k), float(s), float(z), float(d), float(e), (p - r) / 2 / u, p / u, d * (cf[k, e + 59] - o[k, e]) / adr[k] * 100)); break
    return out
def run(X, lev, okd, skip5=True, shock=0.0, side=1):
    r = scan(lev, okd, X['o'], X['h'], X['l'], X['c'], X['c5'], X['cf'], X['hm'], X['lm'], X['adr'], QM, QA, skip5, shock, side); return np.array(r).reshape(-1, 8)
def real(X): L = X['L'][:, [0, 3, 1, 2]]; return np.stack([L, L], 1)
def prep(X):
    X['okd'] = ~np.isnan(X['adr']); X['yr'] = dates(X['days']).year.to_numpy(); X['ref'] = np.c_[X['op'][:, 0], X['op'][:, 1]]
    X['gap'] = (X['ref'] - X['pc'][:, None]) / X['adr'][:, None]; X['rel'] = (real(X) - X['ref'][:, :, None]) / X['adr'][:, None, None]; return X
def fake(X, rng, own=True, bins=None):
    F = np.full_like(X['rel'], np.nan)
    for s in range(2):
        g = X['gap'][:, s if own else 0]; ok = X['okd'] & ~np.isnan(X['rel'][:, s]).any(1) & ~np.isnan(g); pm = shuffle(rng, bins[s] if bins else quint(np.where(ok, g, np.nan), X['yr']), ok)
        w = np.flatnonzero(ok); F[w, s] = X['rel'][pm[w], s] * X['adr'][w, None] + X['ref'][w, s, None]
    return F
def rep(nm, T):
    d = np.concatenate([D for D, _ in T]); t = np.concatenate([x for _, x in T]); y = dates(d).year; H = y <= 2020
    a, b, c = tc(t[:, 5], d), tc(t[H, 5], d[H]), tc(t[~H, 5], d[~H]); w = tc(t[:, 7], d)
    print(f'{nm}：{a[2]} 筆 優勢 {a[0]:+.2f}（t {a[1]:.2f}）｜2017～20 {b[0]:+.2f}（{b[1]:.2f}，{b[2]}）｜2021～23 {c[0]:+.2f}（{c[1]:.2f}，{c[2]}）｜未扣成本 {t[:,6].mean():+.2f}｜60 分 {w[0]:+.2f}%（{w[1]:.2f}）'); return a, b, c
if __name__ == '__main__':
    XX = {s: prep(load(s)) for s in ('BTC', 'ETH')}
    def all_(XX, **kw): return {s: (lambda r: (X['days'][r[:, 0].astype(int)], r))(run(X, real(X), X['okd'], **kw)) for s, X in XX.items()}
    R = all_(XX); M, A, B = rep('X1 主統計（BTC＋ETH）', list(R.values()))
    for s in R: rep('  ' + s, [R[s]])
    for z, n in ((0, '早盤'), (1, '亞洲')): rep('  ' + n, [(d[t[:, 1] == z], t[t[:, 1] == z]) for d, t in R.values()])
    for z, n in enumerate(('VAL多', '前低多', 'VAH空', '前高空')): rep('  ' + n, [(d[t[:, 2] == z], t[t[:, 2] == z]) for d, t in R.values()])
    rep('離區（只報告）', list(all_(XX, side=-1).values()))
    print('--- 換選擇'); rep('10:00 也可進場', list(all_(XX, skip5=False).values())); rep('加暴衝過濾 250 點', list(all_(XX, shock=250.0).values()))
    for n, kw in (('價值區格子用價值區那天的 ADR', dict(vabin='那天')), ('5 分 K 只認最後一分鐘有成交', dict(exact=True)), ('格子加倍（10 點）', dict(B0=10.0)), ('格子減半（2.5 點）', dict(B0=2.5))):
        rep(n, list(all_({s: prep(load(s, **kw)) for s in XX}).values()))
    # 假價位
    real_ = {s: t for s, (_, t) in R.items()}; m0 = np.concatenate(list(real_.values()))[:, 5].mean(); w0 = np.concatenate(list(real_.values()))[:, 7].mean()
    for lab, own, joint in (('各幣各自對調', True, False), ('兩個幣用同一組對調（保留 BTC、ETH 同動）', True, True), ('亞洲也用早盤的跳空分組', False, False)):
        rng = np.random.default_rng(5); F = []
        if joint:                                          # 跳空取兩個幣平均後分組
            bn = []
            for s in range(2):
                ok = np.all([X['okd'] & ~np.isnan(X['rel'][:, s]).any(1) for X in XX.values()], 0); bn.append(quint(np.where(ok, np.mean([X['gap'][:, s] for X in XX.values()], 0), np.nan), XX['BTC']['yr']))
        for i in range(NP):
            tt = []
            for s, X in XX.items(): tt.append(run(X, fake(X, np.random.default_rng((9, i)) if joint else rng, own, bn if joint else None), X['okd']))
            z = [x[:, 5] for x in tt]; q = np.concatenate(tt); F.append((q[:, 5].mean(), len(q), q[:, 7].mean(), z[0].mean(), z[1].mean()))
        F = np.array(F); p = lambda x, j: (1 + (F[:, j] >= x).sum()) / (NP + 1)
        print(f'假價位 {lab} {NP} 次：平均 {F[:,0].mean():+.2f} 標準差 {F[:,0].std():.2f} 筆數 {F[:,1].mean():.0f}，單尾 p={p(m0,0):.3f}｜60 分 真 {w0:+.2f} 假 {F[:,2].mean():+.2f} p={p(w0,2):.3f}｜BTC p={p(real_["BTC"][:,5].mean(),3):.3f} ETH p={p(real_["ETH"][:,5].mean(),4):.3f}', flush=True)
        if lab == '各幣各自對調': P = p(m0, 0)
    print('判定 X1：', judge(M[0], M[1], A[0], B[0], 5, P), '95% 區間', ci(M[0], M[1]))
