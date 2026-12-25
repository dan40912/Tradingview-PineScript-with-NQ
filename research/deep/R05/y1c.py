"""Y1C：美股 5 分 K 的 I2（60 天）；Y1D：小時線粗版（先校正再考）。用法：y1c.py c｜d"""
from common5 import *
ST = f"{W}/stocks/"
def from_bars(sym, ds, O, H, L, C, V, step):
    """5 分 K 放進 1 分鐘網格：整根放在該根第一分鐘；另外給一個收盤放在第 5 分鐘的版本當訊號用。"""
    n = len(ds); X = [np.full((n, 1440), np.nan) for _ in range(5)]
    for A, b in zip(X, (O, H, L, C, V)): A[:, 930:1320:step] = b
    g = mk(sym, ds, *X); S = np.full((n, 1440), np.nan); S[:, 934:1320:5] = g.c[:, 930:1320:5]; g.S = S; return g
def bars5(sym, d):
    d = d[(d.time >= "09:30") & (d.time < "16:00") & (d.volume > 0)]; ds = np.array(sorted(d.date.unique())); i = np.searchsorted(ds, d.date); k = (d.time.str[:2].astype(int) * 60 + d.time.str[3:].astype(int) - 570).to_numpy() // 5; R = []
    for c in ("open", "high", "low", "close", "volume"): A = np.full((len(ds), 78), np.nan); A[i, k] = d[c]; R.append(A)
    return from_bars(sym, ds.astype("U10"), *R, 5)
@njit(cache=True)
def shock5(S, e):
    k = [S[x] for x in range(max(0, e - 30), e) if np.isfinite(S[x])]; m = 0.0
    for j in range(len(k) - 1): m = max(m, abs(k[j + 1] - k[j]))
    return m
@njit(cache=True)
def tr(O, H, L, C, S, op, val, vah):
    e, d = R4i2(S, op, val, vah)
    if e < 0: return -1, 0, 0.0, 0.0
    e = D._next(O, e, e + 60)
    if e < 0 or shock5(S, e) >= 250: return -1, 0, 0.0, 0.0
    x, nt = R4edge(O, H, L, C, e, d); return e, d, x, nt
R4i2, R4edge = R4.i2, R4.edge
@njit(parallel=True, cache=True)
def many(O, H, L, C, S, op, ov, oh, P):
    n = len(P); r = np.zeros((n, 3))
    for a in prange(n):
        for i in range(P.shape[1]):
            j = P[a, i]
            if not (np.isfinite(op[i]) and np.isfinite(ov[j])): continue
            e, d, x, nt = tr(O[i], H[i], L[i], C[i], S[i], op[i], op[i] + ov[j], op[i] + oh[j])
            if e >= 0: r[a, 0] += 1; r[a, 1] += nt; r[a, 2] += x
    return r
def trades(g, ok):
    val, vah = va(g); R = []
    for i in np.where(ok & g.trad & np.isfinite(val) & np.isfinite(g.op))[0]:
        e, d, x, nt = tr(g.o[i], g.h[i], g.l[i], g.c[i], g.S[i], g.op[i], val[i], vah[i])
        if e >= 0: R.append((g.dates[i], g.sym, e, d, x, nt))
    return pd.DataFrame(R, columns="date sym e d x net".split()), val, vah
