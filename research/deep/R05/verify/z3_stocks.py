"""Y1C（100 檔 5 分 K）、Y1D（小時線粗版＋校正）。"""
from z_core import *
sys.path.insert(0, os.path.join(DEEP, "lib")); import deep as D
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 1000; L = []; HALF = {"2024-07-03", "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24", "2026-11-27", "2026-12-24"}
def P(x): print(x, flush=True); L.append(x)
def table(fn, bar, first=570, nb_=None):
    d = pd.read_csv(f"{W}/stocks/{fn}.csv.gz"); d = d[~((d.time == "13:00") & d.date.isin(HALF))]; m = d.time.str[:2].astype(int) * 60 + d.time.str[3:].astype(int); d["k"] = (m - first) // bar; d = d[(d.k >= 0) & (d.k < nb_) & ((m - first) % bar == 0)]
    S = sorted(d.sym.unique()); T = sorted(d.date.unique()); a = {}
    for c in ("open", "high", "low", "close", "volume"):
        x = np.full((len(S), len(T), nb_), np.nan); x[pd.Categorical(d.sym, S).codes, pd.Categorical(d.date, T).codes, d.k] = d[c]; a[c] = x
    return S, T, a
# ================= Y1C =================
class G5:
    """5 分 K：每天前面補 6 根空的（09:00～09:29 沒資料），攤平成連續陣列。"""
    def __init__(self, a, days, prev=None, full=None, binw=5.0, scale=True):
        n, k = a[0].shape; q = np.full((5, n, 6), np.nan); self.o, self.h, self.l, self.c, self.v = (np.concatenate([q[i], a[i]], 1).ravel() for i in range(5)); self.days = days; self.s0 = np.arange(n) * 84 + 6; s = self.s0
        last = np.array([last_in(self.c, x, x + 78) - x for x in s]); self.full = (last * 5 + 4 > 209) if full is None else full; self.rng = np.array([day_range(self.h, self.l, x, x + 78) for x in s]); self.adr = adr10(self.rng, self.full); self.f = REFV / self.adr if scale else np.ones(n)
        if prev is None:
            prev = np.full(n, -1); j = -1
            for i in range(n):
                prev[i] = j
                if last[i] >= 0: j = i
        self.val = np.full(n, np.nan); self.vah = self.val.copy()
        for i in range(n):
            j = prev[i]
            if j >= 0 and np.isfinite(self.f[i]): self.val[i], self.vah[i] = value_area(self.h, self.l, self.v, s[j], s[j] + 78, binw / self.f[i])
        self.op = self.o[s]; self.ok = self.full & np.isfinite(self.val) & np.isfinite(self.f) & np.isfinite(self.op)
    def run(self, strict=True):
        R = [(self.days[i],) + i2(self.o, self.h, self.l, self.c, self.s0[i], self.val[i], self.vah[i], self.f[i], 5, strict) for i in np.where(self.ok)[0]]
        t = pd.DataFrame(R, columns=["date", "e", "d", "pts", "rev"]); t = t[t.e >= 0].reset_index(drop=True); t["net"] = t.pts - COST; t["edge"] = (t.pts - t.rev) / 2; return t
g = D.load("NQ"); n = len(g.dates); R5 = slice(930, 1320)
def agg(x, k):
    """1 分 K（n×390）→ k 分 K。"""
    o, h, l, c, v = (y[:, R5].reshape(n, -1, k) for y in x); nz = np.isfinite(c); any_ = nz.any(2); first = np.argmax(nz, 2); lastk = k - 1 - np.argmax(nz[:, :, ::-1], 2); I, J = np.indices(any_.shape)
    hh = np.where(nz, h, -np.inf).max(2); ll = np.where(nz, l, np.inf).min(2); return [np.where(any_, y, np.nan) for y in (o[I, J, first], hh, ll, c[I, J, lastk], np.nansum(v, 2))]
