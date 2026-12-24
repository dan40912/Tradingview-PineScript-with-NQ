"""U3：現行 40／80／160 規則的誤判率、成功率；指數傾斜（主要）與平移（對照）；附 e-value。"""
from w_core import *
from scipy.optimize import brentq
from scipy.special import logsumexp
N, E, ds, ok, seg = data(); s = V.signals(N, E, ok); x = s.pts[seg[s.day] < 3].to_numpy() - COST; x4 = s.pts[seg[s.day] == 3].to_numpy() - COST
print('620 筆淨', len(x), x.mean().round(3), '範圍', x.min(), x.max()); LOOK = ((40, 4.0), (80, 2.9), (160, 2.0)); R = 3000
def tilt(mu):
    f = lambda a: (lambda w: (w * x).sum() / w.sum())(np.exp(a * (x - x.mean()))) - mu
    a = brentq(f, -.2, .2); w = np.exp(a * (x - x.mean())); return w / w.sum()
def lam(lo, hi, k=20): return np.linspace(lo, hi, k + 1)[1:]
L = lam(0, 1 / 150)
def world(Z, nm):
    n = np.arange(1, 321); cs = Z.cumsum(1); c2 = (Z ** 2).cumsum(1); m = cs / n; sd = np.sqrt(np.maximum(c2 - n * m * m, 1e-12) / np.maximum(n - 1, 1)); t = m / sd * np.sqrt(n)
    p = [t[:, k - 1] >= th for k, th in LOOK]; any_ = p[0] | p[1] | p[2]
    W = logsumexp(np.cumsum(np.log1p(np.maximum(Z[:, None, :] * L[None, :, None], -1 + 1e-12)), 2), axis=1) - np.log(len(L)); hit = W >= np.log(40)
    U = np.cumsum(np.log1p(np.maximum(-(Z - 7)[:, None, :] * lam(0, 1 / 48)[None, :, None], -1 + 1e-12)), 2); D = (logsumexp(U, axis=1) - np.log(20)) >= np.log(20)
    print(f'{nm:18s} 平均 {Z.mean():+.2f} 勝率 {100*(Z>0).mean():.1f}%｜現行：40 筆 {100*p[0].mean():.1f}% 80 筆 {100*p[1].mean():.1f}% 160 筆 {100*p[2].mean():.1f}% 任一次通過 {100*any_.mean():.1f}%｜e-value≥40：160 筆前 {100*hit[:,:160].any(1).mean():.1f}% 320 筆前 {100*hit.any(1).mean():.1f}%｜e-value 停止≥20：160 筆前 {100*D[:,:160].any(1).mean():.1f}%')
for sd in (1, 2):
    rng = np.random.default_rng(sd); print('seed', sd)
    for mu in (0, 7, 15): world(rng.choice(x, (R, 320), p=tilt(mu)), f'傾斜 {mu:+d}')
    for mu in (0, 7, 15): world(rng.choice(x, (R, 320)) - x.mean() + mu, f'平移 {mu:+d}')
g = s[seg[s.day] < 3]; x_ = g.groupby('day').pts.apply(lambda v: v.to_numpy() - COST).tolist(); rng = np.random.default_rng(3); w = tilt(0)
# 傾斜到 0，但一次抽一整天（保留同一天同時輸贏）
sz = np.array([len(v) for v in x_]); tot = np.array([v.sum() for v in x_]); f = lambda a: (np.exp(a * tot) * tot).sum()
for mu in (0, 15):
    a = brentq(lambda a: (np.exp(a * (tot - mu * sz)) * (tot - mu * sz)).sum(), -.05, .05); p = np.exp(a * (tot - mu * sz)); p /= p.sum(); Z = np.empty((R, 320))
    for r in range(R): Z[r] = np.concatenate([x_[i] for i in rng.choice(len(x_), 320, p=p)])[:320]
    world(Z, f'傾斜 {mu:+d}（整天抽）')
print('\n現行規則加跑 40,000 次（只算現行規則，±0.1～0.2 個百分點）'); rng = np.random.default_rng(9)
for mu in (0, 7, 15):
    for nm, p, sh in (('傾斜', tilt(mu), 0), ('平移', None, mu - x.mean())):
        h = np.zeros(4); n = 0
        for _ in range(4):
            Z = rng.choice(x, (10000, 160), p=p) + sh; q = np.array([Z[:, :k].mean(1) / Z[:, :k].std(1, ddof=1) * np.sqrt(k) >= th for k, th in LOOK]); h += np.r_[q.mean(1), q.any(0).mean()]
        print(f'  {nm} {mu:+d}：40／80／160 筆 ' + '／'.join(f'{100*v/4:.2f}%' for v in h[:3]) + f' 任一次 {100*h[3]/4:.2f}%')
