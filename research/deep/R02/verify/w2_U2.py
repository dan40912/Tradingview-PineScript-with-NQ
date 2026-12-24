"""U2：過關率、出局率（模擬）。每筆＝（淨點、最大浮盈、最大浮虧），來自 S1～S3「每天都做」。"""
from w_core import *
N, E, ds, ok, seg = data(); K, D, I, r = everyday(N, ok, seg, 55, 145); r = r[seg[K] < 3]
pts, mf, ma = r[:, 0].copy(), r[:, 2].copy(), r[:, 3].copy(); print('筆數', len(pts), '未扣成本平均', pts.mean().round(3), '停利/停損/時間 %', [round(100 * (r[:, 1] == i).mean(), 1) for i in (1, 2, 3)])
USD = 2.0

@nb.njit(cache=True)
def acct(seed, runs, cdf, x, f, a, mode, nmax, perday, floatpass):
    """mode>0：固定口數；mode=0：現行公式（4 口；回撤>1/3→2 口、>2/3→1 口）。最高點含浮盈。
    先用這筆的最大浮虧對『進場前的最高點』檢查出局，再更新最高點（單筆高低差 ≤200 點，自己不可能造成 6,000 回撤）。"""
    np.random.seed(seed); P = B = 0; tot = 0.0; used = 0
    for _ in range(runs):
        eq = 0.0; pk = 0.0; day = 0.0; state = 0
        for n in range(nmax):
            if n % perday == 0: day = 0.0
            if day <= -3000: continue
            dd = pk - eq; q = mode if mode > 0 else (4 if dd <= 2000 else (2 if dd <= 4000 else 1))
            j = min(np.searchsorted(cdf, np.random.random(), side='right'), len(x) - 1); k = USD * q
            if pk - (eq - a[j] * k) >= 6000: state = -1; break
            pk = max(pk, eq + f[j] * k)
            if floatpass and eq + f[j] * k >= 9000: state = 1; break
            eq += x[j] * k; day += x[j] * k; pk = max(pk, eq)
            if pk - eq >= 6000: state = -1; break
            if eq >= 9000: state = 1; break
        P += state == 1; B += state == -1; tot += eq; used += n + 1
    return 100 * P / runs, 100 * B / runs, tot / runs, used / runs

def tilt(mu):
    from scipy.optimize import brentq
    f = lambda t: (lambda w: (w * (pts - COST)).sum() / w.sum())(np.exp(t * pts)) - mu
    t = brentq(f, -.1, .1); w = np.exp(t * pts); return np.cumsum(w / w.sum())
U = np.arange(1, len(pts) + 1) / len(pts); R = 40000
for wn, mu in (('沒有優勢 −2.4', -2.4), ('+3', 3.), ('+7', 7.), ('+15', 15.)):
    x = pts - pts.mean() + mu; f2, a2 = np.maximum(mf, x), np.maximum(ma, -x)
    print('\n世界：' + wn)
    for nm, md in (('固定 4 口', 4), ('現行公式', 0), ('固定 2 口', 2), ('固定 6 口', 6)):
        o = [acct(5, R, U, x, f2, a2, md, 250, 1, False), acct(6, R, tilt(mu), pts - COST, mf, ma, md, 250, 1, False), acct(7, R, U, x, f2, a2, md, 250, 1, True), acct(8, R, U, x, f2, a2, md, 250, 4, False)]
        print(f'  {nm}：過關 {o[0][0]:.1f}% 出局 {o[0][1]:.1f}% 未定 {100-o[0][0]-o[0][1]:.1f}%（平均用 {o[0][3]:.0f} 筆）｜用傾斜造世界 {o[1][0]:.1f}/{o[1][1]:.1f}｜浮盈到 9,000 就算過關 {o[2][0]:.1f}/{o[2][1]:.1f}｜一天 4 筆＋單日停 {o[3][0]:.1f}/{o[3][1]:.1f}')