nq5 = agg((g.O, g.H, g.L, g.C, g.V), 5)
for scale in (True, False):
    Q = G5(nq5, list(g.dates), prev=g.prev, full=g.trad, scale=scale); a5 = Q.run(); f1 = REFV / g.adr if scale else np.ones(n); r1 = []
    for i in np.where(g.trad & (g.prev >= 0) & np.isfinite(g.adr))[0]:
        va = value_area(g.H[g.prev[i]], g.L[g.prev[i]], g.V[g.prev[i]], 930, 1320, 5 / f1[i]); r1.append((g.dates[i],) + i2(g.O[i], g.H[i], g.L[i], g.C[i], 930, va[0], va[1], f1[i], 1, True))
    a1 = pd.DataFrame(r1, columns=["date", "e", "d", "pts", "rev"]); nd = len(a1); a1 = a1[a1.e >= 0]; a5 = a5[a5.date.isin(g.dates[np.isfinite(g.adr)])]; m = a1.merge(a5, on="date", how="outer", suffixes=("1", "5")); same = (m.e1 == m.e5) & (m.d1 == m.d5)
    P(f"NQ 5 分 K vs 1 分 K（{'縮放' if scale else '不縮放'}）：1 分 {len(a1)} 筆、5 分 {len(a5)} 筆、完全相同 {same.sum()}；占聯集 {same.mean()*100:.1f}%、占 1 分版 {same.sum()/len(a1)*100:.1f}%、占 5 分版 {same.sum()/len(a5)*100:.1f}%；逐日（含都沒訊號）一致 {100*(1-(~same).sum()/nd):.1f}%；同天同方向占聯集 {(m.d1==m.d5).mean()*100:.1f}%")
S, T, a = table("5m", 5, nb_=78); T = np.array(T); keep = T <= "2026-12-23"; T = T[keep]; a = {k: v[:, keep] for k, v in a.items()}; full = np.array([d not in HALF for d in T]); GG = {}; X = []
for i, s in enumerate(S):
    # 當天要有 5 分 K 到 13:00 之後才算完整；半天日不做、不算進振幅
    GG[s] = G5([a[k][i] for k in ("open", "high", "low", "close", "volume")], list(T), full=full & (np.isfinite(a["close"][i])[:, 42:].any(1))); X.append(GG[s].run().assign(sym=s))
X = pd.concat(X, ignore_index=True); X.to_csv(f"{CACHE}/y1c_trades.csv", index=False)
ok = np.array([GG[s].ok for s in S]); w = np.where(ok.any(0))[0]; P(f"Y1C 可考 {len(w)} 天（{T[w][0]}～{T[w][-1]}），{len(S)} 檔")
O, H, Lo, C = (np.array([getattr(GG[s], k) for s in S]) for k in "ohlc"); s0 = GG[S[0]].s0[w]; op, f, val, vah = (np.array([getattr(GG[s], k)[w] for s in S]) for k in ("op", "f", "val", "vah")); f = np.where(ok[:, w], f, np.nan); rv, ru = (val - op) * f, (vah - op) * f
@nb.njit(parallel=True, cache=True)
def plac(O, H, Lo, C, S, op, f, rv, ru, perm):
    R, D = perm.shape; K = O.shape[0]; out = np.zeros((R, 2))
    for r in nb.prange(R):
        n = 0; tot = 0.0
        for x in range(D):
            j = perm[r, x]
            for k in range(K):
                if not (rv[k, j] == rv[k, j] and f[k, x] == f[k, x]): continue
                e, d, a, b = i2(O[k], H[k], Lo[k], C[k], S[x], op[k, x] + rv[k, j] / f[k, x], op[k, x] + ru[k, j] / f[k, x], f[k, x], 5, True)
                if e >= 0: n += 1; tot += (a - b) / 2
        out[r, 0] = n; out[r, 1] = tot
    return out
rng = np.random.default_rng(77); perm = np.array([np.arange(len(w))] + [rng.permutation(len(w)) for _ in range(NP)]); o = plac(O, H, Lo, C, s0, op, f, rv, ru, perm); v = o[:, 1] / o[:, 0]; p = (1 + (v[1:] >= v[0] - 1e-12).sum()) / (NP + 1); assert abs(v[0] - X.edge.mean()) < 1e-6, (v[0], X.edge.mean())
P(show("Y1C 合併", X, p, f"假價位平均 {v[1:].mean():+.2f}、標準差 {v[1:].std():.2f}、筆數 {o[1:,0].mean():.0f}")); show("  多", X[X.d == 1]); show("  空", X[X.d == -1]); show("  11-11 以前", X[X.date <= "2026-11-11"]); show("  11-12 以後", X[X.date > "2026-11-11"])
dm = X.groupby("date").edge.agg(["mean", "size"]); P(f"  每天先平均再平均 {dm['mean'].mean():+.2f}（t {dm['mean'].mean()/dm['mean'].std(ddof=1)*len(dm)**.5:.2f}）；最多筆的 3 天：{dm.sort_values('size').tail(3).round(1).to_dict('index')}")
# ================= Y1D =================
def rough(o, h, l, c, v, days, full, prev, seg=None, tradable=None, nb7=7):
    """o..v：天×7（09:30 起每小時一根）。full＝可算進振幅；prev＝前一天位置。"""
    n = len(days); rg = np.where(np.isfinite(h).any(1), np.nanmax(np.where(np.isfinite(h), h, -np.inf), 1) - np.nanmin(np.where(np.isfinite(l), l, np.inf), 1), np.nan); adr = adr10(rg, full); R = []
    for i in range(n):
        j = prev[i]
        if j < 0 or not np.isfinite(adr[i]) or not tradable[i] or not np.isfinite([o[i, 0], c[i, 0], o[i, 1], c[i, 2]]).all(): continue
        val, vah = value_area(h[j], l[j], v[j], 0, h.shape[1], 5 * adr[i] / REFV); q = o[i, 0]; d = -1 if q > vah else (1 if q < val else 0)
        if d and val <= c[i, 0] <= vah: R.append((days[i], d, 100 * d * (c[i, 2] - o[i, 1]) / adr[i]))
    return pd.DataFrame(R, columns=["date", "d", "ret"])
