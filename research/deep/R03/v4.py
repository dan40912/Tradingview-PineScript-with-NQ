"""V4 能不能事先知道今天是順勢盤（E 高）還是來回盤。係數只用 1999～2011。"""
import os
import numpy as np, pandas as pd, statsmodels.api as sm
HERE = os.path.dirname(os.path.abspath(__file__)); rd = lambda s: pd.read_csv(os.path.join(HERE, "..", "daily", s + ".csv.gz")).set_index("date")
v = rd("^VIX").close; vr = v.rolling(252).rank(pct=True); out = ["| 標的 | 期間 | 天數 | E 平均 | 樣本外 R² | 相關 |", "|---|---|---:|---:|---:|---:|"]; C = []; ok = []
for s in ("SPY", "QQQ"):
    d = rd(s + "_adj"); r = d.high - d.low; d["E"] = (d.close - d.open).abs() / r.where(r > 0); adr = r.rolling(10).mean().shift(1)
    d["vix"] = vr.reindex(d.index).shift(1); d["gap"] = (d.open - d.close.shift(1)).abs() / adr; d["e1"] = d.E.shift(1); d["e5"] = d.E.rolling(5).mean().shift(1); d["r1"] = r.shift(1) / adr; X = ["vix", "gap", "e1", "e5", "r1"]
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=["E"] + X); tr = d[(d.index >= "1999") & (d.index < "2012")]; m = sm.OLS(tr.E, sm.add_constant(tr[X])).fit()
    for n, a, b in (("1999～2011（估計）", "1999", "2012"), ("2012～2023", "2012", "2024"), ("2024～26", "2024", "2027")):
        q = d[(d.index >= a) & (d.index < b)]; p = m.predict(sm.add_constant(q[X])); R2 = 1 - ((q.E - p)**2).sum() / ((q.E - tr.E.mean())**2).sum(); c = np.corrcoef(q.E, p)[0, 1]; out.append(f"| {s} | {n} | {len(q)} | {q.E.mean():.3f} | {100*R2:+.2f}% | {c:+.3f} |")
        if n == "2012～2023": ok.append(R2 >= .01 and c >= .10)
    C.append(f"{s} 係數（t）：" + "、".join(f"{k} {m.params[k]:+.3f}（{m.tvalues[k]:.1f}）" for k in X))
out += [""] + C + ["", f"判定：{'通過' if all(ok) else '不通過'}"]; open(os.path.join(HERE, "out_v4.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
