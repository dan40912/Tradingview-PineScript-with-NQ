"""X7：夜盤 1 分 K 波動能不能更準地預測 09:30～12:29 的振幅。S1 估係數，S2、S3 考。"""
import os, sys, warnings
import numpy as np, pandas as pd, statsmodels.api as sm
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib")); import deep as D; warnings.simplefilter("ignore")
vix = pd.read_csv(os.path.join(HERE, "..", "daily", "^VIX.csv.gz")).set_index("date").close.sort_index(); out = ["平均絕對 log 誤差（0.30 約等於猜錯三成）；係數只用 S1", "| 商品 | 段 | 天數 | 前 10 天平均 | 基準（＋VIX、跳空） | 再加夜盤 | 比基準少 | 比前 10 天平均少 | 相關：基準／新 |", "|---|---|---:|---:|---:|---:|---:|---:|---|"]; R = {}; co = []
for sym in ("NQ", "ES"):
    g = D.load(sym); op = g.O[:, 930]; w = slice(930, 1110); r = np.nanmax(g.H[:, w], 1) - np.nanmin(g.L[:, w], 1); C = pd.DataFrame(g.C[:, :930]).ffill(axis=1).to_numpy(); lr = np.diff(np.log(C), axis=1); rv = np.sqrt(np.nansum(lr**2, 1)); nr = np.nanmax(g.H[:, :930], 1) - np.nanmin(g.L[:, :930], 1)
    d = pd.DataFrame({"date": g.dates, "seg": g.seg, "op": op, "r": r, "rv": rv, "nr": nr, "ok": g.trad & np.isfinite(op)}); d = d[d.ok].reset_index(drop=True); pos = np.searchsorted(vix.index.to_numpy(), d.date.to_numpy()) - 1; pc = {g.dates[i]: g.C[g.prev[i], 930 + g.last[g.prev[i]]] if g.prev[i] >= 0 else np.nan for i in range(len(g.dates))}
    d["y"] = np.log(d.r / d.op); d["m0"] = np.log(d.r.rolling(10).mean().shift(1) / d.op); d["v"] = np.log(vix.to_numpy()[pos]); d["gap"] = np.log1p((d.op - d.date.map(pc)).abs() / d.r.rolling(10).mean().shift(1)); d["on"] = np.log(d.rv); d["nr"] = np.log(d.nr / d.op); d = d.replace([np.inf, -np.inf], np.nan).dropna()
    tr = d[d.seg == "S1"]; A, B = ["m0", "v", "gap"], ["m0", "v", "gap", "on", "nr"]; fa, fb = (sm.OLS(tr.y, sm.add_constant(tr[X])).fit() for X in (A, B)); bias = (tr.y - tr.m0).mean()
    for s in ("S1", "S2", "S3", "S4"):
        q = d[d.seg == s]; pa, pb = fa.predict(sm.add_constant(q[A], has_constant="add")), fb.predict(sm.add_constant(q[B], has_constant="add")); e = [(q.y - p).abs().mean() for p in (q.m0 + bias, pa, pb)]; R[sym, s] = 1 - e[2] / e[1]
        out.append(f"| {sym} | {s}{'（估計）' if s == 'S1' else ''} | {len(q)} | {e[0]:.3f} | {e[1]:.3f} | {e[2]:.3f} | {100*R[sym, s]:+.1f}% | {100*(1-e[2]/e[0]):+.1f}% | {np.corrcoef(q.y, pa)[0,1]:.2f}／{np.corrcoef(q.y, pb)[0,1]:.2f} |")
    co.append(f"{sym} 係數（t）：" + "、".join(f"{k} {fb.params[k]:+.2f}（{fb.tvalues[k]:.1f}）" for k in B))
ok = R["NQ", "S2"] >= .05 and R["NQ", "S3"] >= .05 and R["ES", "S2"] > 0 and R["ES", "S3"] > 0; out += [""] + co + ["", f"判定：{'通過' if ok else '不通過'}"]; open(os.path.join(HERE, "out_x7.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
