"""次要攻擊：X1。同一天的假價位、同一分鐘隨機日對照；I2 和「跟美股連動」的關係。"""
from rt4 import *
INTO = np.array([1, -1, -1, 1])
@njit(parallel=True, cache=True)
def run(P, PA, days, O, H, L, C, REF, DL, INTO):
    out = np.full((P.shape[0], len(days), 2, 4), np.nan)
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i = days[x]
            for a in range(2):
                j = PA[r, x] if a else P[r, x]
                for t_ in range(4):
                    s = D.sig_sweep(H[i], L[i], C[i], REF[i, a] + DL[j, a, t_], INTO[t_], a == 1)
                    if s >= 0: s = D._next(O[i], s, s + 60)
                    if s >= 0: out[r, x, a, t_] = edge(O[i], H[i], L[i], C[i], s, INTO[t_], 55.0, 145.0, 539 if a else 1109)[0]
    return out
N = 1000
G = {s: grid(s) for s in ("BTC", "ETH")}; A = {}
for s, g in G.items():
    v = va(g); lv = np.column_stack([*v, g.ph, g.pl]); fst = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in g.o[:, :60]]); REF = np.column_stack([g.op, fst]); DL = lv[:, None, :] - REF[:, :, None]; A[s] = (REF, DL, g.trad & np.isfinite(DL).all((1, 2)), pd.DataFrame(g.c).ffill(axis=1).to_numpy())
ok = A["BTC"][2] & A["ETH"][2]; days = np.where(ok)[0]; y = G["BTC"].yr[days]
def grp(v, m=5):
    q = np.zeros(len(days), int)
    for u in set(y): k = y == u; q[k] = u * 100 + pd.qcut(pd.Series(v[k]).rank(method="first"), m, labels=False).to_numpy()
    return q
gB, gE = (np.nan_to_num(G[s].gap)[days] for s in ("BTC", "ETH")); aB, aE = (np.nan_to_num(A[s][0][:, 1] - G[s].pc)[days] for s in ("BTC", "ETH"))     # 09:30 的跳空、18:00 的跳空
out = [f"X1 主統計的假價位（{N} 次）", "| 對調方式 | 真 | 假價位平均（5%～95%） | p | 早盤 p | 亞洲 p |", "|---|---:|---|---:|---:|---:|"]
def perm(v, n_, first, rng, m):
    q = grp(v, m); P = np.tile(days, (n_, 1)); ws = [np.where(q == u)[0] for u in np.unique(q)]
    for r in range(first, n_):
        for w in ws: P[r, w] = rng.permutation(days[w])
    return P
for nm, joint, m, fix in (("第一版（亞洲也用 09:30 跳空＝用到未來）", False, 5, False), ("修正版：亞洲用 18:00 跳空，各自對調", False, 5, True), ("修正版，兩個商品用同一天的假價位", True, 5, True), ("修正版，同一天、跳空 20 組", True, 20, True)):
    rng = np.random.default_rng(1); S = np.zeros((N + 1, 2, 2)); keep = []
    for c in range(0, N + 1, 50):
        n_ = min(50, N + 1 - c); f = int(c == 0); Ps = []
        for v, va_ in (((gB + gE, aB + aE),) * 2 if joint else ((gB, aB), (gE, aE))):
            if joint and Ps: Ps.append(Ps[0]); continue
            P = perm(v, n_, f, rng, m); Ps.append((P, perm(va_, n_, f, rng, m) if fix else P))
        for (s, g), (P, PA) in zip(G.items(), Ps):
            REF, DL, _, Cf = A[s]; o = run(P, PA, days, g.o, g.h, g.l, g.c, REF, DL, INTO); S[c:c+n_, :, 0] += np.nansum(o, (1, 3)); S[c:c+n_, :, 1] += np.isfinite(o).sum((1, 3))
            if c == 0: keep.append(o[0])
    pv = lambda v: (1 + (v[1:] >= v[0]).sum()) / (N + 1); v = S[:, :, 0].sum(1) / S[:, :, 1].sum(1); e, z = S[:, 0, 0] / S[:, 0, 1], S[:, 1, 0] / S[:, 1, 1]; out.append(f"| {nm} | {v[0]:+.2f} | {v[1:].mean():+.2f}（{np.quantile(v[1:], .05):+.2f}～{np.quantile(v[1:], .95):+.2f}） | {pv(v):.3f} | {pv(e):.3f} | {pv(z):.3f} |"); print(out[-1], flush=True)
# 同商品、同年、同方向、同一分鐘的其他日子
SL = np.arange(5, 1055, 5)
@njit(parallel=True, cache=True)
def pre(O, H, L, C, SL):
    X = np.full((len(O), len(SL)), np.nan)
    for i in prange(len(O)):
        for k in range(len(SL)):
            s = SL[k]
            if 485 < s < 930: continue
            e = D._next(O[i], s, s + 60)
            if e >= 0: X[i, k] = edge(O[i], H[i], L[i], C[i], e, 1, 55.0, 145.0, 539 if s <= 485 else 1109)[0]
    return X
INTO = np.array([1, -1, -1, 1]); R = []
for s, o in zip(G, keep):
    g = G[s]; X = pre(g.o, g.h, g.l, g.c, SL); B = {u: np.nanmean(X[days][y == u], 0) for u in set(y)}; REF, DL, *_ = A[s]
    for x, i in enumerate(days):
        for a in range(2):
            for t_ in range(4):
                if not np.isfinite(o[x, a, t_]): continue
                e = D.sig_sweep(g.h[i], g.l[i], g.c[i], REF[i, a] + DL[i, a, t_], INTO[t_], a == 1); R.append((g.dates[i], s, a, t_, o[x, a, t_], INTO[t_] * B[y[x]][e // 5 - 1]))
R = pd.DataFrame(R, columns="date sym a t x b".split()); R["d"] = R.x - R.b; out.append(f"同一分鐘、同方向、同年其他日的平均 {R.b.mean():+.2f}；X1 扣掉它 {R.d.mean():+.2f}（以日期分組 t {t(R.d, R.date):.2f}）；做多 {R.d[R.t.isin([0, 3])].mean():+.2f}、做空 {R.d[R.t.isin([1, 2])].mean():+.2f}"); mo = R.date.str[:7]; out.append(f"X1 以月分組的 t {t(R.x, mo):.2f}；95% 上限 {R.x.mean() + 1.96*R.x.mean()/t(R.x, R.date):+.1f} 點，成本 2.4 點")
# I2 和美股連動
T = pd.read_csv(os.path.join(W, "cache", "rt4", "i2.csv")); q = pd.read_csv(os.path.join(HERE, "..", "..", "daily", "QQQ_adj.csv.gz")).set_index("date"); r = np.log(q.close).diff(); out += ["", "I2 v1（加密貨幣）照過去 60 天和 QQQ 的相關分三組："]
for s in G: g = G[s]; c = pd.Series(np.log(pd.DataFrame(g.C[:, 930:1320]).ffill(axis=1).to_numpy()[:, -1]), g.dates).diff(); cr = c.rolling(60).corr(r.reindex(c.index)).shift(1); m = T.sym == s; T.loc[m, "cr"] = cr.reindex(T.date[m]).to_numpy()
T["k"] = pd.qcut(T.cr, 3, labels=False); out.append("、".join(f"{['低', '中', '高'][k]}（相關 {z.cr.mean():.2f}）{z.x.mean():+.1f}（t {t(z.x, z.date):.2f}、{len(z)} 筆）" for k, z in T.dropna(subset=["k"]).astype({"k": int}).groupby("k")))
save("out_a7.md", out)
