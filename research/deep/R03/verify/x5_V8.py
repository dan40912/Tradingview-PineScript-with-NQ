"""V8：45 種口數規則。每筆＝S1～S3「每天都做」（淨點平移、最大浮盈、最大浮虧），一天一筆、最多 250 筆，所有規則用同一串亂數。"""
import os, sys
from x_core import *
sys.path.insert(0, DEEP + '/R02/verify'); import w_core as WC
WC.S = S; V.CACHE = S; N, E, ds, ok, seg = V.data()
RAW = {k: N[k] for k in ('o', 'h', 'l', 'c', 'm', 'ld')}
K, Dd, I, r = WC.everyday(N, ok, seg, 55, 145); r = r[seg[K] < 3]; pts, mf, ma = r[:, 0], r[:, 2], r[:, 3]
@nb.njit(cache=True)
def size(base, dds, tg, eq, dd, rnd):
    q = float(base)
    if dds == 1: q *= 1.0 if dd <= 2000 else (.5 if dd <= 4000 else .25)
    elif dds == 2: q = base - (base - 1) * min(dd / 6000, 1.0)      # 回撤 0 → 基準口數，回撤 6,000 → 1 口
    elif dds == 3: q = base * max(0.0, 1 - dd / 6000)               # 別種寫法：按剩餘空間比例，最少 1 口
    if tg == 1: q *= 1.0 if eq < 4500 else (.5 if eq < 7000 else .25)
    elif tg == 2: q *= 1.0 if eq < 6000 else .5
    if rnd == 0: q = np.floor(q + .5 + 1e-9)
    elif rnd == 1: q = np.floor(q + 1e-9)
    return max(1.0, q)
@nb.njit(cache=True)
def acct(seed, runs, x, f, a, base, dds, tg, rnd, order, perday):
    """order=0：先用這筆最大浮虧對進場前最高點檢查，再更新最高點；1：先浮盈後浮虧（保守）。過關看收盤損益。"""
    np.random.seed(seed); P = B = Z = 0; tot = 0.0; n0 = len(x); U = np.empty(250, np.int64)
    for _ in range(runs):
        for n in range(250): U[n] = np.random.randint(0, n0)
        eq = pk = day = 0.0; st = 0; deep = False
        for n in range(250):
            if n % perday == 0: day = 0.0
            if day <= -3000: continue
            j = U[n]; k = 2.0 * size(base, dds, tg, eq, pk - eq, rnd)
            if order == 1: pk = max(pk, eq + f[j] * k)
            low = pk - (eq - a[j] * k)
            if low >= 5000: deep = True
            if low >= 6000: st = -1; eq -= a[j] * k; break
            pk = max(pk, eq + f[j] * k); eq += x[j] * k; day += x[j] * k; pk = max(pk, eq); dd = pk - eq
            if dd >= 5000: deep = True
            if dd >= 6000: st = -1; break
            if eq >= 9000: st = 1; break
        P += st == 1; B += st == -1; Z += deep; tot += eq
    return 100 * P / runs, 100 * B / runs, 100 * Z / runs, tot / runs
def world(mu): x = pts - pts.mean() + mu; return x, np.maximum(mf, x), np.maximum(ma, -x)
Wd = {m: world(m) for m in (-2.4, 7., 15.)}; DN = ('不縮', '現行', '線性'); TN = ('不縮', '4500減半7000再半', '6000減半')
def scan(R=40000, seed=11, rnd=0, order=0, perday=1):
    out = [(b, d, t) + acct(seed, R, *Wd[-2.4], b, d, t, rnd, order, perday) + acct(seed, R, *Wd[7.], b, d, t, rnd, order, perday) + acct(seed, R, *Wd[15.], b, d, t, rnd, order, perday)[:2] for b in range(2, 7) for d in range(3) for t in range(3)]
    o = pd.DataFrame(out, columns=['基準', '回撤', '目標', '無過關', '無出局', '無實質', '無損益', '7過關', '7出局', '7實質', '7損益', '15過關', '15出局']); c = o[(o.基準 == 4) & (o.回撤 == 1) & (o.目標 == 0)].iloc[0]
    o['a過關+5'] = o['7過關'] >= c['7過關'] + 5; o['b實質'] = o.無實質 <= c.無實質 + 5; o['c損益'] = o.無損益 >= c.無損益 - 100; o['d15'] = o['15過關'] >= c['15過關'] - 2
    o['可用'] = o[['a過關+5', 'b實質', 'c損益', 'd15']].all(axis=1); o['回撤'] = o.回撤.map(lambda z: DN[int(z)]); o['目標'] = o.目標.map(lambda z: TN[int(z)]); return o, c
if __name__ == '__main__':
    print('筆數', len(pts), '平均', pts.mean().round(3)); o, c = scan(); pd.set_option('display.width', 250)
    print('現行（4 口、隨回撤縮）', c.to_dict()); print(o.round(1).to_string(index=False)); print('可用', int(o.可用.sum()), '種；各條件通過數', o[['a過關+5', 'b實質', 'c損益', 'd15']].sum().to_dict())
    print('只差一條的', o[(o[['a過關+5', 'b實質', 'c損益', 'd15']].sum(axis=1) == 3)][['基準', '回撤', '目標', '無實質', '無損益', '7過關', '15過關']].round(1).to_string(index=False))
    if len(sys.argv) > 1:                                  # 加任何參數才跑換做法（約 2 分鐘）
     for n, kw in (('換亂數', dict(seed=77)), ('口數無條件捨去', dict(rnd=1)), ('口數可以是小數', dict(rnd=2)), ('先浮盈後浮虧', dict(order=1)), ('一天 4 筆加單日停', dict(perday=4))):
         p, q = scan(**kw); u = p[p.可用]; print(n, '現行 無', round(q.無過關, 1), round(q.無實質, 1), round(q.無損益), '+7', round(q['7過關'], 1), round(q['7實質'], 1), round(q['7損益']), '可用', len(u), u[['基準', '回撤', '目標', '7過關', '無實質', '無損益']].round(1).values.tolist())
