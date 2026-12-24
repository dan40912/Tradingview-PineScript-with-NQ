"""定義不清的地方換一種讀法，看數字會不會變。"""
from v_core import *
N, E, ds, ok, seg = data(); s = pd.read_pickle(CACHE + 'sig.pkl')
for d in ('2025-11-28', '2026-12-15'):
    o2 = ok.copy(); o2[ds == d] = True; x = signals(N, E, o2); x = x[ds[x.day] == d]
    print(d, '若不排除會多出', [(KINDS[k], round(p, 2)) for k, p in zip(x.kd, x.pts)])
print('2025-12-01（價位來自 11-28 半天盤）', [(KINDS[k], p) for k, p in zip(s.kd[s.date == '2025-12-01'], s.pts[s.date == '2025-12-01'])])
print('2026-11-27（夜盤缺資料）', [(KINDS[k], p) for k, p in zip(s.kd[s.date == '2026-11-27'], s.pts[s.date == '2026-11-27'])])
w = s.seg < 3; print('S1-S3 有訊號的天數', s.day[w].nunique(), '同一天 ≥2 筆', int((s[w].groupby('day').size() > 1).sum()), '同天多空都有', int((s[w].groupby('day').dir.nunique() > 1).sum()))
# 同一天、同方向、同進場分鐘的重複（其實是同一筆交易）
print('同日同方向同分鐘重複的筆數', int(s[w].duplicated(['day', 'et', 'dir']).sum()))
u = s[w].drop_duplicates(['day', 'et', 'dir']); print('去重後', len(u), '每筆 %+.2f' % u.pts.mean(), 't=%.2f' % tcl(u.pts, u.day)[1])
print('S4 每筆', '%.2f' % s.pts[s.seg == 3].mean(), '止盈率', (s.pts[s.seg == 3] == 55).mean())
