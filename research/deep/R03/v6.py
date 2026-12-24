"""V6 前 5 天同一個半小時的平均方向，今天照做。"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib")); import deep as D
out = ["| 商品 | 期間 | 次數 | 每次平均（點） | % ADR | t（以天） |", "|---|---|---:|---:|---:|---:|"]; R = {}
for sym in ("NQ", "ES"):
    g = D.load(sym); C = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); i = np.where(g.last >= 389)[0]          # 完整日盤
    o = np.column_stack([g.O[i, 930 + 30 * k] for k in range(13)]); c = np.column_stack([C[i, 959 + 30 * k] for k in range(13)]); r = c - o; rel = r / o
    m = pd.DataFrame(rel).rolling(5).mean().shift(1).to_numpy(); x = np.sign(m) * r; a = x / g.adr[i][:, None] * 100; seg = g.seg[i]; day = np.repeat(i[:, None], 13, 1)
    for n, ss in (("S1", ["S1"]), ("S2", ["S2"]), ("S3", ["S3"]), ("S1～S3", ["S1", "S2", "S3"]), ("S4", ["S4"])):
        k = np.isin(seg, ss)[:, None] & np.isfinite(x) & np.isfinite(a) & (x != 0); R[sym, n] = (x[k].mean(), D.tday(x[k], day[k])); out.append(f"| {sym} | {n} | {k.sum()} | {x[k].mean():+.2f} | {a[k].mean():+.2f} | {R[sym, n][1]:.2f} |")
    k = np.isin(seg, ["S1", "S2", "S3"])[:, None] & np.isfinite(x); out.append(f"| {sym} | S1～S3 各時段（% ADR） | " + "、".join(f"{9+(30+30*j)//60}:{(30+30*j)%60:02d} {np.nanmean(np.where(k[:, j], a[:, j], np.nan)):+.1f}" for j in range(13)) + " | | | |")
ok = R["NQ", "S1～S3"][1] >= 3 and R["ES", "S1～S3"][0] > 0 and R["NQ", "S1～S3"][0] >= 5
out += ["", f"判定：{'通過' if ok else '不通過'}"]; open(os.path.join(HERE, "out_v6.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
