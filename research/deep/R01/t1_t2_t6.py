"""T1 訊號衰退曲線、T2 每天都做的對照、T6 同一根兩邊都碰到。"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import deep as D
HERE = os.path.dirname(os.path.abspath(__file__))
g, e = D.load("NQ"), D.load("ES")
ev = D.events(g, e)
Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
HS = [1, 5, 15, 30, 60, 90, 120, 180]
idx = {s: np.where((g.seg == s) & g.trad & np.isfinite(g.adr))[0] for s in ["S1", "S2", "S3", "S4"]}
# T1
rows = {h: [] for h in HS}
for r in ev.itertuples():
    pool = idx[r.seg]
    if not np.isfinite(r.adr):
        for h in HS: rows[h].append(np.nan)
        continue
    pool = pool[pool != r.i]
    for h in HS:
        x = (Cf[pool, r.slot + h - 1] - g.O[pool, r.slot]) / g.adr[pool]
        own = (Cf[r.i, r.slot + h - 1] - r.entry) / r.adr
        rows[h].append(r.dir * (own - np.nanmean(x)))
for h in HS: ev[f"x{h}"] = rows[h]
# T2
bench, cache = [], {}
for r in ev.itertuples():
    k = (r.seg, r.slot, r.dir)
    if k not in cache:
        end = 539 if r.slot < D.RTH else 1109
        p = []
        for i in np.where((g.seg == r.seg) & g.trad)[0]:
            if np.isfinite(g.O[i, r.slot]) and D.shock(g.C[i], r.slot) < 250:
                p.append((i, D.sim(g.O[i], g.H[i], g.L[i], g.C[i], r.slot, r.dir, D.TP, D.SL, end)[0]))
        cache[k] = p
    bench.append(np.mean([v for i, v in cache[k] if i != r.i]))
ev["bench"] = bench
ev["exc"] = ev.pts - ev.bench
ev["edge"] = (ev.pts - ev.rev) / 2
ev.to_csv(os.path.join(HERE, "events.csv.gz"), index=False)
PER = [("S1+S2", ["S1", "S2"]), ("S3", ["S3"]), ("S1-S3", ["S1", "S2", "S3"]), ("S4", ["S4"])]
out = ["# T1 訊號 − 同一分鐘對照（ADR 的 %，括號 t，以天為單位）", "| 分鐘 | " + " | ".join(p for p, _ in PER) + " |", "|---:|" + "---:|" * 4]
f = lambda q, c, m=100: f"{q[c].mean()*m:+.1f}（{D.tday(q[c], q.date):.2f}）"
for h in HS:
    out.append(f"| {h} | " + " | ".join(f(ev[ev.seg.isin(s)].dropna(subset=[f'x{h}']), f"x{h}") for _, s in PER) + " |")
out += ["", "# T1 各點，60 分鐘", "| 點 | " + " | ".join(p for p, _ in PER[:3]) + " |", "|---|" + "---:|" * 3]
for k in D.KINDS:
    out.append(f"| {k} | " + " | ".join(f(ev[(ev.kind == k) & ev.seg.isin(s)].dropna(subset=["x60"]), "x60") for _, s in PER[:3]) + " |")
out += ["", "# T2 每筆點數（未扣成本）", "| 組 | 期間 | 筆數 | 訊號 | 每天都做 | 差（t） | 本方向−反方向÷2（t） |", "|---|---|---:|---:|---:|---:|---:|"]
for nm, m in [("全部", ev.dir != 0), ("多", ev.dir == 1), ("空", ev.dir == -1)] + [(k, ev.kind == k) for k in D.KINDS]:
    for p, s in PER:
        q = ev[m & ev.seg.isin(s)]
        if len(q) > 2:
            out.append(f"| {nm} | {p} | {len(q)} | {q.pts.mean():+.1f} | {q.bench.mean():+.1f} | {f(q,'exc',1)} | {f(q,'edge',1)} |")
a = ev[ev.amb]
out += ["", f"# T6 同一根兩邊都碰到：{len(a)} 筆／{len(ev)}；全部改算止盈，合計從 {ev.pts.sum():.0f} 點變 {ev.pts.sum()+200*len(a):.0f} 點", a[["date", "kind"]].to_string(index=False)]
open(os.path.join(HERE, "out_t1_t2_t6.md"), "w").write("\n".join(out))
print("\n".join(out))
