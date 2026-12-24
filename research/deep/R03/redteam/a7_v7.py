"""次要攻擊：V7 反過來（縮量突破再收回比較好）值不值得記。換量的算法、換時間、分三組、配對日層級的量、55/145。"""
import sys, os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import numpy as np, pandas as pd, deep as D
rng = np.random.default_rng(3); INTO = [1, -1, -1, 1]; NM = ["VAL", "VAH", "前高", "前低"]; ALL = {}
def rows(sym):
    g = D.load(sym); lv = D.levels(g)[:, :4]; first = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in g.O[:, :60]]); Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
    mu = pd.DataFrame(g.V).shift(1).rolling(20, min_periods=10).mean().to_numpy(); rv = g.V / mu; V0 = np.nan_to_num(g.V); M0 = np.nan_to_num(mu); R = []
    for i in range(len(g.dates)):
        if not g.trad[i] or not g.seg[i] or not np.isfinite(lv[i]).all() or not np.isfinite(g.adr[i]) or not np.isfinite(first[i]) or not np.isfinite(g.O[i, 930]): continue
        for a in (0, 1):
            b0 = 0 if a else 930
            for t in range(4):
                z, sd = lv[i, t], INTO[t]; s = D.sig_sweep(g.H[i], g.L[i], g.C[i], z, sd, a == 1)
                if s < 0: continue
                e = D._next(g.O[i], s, s + 60)
                if e < 0: continue
                br = np.where((g.L[i, b0:s] < z) if sd == 1 else (g.H[i, b0:s] > z))[0]
                if not len(br) or not np.isfinite(rv[i, b0 + br[0]]): continue
                q = b0 + br[0]; f = lambda h: sd * (Cf[i, min(e + h - 1, 1439)] - g.O[i, e]) / g.adr[i] * 100; end = 539 if a else 1109
                R.append((sym, g.dates[i], g.seg[i], a, t, rv[i, q], V0[i, q:q + 5].sum() / max(M0[i, q:q + 5].sum(), 1), V0[i, max(q - 30, 0):q].sum() / max(M0[i, max(q - 30, 0):q].sum(), 1), q == b0, s - q, *(f(h) for h in (15, 30, 60, 120)), D.sim(g.O[i], g.H[i], g.L[i], g.C[i], e, sd, 55., 145., end)[0], g.adr[i]))
    return pd.DataFrame(R, columns="sym d seg a t rv rv5 pre open wait f15 f30 f60 f120 pts adr".split())
def hl(z, v="rv"): return z[v] > z.groupby("a")[v].transform("median")
def tt(z, y, h):                                           # 差和以日叢集的 t
    a = np.where(h, 1., 0.); x = z[y].to_numpy(); X = np.column_stack([np.ones(len(x)), a]); B = np.linalg.lstsq(X, x, rcond=None)[0]; u = x - X @ B; S = pd.DataFrame(X * u[:, None]).groupby(z.d.to_numpy()).sum().to_numpy(); I = np.linalg.inv(X.T @ X); V = I @ (S.T @ S) @ I; return B[1], B[1] / np.sqrt(V[1, 1])
out = ["單位 % ADR；差＝放量 − 縮量（負＝縮量比較好）；括號＝以日叢集的 t；S1～S3", "", "| 商品 | 筆數 | 登記版（1 分量、60 分） | 突破後 5 分鐘的量 | 突破**前** 30 分鐘的量 | 不算開盤那一分鐘就在外面的 | 早盤 | 亞洲 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
for sym in ("NQ", "ES"):
    z = rows(sym); ALL[sym] = z; z = z[z.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); c = lambda k, v="rv", y="f60": "{:+.1f}（{:.2f}）".format(*tt(k, y, hl(k, v))); n0 = z[~z.open]
    out.append(f"| {sym} | {len(z)} | {c(z)} | {c(z, 'rv5')} | {c(z, 'pre')} | {c(n0)}（{len(n0)} 筆） | {c(z[z.a == 0])} | {c(z[z.a == 1])} |")
out += ["", "| 商品 | 15 分 | 30 分 | 60 分 | 120 分 | 縮量組 60 分（t） | 最縮三分之一／中間／最放量 | 55／145 每筆點數：縮量／放量 |", "|---|---:|---:|---:|---:|---:|---|---|"]
for sym in ("NQ", "ES"):
    z = ALL[sym]; z = z[z.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); h = hl(z); q = z.groupby("a").rv.transform(lambda x: pd.qcut(x, 3, labels=False)); lo = z[~h]; r = lo.groupby("d").f60.agg(["sum", "size"]); mm = lo.f60.mean()
    out.append(f"| {sym} | " + " | ".join("{:+.1f}（{:.2f}）".format(*tt(z, y, h)) for y in ("f15", "f30", "f60", "f120")) + f" | {mm:+.1f}（{D.tday(lo.f60, lo.d):.2f}） | " + "／".join(f"{z.f60[q == k].mean():+.1f}" for k in range(3)) + f" | {z.pts[~h].mean():+.1f}／{z.pts[h].mean():+.1f} |")
z = ALL["NQ"]; z = z[z.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); h = hl(z); out += ["", "NQ 各價位的差：" + "、".join(f"{'亞洲' if a else '早盤'}{NM[t]} {z.f60[k & h].mean()-z.f60[k & ~h].mean():+.1f}" for a in (0, 1) for t in range(4) for k in [(z.a == a) & (z.t == t)])]
m = ALL["NQ"].merge(ALL["ES"], on=["d", "a", "t"]); out += [f"NQ 和 ES 同一天同一價位都有訊號 {len(m)} 筆，60 分走勢相關 {m.f60_x.corr(m.f60_y):.2f}，量的名次相關 {m.rv_x.corr(m.rv_y, method='spearman'):.2f}：兩個商品不是兩次獨立的證據"]
open(os.path.join(HERE, "out_a7.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
