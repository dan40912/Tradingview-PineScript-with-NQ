"""V7：回到區間 8 個組合，第一次突破價位那一分鐘放量或縮量，60 分鐘走勢差多少（% ADR）。"""
from x_core import *
import sys, warnings; warnings.filterwarnings('ignore')
N, E, ds, ok, seg, gn, ge = data(); NP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
QM = np.arange(4, 120, 5); QA = np.arange(4, 480, 5)
def ff(a): return pd.DataFrame(a).ffill(axis=1).to_numpy()
def vr(v, need=10):
    """當分鐘量 ÷ 前 20 個交易日同一分鐘平均"""
    p = pd.DataFrame(v); return (p / p.shift(1).rolling(20, min_periods=need).mean()).to_numpy()
def prep(X, g):
    L = X['L']; r = {}; cl = ff(g['R'][3])[:, -1]; pc = pd.Series(cl).ffill().shift(1).to_numpy()
    for nm, z in (('R', 0), ('A', 1)):
        o, h, l, c, v = g[nm]; r[nm] = dict(o=o, h=h, l=l, c=c, cf=ff(c), vr=vr(v), ref=X['op'][:, z], pc=pc)
    r['adr'] = L[:, 5]; r['lev'] = L[:, [0, 3, 1, 2]]; return r                     # VAL、前低（做多）；VAH、前高（做空）
@nb.njit(cache=True)
def scan(lev, days, o, h, l, c, cf, vr, adr, Q, skip5, shock):
    out = []
    for k in days:
        for z in range(4):
            L = lev[k, z]; d = 1 if z < 2 else -1
            if np.isnan(L) or np.isnan(adr[k]): continue
            j0 = -1; e = -1; j = 0
            for q in range(len(Q)):
                while j <= Q[q]:
                    if j0 < 0 and ((d == 1 and l[k, j] < L) or (d == -1 and h[k, j] > L)): j0 = j
                    j += 1
                if j0 < 0 or (skip5 and q == 5): continue
                if d * (c[k, Q[q]] - L) > 0: e = Q[q] + 1; break
            if e < 0: continue
            if shock > 0:
                mx = 0.0
                for a in range(max(0, e - 30), e - 5): mx = max(mx, abs(cf[k, a + 5] - cf[k, a]) if not np.isnan(cf[k, a]) else 0.0)
                if mx >= shock * adr[k]: continue
            en = o[k, e]
            if np.isnan(en) or np.isnan(cf[k, e + 59]) or np.isnan(vr[k, j0]): continue
            out.append((float(k), float(z), d * (cf[k, e + 59] - en) / adr[k] * 100, vr[k, j0], float(j0), float(e)))
    return out
def allt(P, levR, levA, days, shock):
    r = []
    for nm, lev, Q, sk in (('R', levR, QM, True), ('A', levA, QA, False)):
        g = P[nm]; t = np.array(scan(lev, days, g['o'], g['h'], g['l'], g['c'], g['cf'], g['vr'], P['adr'], Q, sk, shock)).reshape(-1, 6); r.append(np.c_[t, np.full(len(t), nm == 'A')])
    return np.concatenate(r)
def split(t):
    hi = np.zeros(len(t), bool)
    for a in (0, 1): m = t[:, 6] == a; hi[m] = t[m, 3] > np.median(t[m, 3])
    return hi
def stat(t): hi = split(t); return t[hi, 2].mean() - t[~hi, 2].mean()
def fake(P, days, rng, near=True):
    out = []
    for nm in 'RA':
        g = P[nm]; rel = (P['lev'] - g['ref'][:, None]) / P['adr'][:, None]; good = days[~np.isnan(rel[days]).any(axis=1) & ~np.isnan(g['pc'][days])]; new = np.full_like(rel, np.nan)
        gap = (g['ref'] - g['pc']) / P['adr']
        for s in (0, 1, 2):
            w = good[seg[good] == s]; b = pd.qcut(gap[w], 5, labels=False) if near else np.zeros(len(w))
            for q in np.unique(b): u = w[b == q]; new[u] = rel[rng.permutation(u)]
        out.append(new * P['adr'][:, None] + g['ref'][:, None])
    return out
for nm, X, g in (('NQ', N, gn), ('ES', E, ge)):
    P = prep(X, g); days = np.flatnonzero(ok & (seg < 3)); d4 = np.flatnonzero(ok & (seg == 3))
    for lab, sh in (('暴衝過濾（NQ 250 點；ES 按 ADR 換算）', 250 / np.nanmean(N['L'][days, 5]) if nm == 'ES' else -250), ('不過濾', 0)):
        if sh < 0:                                         # NQ 用固定 250 點
            Pa = P['adr']; tt = allt(P, P['lev'], P['lev'], days, 0); 
            f = lambda t, P=P: t[[max([abs(P['A' if r[6] else 'R']['cf'][int(r[0]), a+5] - P['A' if r[6] else 'R']['cf'][int(r[0]), a]) for a in range(max(0, int(r[5])-30), int(r[5])-5)] + [0]) < 250 for r in t]]
            t = f(tt)
        else: f = lambda t: t; t = allt(P, P['lev'], P['lev'], days, sh)
        hi = split(t); a, b = tc(t[hi, 2], t[hi, 0]), tc(t[~hi, 2], t[~hi, 0]); x = np.where(hi, 1, 0)
        print(f'\n{nm} {lab}：放量 {a[0]:+.2f}（t {a[1]:.2f}，{a[2]}）縮量 {b[0]:+.2f}（t {b[1]:.2f}，{b[2]}）差 {a[0]-b[0]:+.2f}；中位數 早 {np.median(t[t[:,6]==0,3]):.2f} 亞 {np.median(t[t[:,6]==1,3]):.2f}')
        for s, z in (('S1', 0), ('S2', 1), ('S3', 2)): m = seg[t[:, 0].astype(int)] == z; print('  ', s, f'差 {t[hi&m,2].mean()-t[~hi&m,2].mean():+.2f}', end='')
        for s, z in (('早盤', 0), ('亞洲', 1)): m = t[:, 6] == z; print('  ', s, f'放 {t[hi&m,2].mean():+.2f}（{(hi&m).sum()}）縮 {t[~hi&m,2].mean():+.2f}（{(~hi&m).sum()}）', end='')
        m0 = t[:, 4] > 0; q = t[m0]; print('\n   只算開盤後才突破的', len(q), f'{stat(q):+.2f}')
        if NP:
            rng = np.random.default_rng(3); r = []; cnt = []
            for near in (True, False):
                fk = []
                for _ in range(NP if near else NP // 3): lr, la = fake(P, days, rng, near); u = f(allt(P, lr, la, days, max(sh, 0))); fk.append(stat(u)); cnt.append(len(u))
                fk = np.array(fk); s0 = a[0] - b[0]; print('   假價位', '跳空五等分內對調' if near else '同段隨便對調', f'平均 {fk.mean():+.2f} 標準差 {fk.std():.2f} 單尾 p（真≥假）{(1+(fk>=s0).sum())/(1+len(fk)):.3f} 筆數 {np.mean(cnt):.0f}')
