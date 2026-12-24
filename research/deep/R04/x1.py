"""X1：回到區間 8 個組合（K 資料），真 vs 假價位。早盤、亞洲 × VAL 多、VAH 空、前日高空、前日低多。"""
from crypto import *
from numba import njit, prange
setup(); N = int(os.environ.get("N", 1000)); INTO = np.array([1, -1, -1, 1])
@njit(parallel=True, cache=True)
def run(P, PA, days, O, H, L, C, Cf, REF, DL):
    out = np.full((P.shape[0], len(days), 2, 4, 2, 2), np.nan)      # 早盤/亞洲 × 價位 × 回區/離區 × (60 分走勢 % ADR, 55／145 方向優勢)
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i = days[x]
            for a in range(2):
                end = 539 if a else 1109; j = PA[r, x] if a else P[r, x]
                for t in range(4):
                    z = REF[i, a] + DL[j, a, t]
                    for w in range(2):
                        sd = INTO[t] if w == 0 else -INTO[t]; s = D.sig_sweep(H[i], L[i], C[i], z, sd, a == 1)
                        if s < 0: continue
                        s = D._next(O[i], s, s + 60)
                        if s < 0: continue
                        out[r, x, a, t, w, 0] = sd * (Cf[i, min(s + 59, 1439)] - O[i, s]) / 2.552
                        out[r, x, a, t, w, 1] = (D.sim(O[i], H[i], L[i], C[i], s, sd, 55.0, 145.0, end)[0] - D.sim(O[i], H[i], L[i], C[i], s, -sd, 55.0, 145.0, end)[0]) / 2
    return out
real, S, CN, DY = [], [], [], []
for sym in ("BTC", "ETH"):
    g = D.load(sym); k = (255.2 / g.adr)[:, None]; O, H, L, C = g.O * k, g.H * k, g.L * k, g.C * k; lv = D.levels(g)[:, :4] * k; Cf = pd.DataFrame(C).ffill(axis=1).to_numpy()
    fst = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in O[:, :60]]); REF = np.column_stack([O[:, 930], fst]); DL = lv[:, None, :] - REF[:, :, None]; ok = g.trad & np.isfinite(DL).all((1, 2)); days = np.where(ok)[0]
    pc = np.array([Cf[g.prev[i], 1319] / k[g.prev[i], 0] * k[i, 0] if g.prev[i] >= 0 else np.nan for i in range(len(k))]); gap = O[:, 930] - pc; gapA = fst - pc      # 亞洲盤用 18:00 的跳空分組（核對代理抓到：原本用隔天 09:30 的跳空，進場時還不知道）
    yr = np.array([int(d[:4]) for d in g.dates]); rng = np.random.default_rng(4); grp = np.zeros(len(days), int); gA = np.zeros(len(days), int)
    for y in set(yr[days]): w = np.where(yr[days] == y)[0]; grp[w] = y * 10 + pd.qcut(pd.Series(gap[days][w]).rank(method="first"), 5, labels=False).to_numpy(); gA[w] = y * 10 + pd.qcut(pd.Series(gapA[days][w]).rank(method="first"), 5, labels=False).to_numpy()
    ws = [np.where(grp == q)[0] for q in np.unique(grp)]; wA = [np.where(gA == q)[0] for q in np.unique(gA)]; ss, cc = [], []; h = np.where(yr[days] >= 2021, 1, 0)
    for c in range(0, N + 1, 100):
        P = np.tile(days, (min(100, N + 1 - c), 1)); PA = P.copy()
        for r in range(len(P)):
            if c + r:
                for w in ws: P[r, w] = rng.permutation(days[w])
                for w in wA: PA[r, w] = rng.permutation(days[w])
        o = run(P, PA, days, O, H, L, C, Cf, REF, DL)
        if c == 0: real.append(o[0])
        ss.append(np.stack([np.nansum(o[:, h == b], 1) for b in (0, 1)], 1)); cc.append(np.stack([np.isfinite(o[:, h == b]).sum(1) for b in (0, 1)], 1))
    S.append(np.concatenate(ss)); CN.append(np.concatenate(cc)); DY.append(g.dates[days])
S, CN = np.stack(S, 1), np.stack(CN, 1)                              # 次 × 商品 × 半 × 盤 × 價位 × 回/離 × 指標
np.savez(os.path.join(D.W, "cache", "x1.npz"), S=S, CN=CN, r0=real[0], r1=real[1], d0=DY[0], d1=DY[1])
def row(nm, sy, hf, a, w, m, t=slice(None)):
    s = S[:, sy][:, :, hf][:, :, :, a][:, :, :, :, t][..., w, m].reshape(N + 1, -1).sum(1); c = CN[:, sy][:, :, hf][:, :, :, a][:, :, :, :, t][..., w, m].reshape(N + 1, -1).sum(1); v = s / np.maximum(c, 1); x, d = [], []
    for q in range(2)[sy]:
        o = real[q][:, a][:, :, t][..., w, m]; o = o.reshape(len(o), -1); hh = np.array([int(z[:4]) >= 2021 for z in DY[q]]); o = o[np.isin(hh.astype(int), range(2)[hf])]; dd = np.repeat(DY[q][np.isin(hh.astype(int), range(2)[hf])][:, None], o.shape[1], 1); k = np.isfinite(o); x.append(o[k]); d.append(dd[k])
    x, d = np.concatenate(x), np.concatenate(d); tt = D.tday(x, d); p = (1 + (v[1:] >= v[0]).sum()) / (N + 1); return (x.mean(), tt, p), f"| {nm} | {len(x)} | {x.mean():+.2f} | {tt:.2f} | {v[1:].mean():+.2f}（{np.quantile(v[1:],.05):+.2f}～{np.quantile(v[1:],.95):+.2f}） | {p:.3f} |"
al = slice(None); s0, s1 = slice(0, 1), slice(1, 2); out = [f"BTC {len(DY[0])} 天、ETH {len(DY[1])} 天，假價位 {N} 次"]
for m, lab in ((1, "55／145 方向優勢（點，縮放成 ADR 255）"), (0, "60 分鐘走勢（% ADR）")):
    out += [f"## {lab}", "| 組 | 筆數 | 真 | t（以日期） | 假價位平均（5%～95%） | p |", "|---|---:|---:|---:|---|---:|"]; q = [("**回區 合併（主）**" if m else "回區 合併", al, al, al, 0), ("回區 2017～2020", al, s0, al, 0), ("回區 2021～2023", al, s1, al, 0), ("回區 BTC", s0, al, al, 0), ("回區 ETH", s1, al, al, 0), ("回區 早盤", al, al, s0, 0), ("回區 亞洲", al, al, s1, 0), ("離區 合併", al, al, al, 1)]
    z = [row(n, a, b, c, w, m) for n, a, b, c, w in q]; out += [x[1] for x in z] + [row(f"回區 {n}", al, al, al, 0, m, slice(i, i + 1))[1] for i, n in enumerate(("VAL 多", "VAH 空", "前日高空", "前日低多"))]
    if m: (b, t, p), same = z[0][0], z[1][0][0] * z[2][0][0] > 0; J = "支持" if t >= 3 and p <= .002 and same else "弱支持" if t >= 2 and p <= .05 and same else "不支持" if b <= 0 or (t < 2 and b + 1.96 * b / t < 5) else "看不出來"
out += ["", f"判定：X1 {J}"]; open(os.path.join(HERE, "out_x1.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