def nq(): g = D.load("NQ"); return g
def agg(g, m):
    s = slice(930, 1320); f = lambda A, op: (lambda B: np.array([[op(r) for r in d] for d in B]))(A[:, s].reshape(len(A), 390 // m, m)) if False else None
    import warnings; warnings.simplefilter("ignore"); k = 390 // m; R = [A[:, s].reshape(len(A), k, m) for A in (g.O, g.H, g.L, g.C, g.V)]; first = lambda B: np.where(np.isfinite(B).any(2), np.take_along_axis(B, np.argmax(np.isfinite(B), 2)[..., None], 2)[..., 0], np.nan); last = lambda B: first(B[..., ::-1])
    return first(R[0]), np.nanmax(R[1], 2), np.nanmin(R[2], 2), last(R[3]), np.where(np.isfinite(R[4]).any(2), np.nansum(R[4], 2), np.nan)
if sys.argv[1] == "c":
    g = nq(); a = mk("NQ", g.dates, g.O, g.H, g.L, g.C, g.V); a.prev = g.prev.copy(); k = np.isfinite(g.adr); A = i2_trades(a, ok=k & (g.prev >= 0)); b = from_bars("NQ", g.dates, *agg(g, 5), 5); b.trad = g.trad; a.trad = g.trad; A = i2_trades(a, ok=k & (g.prev >= 0)); b.prev = g.prev.copy(); B, *_ = trades(b, k & (g.prev >= 0)); m = A.merge(B, on="date", how="outer", suffixes=("", "5")); same = ((m.d == m.d5) & (m.e == m.e5)).sum(); agr = same / len(m); out = [f"NQ 5 分 K 做法 vs 1 分 K：1 分 K {len(A)} 筆、5 分 K {len(B)} 筆，日期、方向、進場都相同 {same}／{len(m)} ＝ {agr*100:.0f}% → {'可以考' if agr >= .9 else '只當參考'}", f"方向優勢 1 分 K {A.x.mean():+.1f}、5 分 K {B.x.mean():+.1f}", ""]
    Dt = pd.read_csv(ST + "5m.csv.gz"); Dt = Dt[Dt.date <= "2026-12-23"]; late = Dt[(Dt.time > "13:00") & (Dt.time < "16:00")].groupby("date").size(); Dt = Dt[Dt.date.isin(late.index) | (Dt.time < "13:00")];   # 半天日的 13:00 收盤競價不算（核對代理抓到）
    G = [bars5(s, q) for s, q in Dt.groupby("sym")]; full = max(G, key=lambda g: len(g.dates)).dates; T = []; rng = np.random.default_rng(5); base = None; tot = np.zeros((1001, 3))
    days = [d for d in full if all(d in set(g.dates) for g in G) and all(g.trad[list(g.dates).index(d)] and np.isfinite(g.adr[list(g.dates).index(d)]) for g in G)]; P = np.vstack([np.arange(len(days))] + [rng.permutation(len(days)) for _ in range(1000)])
    for g in G:
        q, val, vah = trades(g, np.isfinite(g.adr)); T.append(q); i = np.searchsorted(g.dates, days); tot += many(g.o[i], g.h[i], g.l[i], g.c[i], g.S[i], g.op[i], val[i] - g.op[i], vah[i] - g.op[i], P)
    T = pd.concat(T); T.to_csv(f"{W}/cache/y1c.csv", index=False); Q = T[T.date.isin(days)]; assert len(Q) == tot[0, 0] and abs(Q.x.sum() - tot[0, 2]) < 1e-6; v = tot[:, 2] / tot[:, 0]; p = (1 + (v[1:] >= v[0]).sum()) / 1001; m, t, *_ = st(Q.x, Q.date)
    out += [f"{len(G)} 檔、{len(days)} 個共同交易日（{days[0]}～{days[-1]}）"] + HD + [line("**I2 v1（主考 Y1C）**", Q, f"{v[1:].mean():+.1f}（{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f}）、{p:.3f}"), line("　做空", Q[Q.d == -1]), line("　做多", Q[Q.d == 1]), line("　每天只算一次（會偷看，不可引用）", Q.groupby("date")[["x", "net"]].mean().reset_index())] + [line(f"　{k}", w) for k, w in Q.groupby(Q.date.str[:7])]
    save("out_y1c.md", out + ["", f"判定：Y1C {judge(m, t, Q.net.mean(), p)}{'' if agr >= .9 else '（只當參考）'}"])
else:
    def coarse(sym, ds, O, H, L, C, V, prev=None, ok=None):
        """O..V：天 × 7 根小時線（最後一根半小時）。第一根收回區內 → 10:30 進，抱到 11:30 那根收盤。"""
        r = np.nanmax(H, 1) - np.nanmin(L, 1); n = len(ds); full = np.isfinite(C[:, 4:]).any(1); adr = np.full(n, np.nan); q = []; j = -1; R = []
        for i in range(n):
            if len(q) >= 10: adr[i] = np.mean(q[-10:])
            p = j if prev is None else prev[i]
            if p >= 0 and np.isfinite(adr[i]) and full[i] and (ok is None or ok[i]) and np.isfinite([O[i, 0], C[i, 0], O[i, 1], C[i, 2]]).all():
                f = 255.2 / adr[i]; w = np.isfinite(C[p]); a, _, b = D._va(H[p][w] * f, L[p][w] * f, C[p][w] * f, V[p][w], 5.0, .7, 0); o = O[i, 0] * f; c = C[i, 0] * f; d = -1 if o > b else 1 if o < a else 0
                if d and a <= c <= b: x = d * (C[i, 2] - O[i, 1]) / adr[i] * 100; R.append((ds[i], sym, d, x, x - 2.4 / 2.552))
            if np.isfinite(C[i]).any(): j = i
            if full[i]: q.append(r[i])
        return pd.DataFrame(R, columns="date sym d x net".split())
    h = lambda g: [np.concatenate([a, b], 1) for a, b in zip(agg60(g.O, g.H, g.L, g.C, g.V, 930, 6), agg60(g.O, g.H, g.L, g.C, g.V, 1290, 1))]
    def agg60(O, H, L, C, V, s, k):
        class Q: pass
        import warnings; warnings.simplefilter("ignore"); m = 60 if k == 6 else 30; R = [A[:, s:s + k * m].reshape(len(A), k, m) for A in (O, H, L, C, V)]; first = lambda B: np.where(np.isfinite(B).any(2), np.take_along_axis(B, np.argmax(np.isfinite(B), 2)[..., None], 2)[..., 0], np.nan); return first(R[0]), np.nanmax(R[1], 2), np.nanmin(R[2], 2), first(R[3][..., ::-1]), np.where(np.isfinite(R[4]).any(2), np.nansum(R[4], 2), np.nan)
    g = nq(); K = [coarse("NQ", g.dates, *h(g), prev=g.prev, ok=g.trad & np.isin(g.seg, ["S1", "S2", "S3"]))]
    for s in ("BTC", "ETH"): q = grid(s, "2017-08-17", "2023-12-29"); K.append(coarse(s, q.dates, *h(q), ok=q.trad & enough(q)))
    K = pd.concat(K); m, t, *_ = st(K.x, K.date); hd = ["| 組 | 筆數（日期數） | 走對比例 | 扣成本 % ADR（t） | 走勢 % ADR（t） | 95% 區間 |", "|---|---:|---:|---:|---:|---|"]; L = lambda nm, T: line(nm, T).rsplit("|", 2)[0] + "|"; out = ["## 校正（都是看過的資料）"] + hd + [L("合併", K)] + [L(f"　{s}", K[K.sym == s]) for s in ("NQ", "BTC", "ETH")] + ["", f"合併 t {t:.2f} → {'可以考' if t >= 2 else '考不出來，不算成功也不算失敗'}"]
    if t >= 2:
        Dt = pd.read_csv(ST + "1h.csv.gz"); Dt = Dt[(Dt.date <= "2026-12-23") & (Dt.volume > 0)]; slot = {f"{a:02d}:30": a - 9 for a in range(9, 16)}; T = []
        for s, d in Dt[Dt.time.isin(slot)].groupby("sym"):
            ds = np.array(sorted(d.date.unique())); i = np.searchsorted(ds, d.date); k = d.time.map(slot).to_numpy(); R = []
            for c in ("open", "high", "low", "close", "volume"): A = np.full((len(ds), 7), np.nan); A[i, k] = d[c]; R.append(A)
            T.append(coarse(s, ds, *R))
        T = pd.concat(T); T.to_csv(f"{W}/cache/y1d.csv", index=False); m, t, *_ = st(T.x, T.date); J = "成功" if t >= 2 and T.net.mean() > 0 else "失敗" if m <= 0 or m + 1.96 * abs(m / t) < 4 / 2.552 else "還不夠"; out += ["", f"## 考試：{T.sym.nunique()} 檔美股小時線"] + hd + [L("**粗版 I2（主考 Y1D）**", T), L("　做空", T[T.d == -1]), L("　做多", T[T.d == 1])] + [L(f"　{y}", T[T.date.str[:4] == y]) for y in ("2024", "2025", "2026")] + [L("　每天只算一次（會偷看，不可引用）", T.groupby("date")[["x", "net"]].mean().reset_index()), "", f"判定：Y1D {J}"]
    save("out_y1d.md", out)
