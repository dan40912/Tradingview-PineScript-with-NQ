"""T4 價值區算法：75 種定義 × 進場晚 0～5 分鐘。"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import deep as D
HERE = os.path.dirname(os.path.abspath(__file__))
g = D.load("NQ")
rows = []
for b in (1.0, 2.5, 5.0, 10.0, 20.0):
    for fr in (.6, .65, .7, .75, .8):
        for al in (0, 1, 2):
            lv = D.levels(g, b, fr, al)
            for i in np.where(g.trad & (g.prev >= 0))[0]:
                s, d = D.sig_i2(g.C[i], g.O[i, D.RTH], lv[i, 0], lv[i, 1])
                if s < 0: continue
                p = []
                for k in range(6):
                    q = D._next(g.O[i], s + k, 1109)
                    if q > 0: p.append(D.sim(g.O[i], g.H[i], g.L[i], g.C[i], q, d, D.TP, D.SL, 1109)[0] - 2.4)
                rows.append((b, fr, al, g.dates[i], g.seg[i], p[0], np.mean(p)))
t = pd.DataFrame(rows, columns=["bin", "frac", "alloc", "date", "seg", "p0", "pavg"])
t["seg2"] = t.seg
a = pd.concat([t[t.seg != "S4"].assign(seg2="S1-S3"), t])
m = a.pivot_table(index=["bin", "frac", "alloc"], columns="seg2", values=["p0", "pavg"], aggfunc="mean")
c = t.groupby(["bin", "frac", "alloc"]).size()
out = [f"定義數 {len(m)}；筆數 {c.min()}～{c.max()}", "| 進場 | 期間 | 中位數 | 10%～90% | 賺錢的定義 | 凍結版 | 凍結版排名（1＝最好） |", "|---|---|---:|---|---:|---:|---:|"]
for v, lab in (("p0", "準時"), ("pavg", "晚 0～5 分平均")):
    for s in ("S1", "S2", "S3", "S1-S3", "S4"):
        x = m[v][s]; z = x[(5.0, .7, 0)]
        out.append(f"| {lab} | {s} | {x.median():+.1f} | {x.quantile(.1):+.1f}～{x.quantile(.9):+.1f} | {(x>0).mean():.0%} | {z:+.1f} | {int((x>z).sum())+1}/75 |")
open(os.path.join(HERE, "out_t4.md"), "w").write("\n".join(out)); m.to_csv(os.path.join(HERE, "t4_defs.csv"))
print("\n".join(out))