def rep(n, x):
    m, se, t, N, G = ct(x.ret, x.date); u = m + 1.96 * se; P(f"{n}：{N} 筆 {G} 天，走勢 {m:+.2f}% ADR ± {se:.2f}（t {t:.2f}），上限 {u:+.2f}%（{u*2.552:+.1f} 點），扣成本 {m-0.94:+.2f}%"); return m, se, t
h1 = agg((g.O, g.H, g.L, g.C, g.V), 30)           # 半小時先做，再兩兩合併成 09:30 起的小時線（最後一根只有半小時）
def hour(z):
    o, h, l, c, v = [np.concatenate([y, np.full((len(y), 1), np.nan)], 1).reshape(len(y), 7, 2) for y in z]; a = np.isfinite(o)
    with np.errstate(all="ignore"): return [np.where(a[..., 0], o[..., 0], o[..., 1]), np.fmax(h[..., 0], h[..., 1]), np.fmin(l[..., 0], l[..., 1]), np.where(a[..., 1], c[..., 1], c[..., 0]), np.nansum(v, 2) * np.where(a.any(2), 1, np.nan)]
N1 = rough(*hour(h1), g.dates, g.last > 209, g.prev, tradable=g.trad); seg = dict(zip(g.dates, g.seg)); N1 = N1[N1.date.map(seg).isin(["S1", "S2", "S3"])]; cal = [N1.assign(sym="NQ")]; rep("  校正 NQ S1～S3", N1)
cd = [d for d in spy_days() if d <= "2023-12-31"]; di = didx(cd) * 1440 + 570
for s in ("BTC", "ETH"):
    z = coin(s); k = di[:, None] + np.arange(390)[None]; m = [y[k] for y in z]; n0 = n; n = len(cd); R5s = R5; R5 = slice(0, 390); q = hour(agg(m, 30)); R5 = R5s; n = n0; hs = np.isfinite(q[3]).any(1); fu = np.isfinite(q[3][:, 4:]).any(1); pv = np.full(len(cd), -1); j = -1
    for i in range(len(cd)):
        pv[i] = j
        if hs[i]: j = i
    x = rough(*q, np.array(cd), fu, pv, tradable=fu); rep("  校正 " + s, x); cal.append(x.assign(sym=s))
cm, cs, ct_ = rep("Y1D 校正合併（NQ＋BTC＋ETH）", pd.concat(cal)); P(f"  → {'校正過，可以考' if ct_ >= 2 else '校正沒過 → 考不出來'}")
S, T, a = table("1h", 60, nb_=7); T = np.array(T); keep = T <= "2026-12-23"; T = T[keep]; a = {k: v[:, keep] for k, v in a.items()}; half = np.array([d in HALF for d in T])
for nm, need, trh in (("", 6, False), ("（半天日也做）", 6, True), ("（資料不全的日子照用）", 1, False)):
    Z = []
    for i, s in enumerate(S):
        q = [a[k][i] for k in ("open", "high", "low", "close", "volume")]; nbar = np.isfinite(q[3]).sum(1); good = (nbar >= need); fu = good & ~half; pv = np.where(np.r_[False, (good | (half & (nbar >= 3)))[:-1]], np.arange(len(T)) - 1, -1); Z.append(rough(*q, T, fu, pv, tradable=(~half | trh)).assign(sym=s))
    Z = pd.concat(Z); m, se, t = rep(f"Y1D 主考 99 檔{nm}", Z)
    if not nm: Z.to_csv(f"{CACHE}/y1d_trades.csv", index=False); rep("  多", Z[Z.d == 1]); rep("  空", Z[Z.d == -1]); [rep("  " + y, Z[Z.date.str[:4] == y]) for y in ("2024", "2025", "2026")]
open(f"{CACHE}/z3.txt", "w").write("\n".join(L))
