"""V4：順勢程度 E 能不能事先預測。係數用 1999～2011，考 2012～2023。"""
from x_daily import *
def feat(d, adrb='含昨天', px=1):
    f = pd.DataFrame(index=d.index); f['E'] = (d.close - d.open).abs() / d.rng.replace(0, np.nan)
    v = VIX.reindex(d.index); full = VIX.rolling(252).apply(lambda a: (a[-1] >= a).mean(), raw=True); f['vix'] = full.reindex(d.index).shift(1)
    f['gap'] = (d.open - d.pc).abs() / d.adr; f['e1'] = f.E.shift(1); f['e5'] = f.E.rolling(5).mean().shift(1)
    f['r1'] = d.rng.shift(1) / (d.adr if adrb == '含昨天' else d.adr.shift(1)); return f.dropna()
def fit(f): x = np.c_[np.ones(len(f)), f[['vix', 'gap', 'e1', 'e5', 'r1']]]; return np.linalg.lstsq(x, f.E, rcond=None)[0]
def test(f, b, base):
    x = np.c_[np.ones(len(f)), f[['vix', 'gap', 'e1', 'e5', 'r1']]] @ b; e = f.E; s = ((e - x)**2).sum()
    return f'R²（比 1999～2011 平均）{100*(1-s/((e-base)**2).sum()):+.2f}%，（比考試段自己平均）{100*(1-s/((e-e.mean())**2).sum()):+.2f}%，相關 {np.corrcoef(x, e)[0,1]:+.3f}，{len(f)} 天'
for ab in ('含昨天', '不含昨天'):
    F = {k: feat(D[k], ab) for k in D}; tr = {k: F[k].loc['1999':'2011'] for k in F}; bp = fit(pd.concat(tr.values()))
    for k in F:
        b = fit(tr[k]); te = F[k].loc['2012':'2023']; print(f'前一天振幅÷ADR（ADR {ab}）', k, '各自估', test(te, b, tr[k].E.mean()), '｜兩檔合估', test(te, bp, pd.concat(tr.values()).E.mean()))
        if ab == '含昨天': print('   係數', b.round(4), '訓練段', test(tr[k], b, tr[k].E.mean()), '\n   2024～', test(F[k].loc['2024':], b, tr[k].E.mean()), '\n   單一變數相關 2012～2023', te.corr().E.round(3).to_dict())
