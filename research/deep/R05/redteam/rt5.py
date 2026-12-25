"""第 5 輪紅隊共用：建立 10 個幣 2017～2026 的交易與「同一分鐘做多」對照表（中間檔放 $W/cache/rt5），以及假價位引擎。
訊號、出場沿用 R04/redteam/rt4.py（第 4 輪自己重寫、逐筆核對過），所以這裡攻擊的是推論，不是重寫。用法：rt5.py build 幣"""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "2")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); from common5 import *; HERE = os.path.join(HERE, "redteam")
R5 = f"{W}/cache/rt5"; os.makedirs(R5, exist_ok=True); SL = np.arange(935, 1110, 5)
@njit(cache=True, parallel=True)
def longs(O, H, L, C, sl):
    n = len(O); r = np.full((n, len(sl)), np.nan)
    for i in prange(n):
        for k in range(len(sl)):
            if np.isfinite(O[i, sl[k]]): r[i, k] = R4.edge(O[i], H[i], L[i], C[i], sl[k], 1)[0]
    return r
@njit(cache=True, parallel=True)
def plac(O, H, L, C, op, ov, oh, P):
    """假價位：第 a 次把第 i 天的價值區換成第 P[a,i] 天的（相對開盤的距離）。回傳進場 slot、方向、方向優勢、淨點。"""
    m, n = P.shape; E = np.full((m, n), -1, np.int16); Dd = np.zeros((m, n), np.int8); X = np.zeros((m, n), np.float32); N = np.zeros((m, n), np.float32)
    for a in prange(m):
        for i in range(n):
            j = P[a, i]
            if j < 0 or not (np.isfinite(op[i]) and np.isfinite(ov[j])): continue
            e, d = R4.i2(C[i], op[i], op[i] + ov[j], op[i] + oh[j])
            if e < 0: continue
            e = D._next(O[i], e, e + 60)
            if e < 0 or D.shock(C[i], e) >= 250: continue
            x, nt = R4.edge(O[i], H[i], L[i], C[i], e, d); E[a, i] = e; Dd[a, i] = d; X[a, i] = x; N[a, i] = nt
    return E, Dd, X, N
def fm(q, c="x"): return f"{len(q)}（{q.date.nunique()}） | {q[c].mean():+.1f}（{D.tday(q[c].to_numpy(), q.date.to_numpy()):.2f}）" if len(q) > 5 else f"{len(q)} | —"
def dif(u, w, c="x"):
    a, b = u[c].to_numpy(float), w[c].to_numpy(float); r = np.r_[(a - a.mean()) / len(a), -(b - b.mean()) / len(b)]; h = pd.Series(r).groupby(np.r_[u.date, w.date]).sum(); d = a.mean() - b.mean(); return d, d / np.sqrt((h**2).sum() * len(h) / (len(h) - 1))
def out(n, o): open(os.path.join(HERE, n), "w").write("\n".join(o) + "\n"); print("\n".join(o))
def load(rule="I2"):
    """era：R4＝第 4 輪 BTC、ETH；Y1B＝8 個小幣到 2023；Y1A＝2024 起（登記的共同日）。ctl＝同一分鐘、同方向、同一幣同一年其他日子的平均。"""
    T = pd.concat([pd.read_csv(f"{R5}/{rule}_{s}.csv") for s in COINS], ignore_index=True); T["ex"] = T.x - T.ctl; return T[T.era.notna()].reset_index(drop=True)
if __name__ == "__main__" and sys.argv[1] == "build":
    s = sys.argv[2]; g = grid(s, "2017-08-17", "2026-12-23"); v = va(g); en = enough(g); new = g.dates >= "2024-01-01"; M = [set(np.load(f"{W}/cache/coins5/meta_{c}.npz")["dates"]) for c in COINS]; cm = set.intersection(*M)
    era = np.array([("Y1A" if d in cm else "") for d in g.dates], object)
    if s in ("BTC", "ETH"): ok4 = np.isin(g.dates, np.load(f"{W}/cache/x2_{s}.npz")["dates"]); era[ok4 & ~new] = "R4"
    else: era[en & ~new] = "Y1B"
    Xl = longs(g.o, g.h, g.l, g.c, SL); base = g.trad & np.isfinite(v[0]) & (era != ""); I = i2_trades(g, v, ok=base); B = ib_trades(g, v, ok=base)
    for nm, T in (("I2", I), ("IB30", B)):
        T["era"] = era[T.i.to_numpy()]; c = []
        for i, e, d in zip(T.i, T.e, T.d):
            k = np.searchsorted(SL, e); k = min(k, len(SL) - 1); w = (g.yr == g.yr[i]) & base; w[i] = False; c.append(d * np.nanmean(Xl[w, k]))
        T["ctl"] = c; T["gap"] = g.gap[T.i.to_numpy()]; T.to_csv(f"{R5}/{nm}_{s}.csv", index=False)
    np.savez(f"{R5}/day_{s}.npz", dates=g.dates, era=era.astype("U4"), op=g.op, pc=g.pc, val=v[0], vah=v[1], ph=g.ph, pl=g.pl, Xl=Xl, yr=g.yr, adr=g.adr, px=g.O[:, 930], f=g.f)
    print(s, I.groupby("era").x.agg(["size", "mean"]).round(2).to_dict(), B.groupby("era").x.agg(["size", "mean"]).round(2).to_dict(), flush=True)
