"""核對 3（T1 訊號衰退）：進場後 h 分鐘的帶方向走勢 ÷ ADR，減掉同段、同分鐘、同方向每天進場的平均。"""
from v_core import *
N, E, ds, ok, seg = data(); s = pd.read_pickle(CACHE + 'sig.pkl')
ut, c, o, adr = N['ut'], N['c'], N['o'], N['L'][:, 5]
H = [1, 5, 15, 30, 60, 90, 120, 180]
def fwd(a, h, mode):
    """(日×檢查點) 進場開盤價起 h 分鐘的走勢 ÷ ADR。mode close＝第 h 根的收盤（進場那根算第 1 根）；open＝進場時間＋h 分那根的開盤"""
    ei = N[a + 'EI']; r = np.full(ei.shape, np.nan); w = ei >= 0; e = ei[w]
    if mode == 'close': j = np.searchsorted(ut, ut[e] + h) - 1; p = c[j]; bad = ut[j] < ut[e] + h - 6
    else: j = np.minimum(np.searchsorted(ut, ut[e] + h), len(ut) - 1); p = o[j]; bad = ut[j] > ut[e] + h + 5
    x = p - o[e]; x[bad] = np.nan; r[w] = x; return r / adr[:, None]
def run(h, mode='close', grp=seg):
    F = {a: fwd(a, h, mode) for a in 'MA'}; sig = np.empty(len(s)); ctl = np.empty(len(s))
    for i, t in enumerate(s.itertuples()):
        f = F['A' if t.asia else 'M'][:, t.q]; sig[i] = t.dir * f[t.day]; ctl[i] = t.dir * np.nanmean(f[ok & (grp == grp[t.day])])
    return sig * 100, ctl * 100
def line(tag, sig, ctl, w):
    w = w & ~np.isnan(sig - ctl); d = (sig - ctl)[w]; a = tcl(d, s.day[w]); b = tday(d, s.day[w])
    print(f'  {tag:8s} n={w.sum():3d} 訊號 {sig[w].mean():+.2f} 對照 {ctl[w].mean():+.2f} 差 {a[0]:+.2f}% t(叢集)={a[1]:.2f} t(每天平均)={b[1]:.2f}')
W = {'S1+S2': s.seg < 2, 'S3': s.seg == 2, 'S1-S3': s.seg < 3, 'S4': s.seg == 3}
print('沒有 ADR 的訊號', int(np.isnan(adr[s.day]).sum()))
for tag, kw in (('60 分（第 60 根收盤）', {}), ('60 分（＋60 分那根開盤）', dict(mode='open')), ('60 分，對照用 S1～S3 合成一段', dict(grp=np.where(seg < 3, 0, 3)))):
    print(tag); r = run(60, **kw); [line(k, *r, w) for k, w in W.items()]
r = run(60); [line('S1-S3 ' + nm, *r, (s.seg < 3) & (s.kd == k)) for k, nm in enumerate(KINDS)]
line('多', *r, (s.seg < 3) & (s.dir == 1)); line('空', *r, (s.seg < 3) & (s.dir == -1))
for h in H: print(h, '分'); line('S1-S3', *run(h), W['S1-S3'])
