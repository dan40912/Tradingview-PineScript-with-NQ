"""Y1A、Y1B、Y2c、Y2d（幣，09:30）。python z1_coins.py [假價位次數]"""
from z_core import *
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 1000; days = spy_days(); L = []
def P(x): print(x, flush=True); L.append(x)
def hist60(adr): return np.array([np.isfinite(adr[max(0, i - 250):i]).sum() >= 60 for i in range(len(adr))])
M = {}; T = {}
for s in COINS: M[s] = Mkt(coin(s), days); T[s] = M[s].run(True).assign(sym=s); T[s]["h60"] = hist60(M[s].adr)[T[s].i]
A = pd.concat(T.values(), ignore_index=True); A.to_csv(f"{CACHE}/i2_all.csv", index=False); dd = np.array(days); a24 = dd >= "2024-01-01"
P(f"A 資料交易日 {a24.sum()}（{dd[a24][0]}～{dd[a24][-1]}）")
X = A[A.date >= "2024-01-01"].copy()
# ---- 假價位：10 個幣一起換到同一天，分組＝同一年 × 平均跳空五等分（跳空＝09:30 開盤減前一段收盤，÷ADR，開盤當下已知）
@nb.njit(parallel=True, cache=True)
def plac(O, H, Lo, C, S, op, f, rv, ru, perm):
    R, D = perm.shape; K = O.shape[0]; out = np.zeros((R, 2))
    for r in nb.prange(R):
        n = 0; tot = 0.0
        for x in range(D):
            j = perm[r, x]
            for k in range(K):
                if not (rv[k, j] == rv[k, j] and f[k, x] == f[k, x]): continue
                e, d, a, b = i2(O[k], H[k], Lo[k], C[k], S[x], op[k, x] + rv[k, j] / f[k, x], op[k, x] + ru[k, j] / f[k, x], f[k, x], 1, True)
                if e >= 0: n += 1; tot += (a - b) / 2
        out[r, 0] = n; out[r, 1] = tot
    return out
lo = didx(["2023-12-31"])[0] * 1440; w = np.where(a24)[0]; ar = [[M[s].__dict__[k][lo:] for s in COINS] for k in "ohlc"]
O, H, Lo, C = (np.array(x) for x in ar); S = M["BTC"].s0[w] - lo
op, f, val, vah, pc = (np.array([getattr(M[s], k)[w] for s in COINS]) for k in ("op", "f", "val", "vah", "pc")); rv, ru = (val - op) * f, (vah - op) * f; gap = np.nanmean((op - pc) * f, 0)
P(f"缺價位的（幣×日）{(~np.isfinite(rv)).sum()}")
yr = np.array([int(x[:4]) for x in dd[w]]); grp = np.zeros(len(w), int)
for y in np.unique(yr): q = np.where(yr == y)[0]; grp[q] = y * 10 + np.argsort(np.argsort(gap[q], kind="stable"), kind="stable") * 5 // len(q)
rng = np.random.default_rng(505); perm = np.tile(np.arange(len(w)), (NP + 1, 1))
for r in range(1, NP + 1):
    for q in np.unique(grp): z = np.where(grp == q)[0]; perm[r, z] = rng.permutation(z)
o = plac(O, H, Lo, C, S, op, f, rv, ru, perm); v = o[:, 1] / o[:, 0]; p = (1 + (v[1:] >= v[0] - 1e-12).sum()) / (NP + 1); assert abs(v[0] - X.edge.mean()) < 1e-6 and o[0, 0] == len(X), (v[0], X.edge.mean(), o[0, 0], len(X))
P(show("Y1A 合併", X, p, f"假價位平均 {v[1:].mean():+.2f}、標準差 {v[1:].std():.2f}、平均筆數 {o[1:,0].mean():.0f}"))
for y in ("2024", "2025", "2026"): show("  Y1A " + y, X[X.date.str[:4] == y])
for s in COINS: show("  Y1A " + s, X[X.sym == s])
show("  Y1A 拿掉 2025-11-28", X[X.date != "2025-11-28"]); show("  Y1A 拿掉 12-23", X[X.date != "2026-12-23"])
# ---- Y2c 多空、Y2d 廣度
m, se, t = cdiff(X.edge, X.date, X.d == 1); P(f"Y2c 做多 {X.edge[X.d==1].mean():+.2f}（{(X.d==1).sum()} 筆）、做空 {X.edge[X.d==-1].mean():+.2f}（{(X.d==-1).sum()} 筆），多−空 {m:+.2f} ± {se:.2f}（t {t:.2f}）→ {'有差' if abs(t)>=2 else '沒有差別'}")
q = X.merge(X[["date", "d", "e", "sym"]], on=["date", "d"], suffixes=("", "_k")); X["nb"] = q[q.e_k <= q.e].groupby(["date", "sym"]).size().reindex(pd.MultiIndex.from_frame(X[["date", "sym"]])).to_numpy(); X["na"] = q.groupby(["date", "sym"]).size().reindex(pd.MultiIndex.from_frame(X[["date", "sym"]])).to_numpy()
for k, n in (("nb", "進場當下"), ("na", "整天（偷看）")):
    z = X[k] >= 4; m, se, t = cdiff(X.edge, X.date, z); P(f"Y2d {n}：≥4 家 {X.edge[z].mean():+.2f}（{z.sum()} 筆）、<4 家 {X.edge[~z].mean():+.2f}（{(~z).sum()} 筆），差 {m:+.2f} ± {se:.2f}（t {t:.2f}）→ {'成功' if m>0 and t>=2 else '沒成功'}")
# ---- Y1B
B = A[(A.date <= "2023-12-31") & ~A.sym.isin(["BTC", "ETH"])].copy(); big = A[A.sym.isin(["BTC", "ETH"])].groupby(["date", "d"]).e.min().rename("be"); B = B.merge(big, on=["date", "d"], how="left")
for n, x in (("要有 60 天歷史（exam.py）", B[B.h60]), ("只要前 10 天", B)):
    P(show(f"Y1B(a) 全部日子，{n}", x)); P(show(f"Y1B(b) 拿掉進場當下或之前 BTC／ETH 已同方向，{n}", x[~(x.be <= x.e)])); P(show(f"Y1B 登記版（整天，偷看），{n}", x[x.be.isna()])); show(f"   嚴格早於才拿掉，{n}", x[~(x.be < x.e)])
show("   (b) 2021 年起", B[(B.date >= "2021") & ~(B.be <= B.e)])
# ---- 定義敏感度
for nm, kw, rk in (("格子用前一天的 ADR", dict(va_adr="prev"), {}), ("5 分 K 收盤用最後一筆", {}, dict(strict=False)), ("不看暴衝", {}, dict(strict=True, usej=False)), ("格子 2.5 點", dict(binw=2.5), {}), ("格子 10 點", dict(binw=10.), {})):
    Z = pd.concat([(Mkt(coin(s), days, **kw) if kw else M[s]).run(**({"strict": True} | rk)).assign(sym=s) for s in COINS]); show(f"[敏感度] {nm} Y1A", Z[Z.date >= "2024-01-01"]); show(f"[敏感度] {nm} Y1B(a)", Z[(Z.date < "2024-01-01") & ~Z.sym.isin(["BTC", "ETH"])])
X.to_csv(f"{CACHE}/y1a_trades.csv", index=False); open(f"{CACHE}/z1.txt", "w").write("\n".join(L))
