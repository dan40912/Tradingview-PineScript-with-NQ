"""U6：55／145、30／145 兩格。勝率＝扣成本後 > 0（另列未扣成本 > 0、停利比例）。"""
from w_core import *
N, E, ds, ok, seg = data(); s = V.signals(N, E, ok); A = s.asia.to_numpy()
for tp, sl in ((55, 145), (30, 145)):
    K, D, I, r = everyday(N, ok, seg, tp, sl); r6 = run(N, s.ei, s.dir, tp, sl, asia=A)
    print(f'\n{tp}／{sl} 打平勝率（只有停利停損時）{100*(sl+COST)/(tp+sl):.1f}%')
    for sn, g in SEGS:
        for nm, rr, dy in (('每天都做', r, K), ('六點', r6, s.day.to_numpy())):
            z = np.isin(seg[dy], g); x = rr[z, 0] - COST; print(f'  {sn} {nm} n={z.sum()} 勝率 {100*(x>0).mean():.1f}%（未扣成本>0 {100*(rr[z,0]>0).mean():.1f}%、停利 {100*(rr[z,1]==1).mean():.1f}%、停損 {100*(rr[z,1]==2).mean():.1f}%）每筆淨 {x.mean():+.2f} t={tc(x, dy[z])[1]:.2f}')
    # 同一分鐘、同方向的對照（把時間與方向分布拉成一樣）
    z = np.flatnonzero(seg[s.day] < 3); W = np.empty((len(z), 2)); mm = N['m'][s.ei]
    for n, i in enumerate(z):
        dn = np.asarray(N['days'])[ok & (seg == seg[s.day[i]])]; j = at(N, dn - (1 if mm[i] >= 1080 else 0), [mm[i]])[:, 0]; j = j[j >= 0]
        q = run(N, j, np.full(len(j), s.dir[i]), tp, sl, asia=bool(A[i]))[:, 0] - COST; W[n] = (q > 0).mean(), q.mean()
    x = r6[z, 0] - COST; print(f'  六點 S1～S3 對「同一分鐘、同方向、每天都做」：對照勝率 {100*W[:,0].mean():.1f}% 淨 {W[:,1].mean():+.2f}；六點多 {100*((x>0)-W[:,0]).mean():+.1f} 個百分點、{(x-W[:,1]).mean():+.2f} 點 t={tc(x-W[:,1], s.day.to_numpy()[z])[1]:.2f}')
