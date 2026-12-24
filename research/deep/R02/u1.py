"""U1 今天的振幅能不能事先預測。係數只用 QQQ 1999～2011。"""
from common import *
import statsmodels.api as sm
rd = lambda s: pd.read_csv(os.path.join(HERE, "..", "daily", s + ".csv.gz"))
vix = rd("^VIX").set_index("date").close
def feats(d):
    d = d.copy(); r = (d.high - d.low) / d.open; lr = np.log(r.where(r > 0)); d["y"] = lr
    d["m0"] = np.log((d.high - d.low).rolling(10).mean().shift(1) / d.open)
    for k in (1, 5, 22): d[f"h{k}"] = lr.rolling(k).mean().shift(1)
    dv = vix.sort_index(); pos = np.searchsorted(dv.index.to_numpy(), d.date.to_numpy()) - 1
    d["v"] = np.log(np.where(pos >= 0, dv.to_numpy()[np.maximum(pos, 0)], np.nan))
    pc = d.close.shift(1) if "pc" not in d else d.pc
    d["gap"] = np.log1p((d.open - pc).abs() / ((d.high - d.low).rolling(10).mean().shift(1)))
    return d.dropna(subset=["y", "m0", "h1", "h5", "h22", "v", "gap"])
q = feats(rd("QQQ")); tr = q[q.date < "2012"]
A, B = ["h1", "h5", "h22", "v"], ["h1", "h5", "h22", "v", "gap"]
fa = sm.OLS(tr.y, sm.add_constant(tr[A])).fit(); fb = sm.OLS(tr.y, sm.add_constant(tr[B])).fit(); bias = (tr.y - tr.m0).mean()
def pred(d): return {"現行": d.m0 + bias, "A": fa.predict(sm.add_constant(d[A], has_constant="add")), "B": fb.predict(sm.add_constant(d[B], has_constant="add"))}
g = D.load("NQ"); s = slice(930, 1320)
n = pd.DataFrame({"i": np.arange(len(g.dates)), "date": g.dates, "open": g.O[:, 930], "high": np.nanmax(np.nan_to_num(g.H[:, s], nan=-1e9), 1), "low": np.nanmin(np.nan_to_num(g.L[:, s], nan=1e9), 1)})
n["close"] = [g.C[i, 930 + g.last[i]] if g.has[i] else np.nan for i in range(len(g.dates))]
n["pc"] = [n.close[g.prev[i]] if g.prev[i] >= 0 else np.nan for i in range(len(g.dates))]
n = n[(g.last > 209) & np.isfinite(n.open)].reset_index(drop=True); n = feats(n); n["seg"] = g.seg[n.i.to_numpy()]
out = ["平均絕對 log 誤差（越小越好；0.30 約等於猜錯三成）", "| 樣本 | 天數 | 現行（前 10 天平均） | A 歷史＋VIX | B 再加跳空 | A 少幾 % | B 少幾 % | 相關：現行／A／B |", "|---|---:|---:|---:|---:|---:|---:|---|"]
R = {}
for nm, d in [("QQQ 1999～2011（估計）", tr), ("QQQ 2012～2023", q[(q.date >= "2012") & (q.date < "2024")]), ("QQQ 2024～26", q[q.date >= "2024"])] + [(f"NQ {k}", n[n.seg == k]) for k in ("S1", "S2", "S3", "S4")]:
    p = pred(d); e = {k: (d.y - v).abs().mean() for k, v in p.items()}; c = [np.corrcoef(d.y, v)[0, 1] for v in p.values()]; R[nm] = e
    out.append(f"| {nm} | {len(d)} | {e['現行']:.3f} | {e['A']:.3f} | {e['B']:.3f} | {100*(1-e['A']/e['現行']):+.1f} | {100*(1-e['B']/e['現行']):+.1f} | {c[0]:.2f}／{c[1]:.2f}／{c[2]:.2f} |")
ok = {m: R["QQQ 2012～2023"][m] <= .95 * R["QQQ 2012～2023"]["現行"] and all(R[f"NQ {k}"][m] < R[f"NQ {k}"]["現行"] for k in ("S1", "S2", "S3")) for m in "AB"}
out += ["", f"判定：A {'通過' if ok['A'] else '不通過'}、B {'通過' if ok['B'] else '不通過'}", "", "係數（log）：A " + "、".join(f"{k} {v:+.3f}" for k, v in fa.params.items()) + f"｜B " + "、".join(f"{k} {v:+.3f}" for k, v in fb.params.items()) + f"｜現行偏差 {bias:+.3f}"]
P = pred(n); n["pA"] = np.exp(P["A"]) * n.open; n["pB"] = np.exp(P["B"]) * n.open; n["pM"] = np.exp(P["現行"]) * n.open
ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].merge(n[["i", "pB", "pM"]], on="i"); r = run(g, ev); ev["pts"], ev["why"] = r[:, 0], r[:, 1]
for c, lab in (("pB", "用 B 預測的振幅分五組"), ("pM", "用現行 10 天平均分五組")):
    ev["q"] = pd.qcut(ev[c], 5, labels=False); out += ["", f"「每天都做」（多空各半）{lab}", "| 組 | 預測振幅中位（點） | 筆數 | 止盈 | 止損 | 時間出場 | 每筆淨點（t） |", "|---|---:|---:|---:|---:|---:|---:|"]
    for k, x in ev.groupby("q"): out.append(f"| {k+1} | {x[c].median():.0f} | {len(x)} | {(x.why==1).mean()*100:.0f}% | {(x.why==2).mean()*100:.0f}% | {(x.why==3).mean()*100:.0f}% | {x.pts.mean()-2.4:+.1f}（{D.tday(x.pts-2.4, x.i):.2f}） |")
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].merge(n[["i", "pA"]], on="i"); sx["q"] = pd.qcut(sx.pA, 3, labels=False)
out += ["", "六點依 A 預測振幅分三組（只看，不設標準；原本用 B，但亞洲單進場時還不知道 09:30 的跳空，紅隊抓到後改用 A）", "| 組 | 筆數 | 勝率 | 時間出場 | 每筆淨點（t） |", "|---|---:|---:|---:|---:|"]
for k, x in sx.groupby("q"): out.append(f"| {['小','中','大'][k]} | {len(x)} | {(x.pts>2.4).mean()*100:.0f}% | {(x.why==3).mean()*100:.0f}% | {x.pts.mean()-2.4:+.1f}（{D.tday(x.pts-2.4, x.i):.2f}） |")
save("u1", out)
