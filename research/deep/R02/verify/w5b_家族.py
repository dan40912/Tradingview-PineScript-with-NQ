"""U5 補充（沒被要求，順手做）：24 種合併的假價位 p。登記沒寫怎麼合併，兩種都算：24 種平均、24 種裡最大的 t。"""
from w5_U5 import *
G = grid(N); on = N['op'][:, 0]; aN = N['L'][:, 5]; LN = [N['L'][:, i] for i in range(4)]; base = ok & (seg < 3) & ~np.isnan(aN) & ~np.isnan(on) & ~np.isnan(LN[0]); rel = [(x - on) / aN for x in LN]
FAM = [(ib, R, be) for ib in (15, 30, 60) for R in (1, 1.5, 2, 3) for be in (True, False)]
def fam(lev):
    a, z = [], []
    for ib in (15, 30, 60):
        u = trades(N, G, on, lev, base, (30, 80), ib=ib)
        for R in (1, 1.5, 2, 3):
            for be in (True, False):
                f = lambda d: run(N, u.i, d, R * u.sl, u.sl, u.sl if be else 0.0)[:, 0]; x = (f(u.d) - f(-u.d)) / 2; a.append(x.mean()); z.append(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))
    return np.array(a), np.array(z)
a0, z0 = fam(LN); rng = np.random.default_rng(21); F = []
for _ in range(300):
    pm = np.arange(nd)
    for s in range(3): q = np.flatnonzero(base & (seg == s)); pm[q] = rng.permutation(q)
    F.append(fam([on + x[pm] * aN for x in rel]))
A = np.array([f[0] for f in F]); Z = np.array([f[1] for f in F]); p = lambda v, w: (1 + (w >= v).sum()) / 301
for i, k in enumerate(FAM): print(k, f'方向優勢 {a0[i]:+.2f} 單獨 p={p(a0[i], A[:, i]):.3f}', end='｜' if i % 4 < 3 else '\n')
print(f'24 種平均：真 {a0.mean():+.2f} 假 {A.mean():+.2f} p={p(a0.mean(), A.mean(1)):.3f}｜最大 t：真 {z0.max():.2f} 假中位 {np.median(Z.max(1)):.2f} p={p(z0.max(), Z.max(1)):.3f}')
