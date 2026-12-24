"""核對 1（筆數、每筆點數）與 2（T2：每天都做的對照）。"""
from v_core import *
N, E, ds, ok, seg = data()
s = signals(N, E, ok); s['date'] = ds[s.day]; s['seg'] = seg[s.day]
print('可交易日 S1..S4', [int((ok & (seg == i)).sum()) for i in range(4)], '訊號', len(s), 'S1-S3', (s.seg < 3).sum())
G = {'S1+S2': s.seg < 2, 'S3': s.seg == 2, 'S4': s.seg == 3, 'S1-S3': s.seg < 3, '(S1)': s.seg == 0, '(S2)': s.seg == 1}
print('點 | ' + ' | '.join(G))
for k, nm in list(enumerate(KINDS)) + [(None, '合計')]:
    print(nm, ' | '.join(f"{len(x)} {x.pts.mean():+.2f}" for x in (s[g & ((s.kd == k) if k is not None else True)] for g in G.values())))

def control(grp, sh=250, onlyvol=False):
    """grp：每天屬於哪一段（對照在段內平均）。同一檢查點＝同一分鐘。回傳每筆對照點數"""
    r = np.empty(len(s)); vol = N['L'][:, 5] / 255.2
    for i, t in enumerate(s.itertuples()):
        a = 'A' if t.asia else 'M'; z = 0 if t.dir == 1 else 1
        w = ok & (grp == grp[t.day]) & (N[a + 'S'][:, t.q] < sh)
        if onlyvol and t.kd == 5: w &= vol >= 1.2
        r[i] = np.nanmean(N[a + 'P'][w, t.q, z])
    return r
g4 = seg; g2 = np.where(seg < 2, 0, seg); g1 = np.where(seg < 3, 0, 3)
def rep(tag, ctl):
    print(f'\nT2 對照＝{tag}'); d = s.pts - ctl
    for nm, w in (('S1-S3', s.seg < 3), ('S1+S2', s.seg < 2), ('S3', s.seg == 2), ('S4', s.seg == 3), ('多 S1-S3', (s.seg < 3) & (s.dir == 1)), ('空 S1-S3', (s.seg < 3) & (s.dir == -1)),
                  ('多 S1+S2', (s.seg < 2) & (s.dir == 1)), ('多 S3', (s.seg == 2) & (s.dir == 1)), ('空 S1+S2', (s.seg < 2) & (s.dir == -1)), ('空 S3', (s.seg == 2) & (s.dir == -1))):
        a = tcl(d[w], s.day[w]); b = tday(d[w], s.day[w]); c = tcl(s.pts[w], s.day[w])
        print(f'  {nm:9s} n={w.sum():3d} 訊號 {s.pts[w].mean():+6.2f} 對照 {ctl[w].mean():+6.2f} 差 {a[0]:+6.2f} t(叢集)={a[1]:.2f} t(每天平均)={b[1]:.2f} | 訊號本身 t={c[1]:.2f}')
rep('S1、S2、S3、S4 各段內', control(g4)); rep('S1+S2、S3、S4', control(g2)); rep('S1～S3 合成一段', control(g1))
rep('各段內，早盤夜低多只比波動≥1.2 的日子', control(g4, onlyvol=True))
c = control(g4); print('\n各點差（S1-S3）', {nm: '%+.2f t=%.2f' % tcl((s.pts - c)[(s.kd == k) & (s.seg < 3)], s.day[(s.kd == k) & (s.seg < 3)]) for k, nm in enumerate(KINDS)})
# T6 附帶
z = np.array([N[('A' if t.asia else 'M') + 'X'][t.day, t.q, 0 if t.dir == 1 else 1] for t in s.itertuples()])
print('同一根兩邊都碰到', (z == 4).sum(), '出場：止盈、止損、時間', [(z == i).sum() for i in (1, 2, 3)], '合計點', s.pts.sum())
s.to_pickle(CACHE + 'sig.pkl')
