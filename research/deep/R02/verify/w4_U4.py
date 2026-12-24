"""U4：限價（C[進場−1]、掛 15 分鐘）和市價晚 1 分鐘。每個訊號算一次，沒成交＝0。"""
from w_core import *
N, E, ds, ok, seg = data(); s = V.signals(N, E, ok)

@nb.njit(cache=True)
def limit(I, D, A, thr, wait, tp, sl, cancel, tpfirst, gapfill, ut, o, h, l, c, m, ld):
    """thr：要穿過幾點才算成交（0＝碰到就算）。回傳 點數、是否成交、成交在第幾分鐘"""
    r = np.zeros((len(I), 3)); r[:, 2] = -1
    for k in range(len(I)):
        i = I[k]; d = D[k]; p = c[i - 1]; j = i
        while j < len(o) and ut[j] < ut[i] + wait:
            if (p - l[j] if d == 1 else h[j] - p) >= thr - 1e-9:
                e = p
                if gapfill: e = min(p, o[j]) if d == 1 else max(p, o[j])           # 開盤就更好的價格 → 用開盤價（敏感度）
                r[k, 0] = sim(j, e, d, A[k], tp, sl, 0.0, tpfirst, o, h, l, c, m, ld)[0]; r[k, 1] = 1; r[k, 2] = ut[j] - ut[i]; break
            if cancel and (h[j] - p if d == 1 else p - l[j]) >= tp: break
            j += 1
    return r

def go(I, D, A, day, nm, detail=True):
    I, D, A = np.asarray(I, np.int64), np.asarray(D, np.int64), np.asarray(A, bool).copy(); P = px(N); ut = N['ut']
    mk = run(N, I, D, 55, 145, asia=A)[:, 0] - COST; lt = run(N, I + 1, D, 55, 145, asia=A)[:, 0] - COST; print('\n' + nm)
    out = {}
    for t, q, kw in (('碰到就算', 0., {}), ('穿過 1 跳', .25, {}), ('穿過 2 跳', .5, {}), ('穿過 1 跳・成交那分鐘也可止盈', .25, dict(tf=True)), ('穿過 1 跳・開盤更好就用開盤價', .25, dict(gf=True)), ('穿過 1 跳・不取消', .25, dict(cn=False))):
        r = limit(I, D, A, q, 15, 55., 145., kw.get('cn', True), kw.get('tf', False), kw.get('gf', False), ut, *P); out[t] = (np.where(r[:, 1] == 1, r[:, 0] - COST, 0.0), r[:, 1] == 1)
    for sn, g in SEGS:
        z = np.isin(seg[day], g); dy = day[z]; print(f'{sn} n={z.sum()} 市價準時 {mk[z].mean():+.2f}｜市價晚 1 分 {lt[z].mean():+.2f}')
        for t, (x, f) in out.items():
            if sn in ('S4',) and t != '穿過 1 跳': continue
            a, b = tc((x - lt)[z], dy), tc((x - mk)[z], dy); nf = z & ~f
            print(f'   {t}：成交 {100*f[z].mean():.1f}% 每訊號 {x[z].mean():+.2f}（成交的每筆 {x[z&f].mean():+.2f}）｜比晚 1 分 {a[0]:+.2f} t={a[1]:.2f}｜比準時 {b[0]:+.2f} t={b[1]:.2f}｜沒成交 {nf.sum()} 筆改市價每筆 {mk[nf].mean() if nf.any() else np.nan:+.2f}')
go(s.ei, s.dir, s.asia, s.day.to_numpy(), '六點')
K, D, I, r = everyday(N, ok, seg, 55, 145); go(I, D, np.zeros(len(I), bool), K, '每天都做')
