"""核對 4（T3 假價位）：同段內把（價位−參考價）÷ADR 在日子之間對調，乘回當天 ADR，整套規則重跑。用法：v3_T3.py 次數 種子"""
import sys, time
from v_core import *
R = int(sys.argv[1]) if len(sys.argv) > 1 else 300; seed = int(sys.argv[2]) if len(sys.argv) > 2 else 680973
N, E, ds, ok, seg = data()
def rel(D):
    L, op, a = D['L'], D['op'], D['L'][:, 5:6]
    return np.c_[(L[:, :5] - op[:, :1]) / a, (L[:, [0, 3]] - op[:, 1:]) / a]
rN, rE = rel(N), rel(E)
use = ok & ~np.isnan(rN).any(1) & ~np.isnan(rE).any(1)
print('可對調日 S1..S4', [int((use & (seg == i)).sum()) for i in range(4)], '排除', ds[ok & ~use].tolist())
GRP = [[0, 1], [2], [3], [4], [5], [6]]         # VAL/VAH 一起；前高；前低；夜低；亞洲 VAL；亞洲前低
def fake(rng, indep, rnd=False):
    nN, nE = np.full(rN.shape, np.nan), np.full(rE.shape, np.nan)
    for sg in range(4):
        w = np.flatnonzero(use & (seg == sg)); p = rng.permutation(w)
        for g in GRP:
            if indep: p = rng.permutation(w)
            nN[np.ix_(w, g)] = rN[np.ix_(p, g)]; nE[np.ix_(w, g)] = rE[np.ix_(p, g)]
    f = []
    for D, r in ((N, nN), (E, nE)):
        ref = np.c_[np.repeat(D['op'][:, :1], 5, 1), np.repeat(D['op'][:, 1:], 2, 1)]; x = ref + r * D['L'][:, 5:6]
        f.append(np.round(x * 4) / 4 if rnd else x)
    return f
def stat(s):
    s = s[seg[s.day] < 3]; e = (s.pts - s.opp) / 2; r = [e.mean(), len(s), s.pts.mean()]
    for k in range(6): r += [e[s.kd == k].mean(), int((s.kd == k).sum())]
    S3 = seg[s.day] == 2
    return r + [e[~S3].mean(), e[S3].mean()]
cols = ['優勢', '筆數', '每筆點數'] + [x for k in KINDS for x in (k, k + '筆數')] + ['S1+S2優勢', 'S3優勢']
real = pd.Series(stat(signals(N, E, use)), cols)
print('真（全部 620 筆，含沒有 ADR 的日子）優勢 %.2f' % stat(signals(N, E, ok))[0])
for tag, indep, rnd in (('一天一組：全部價位一起換', False, False), ('各價位各自換', True, False), ('一起換＋四捨五入到 0.25', False, True)):
    rng = np.random.default_rng(seed); t0 = time.time()
    F = pd.DataFrame([stat(signals(N, E, use, *fake(rng, indep, rnd))) for _ in range(R)], columns=cols)
    F.to_pickle(CACHE + f'fake_{int(indep)}{int(rnd)}_{R}_{seed}.pkl')
    print(f'\n{tag}，{R} 次，{time.time()-t0:.0f} 秒')
    for c in ['優勢', '每筆點數', '筆數', 'S1+S2優勢', 'S3優勢'] + KINDS:
        p = (1 + (F[c] >= real[c]).sum()) / (1 + R)
        print(f'  {c:8s} 真 {real[c]:+8.2f} 假平均 {F[c].mean():+8.2f} 標準差 {F[c].std():.2f} 95%位 {F[c].quantile(.95):+.2f} 單尾p={p:.3f}' + (f"  筆數 真{real[c+'筆數']:.0f} 假{F[c+'筆數'].mean():.0f}" if c in KINDS else ''))
