"""攻擊 2b：每筆真訊號，配「別天、同段、同時段、進場前走勢與波動相近、但沒碰到前日價位」的時刻當對照。"""
from rt import *
from numba import njit
g, e = D.load("NQ"), D.load("ES"); ev = ev_load()
ev = ev[ev.seg.isin(IN) & np.isfinite(ev.x60)].reset_index(drop=True)
lv = D.levels(g); n = len(g.dates)
onh = np.array([np.nanmax(x) if np.isfinite(x).any() else np.nan for x in g.H[:, :D.RTH]])
Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy()
pc = np.array([g.C[p, D.RTH + g.last[p]] if p >= 0 else np.nan for p in g.prev])
rows = []
for i in np.where(g.trad & np.isfinite(g.adr) & (g.prev >= 0) & np.isin(g.seg, IN))[0]:
    for s in list(range(35, 485, 5)) + list(range(935, 1055, 5)):
        if not np.isfinite(g.O[i, s]) or 28 <= s - 930 <= 32 or D.shock(g.C[i], s) >= 250: continue
        asia = s < 930; A = g.adr[i]; a = max(0, s - 31)
        LV = lv[i, [0, 1, 2, 3]] if asia else np.append(lv[i, [0, 1, 2, 3, 4]], onh[i])
        h, l = np.nanmax(g.H[i, a + 1:s]), np.nanmin(g.L[i, a + 1:s])
        c = Cf[i, s - 1]
        end = 539 if asia else 1109
        p = D.sim(g.O[i], g.H[i], g.L[i], g.C[i], s, 1, D.TP, D.SL, end)[0]; q = D.sim(g.O[i], g.H[i], g.L[i], g.C[i], s, -1, D.TP, D.SL, end)[0]
        rows.append((i, s, asia, bool(((LV >= l) & (LV <= h)).any()), (c - Cf[i, a]) / A, (c - l) / A, (h - c) / A, (c - Cf[i, max(0, s - 6)]) / A,
                     np.abs(np.diff(Cf[i, a:s])).sum() / A, np.log(A), 0 if asia else (c - g.vwap[i, s]) / A, 0 if asia else (g.O[i, 930] - pc[i]) / A, p, q, (Cf[i, s + 59] - g.O[i, s]) / A * 100))
m = pd.DataFrame(rows, columns=["i", "s", "asia", "touch", "r30", "up", "dn", "r5", "path", "la", "vw", "gap", "L", "S", "x"])
m = m.replace([np.inf, -np.inf], np.nan).dropna().reset_index(drop=True)
m["seg"] = np.array(g.seg)[m.i]
sigs = {}                                                    # 真訊號（六點）的時刻，避免真訊號混進對照
for r in ev_load().itertuples(): sigs.setdefault(r.i, []).append(r.slot)
m["sig"] = [any(0 <= b - t <= 15 for t in sigs.get(a, ())) for a, b in zip(m.i, m.s)]
key = {(a, b): k for k, (a, b) in enumerate(zip(m.i, m.s))}
F = ["r30", "up", "dn", "r5", "path", "la", "vw", "gap"]
Z = m[F].to_numpy(); sd = np.array([Z[(m.asia == v)].std(0) for v in (False, True)]); sd[sd == 0] = 1
rng = np.random.default_rng(5); K = 10
L = ["# 攻擊 2b 配對對照", f"候選時刻 {len(m)} 個（每 5 分鐘一個），其中 30 分鐘內沒碰到前日／夜盤價位的 {int((~m.touch).sum())} 個；六點訊號當下與之後 15 分鐘內的時刻不當對照（只看過去，不用未來資訊）", ""]
def match(mode, tm=10, tma=30, feats=range(8)):
    ft = list(feats); out, qual = [], []
    for r in ev.itertuples():
        k = key.get((r.i, r.slot))
        if k is None: out.append(None); continue
        asia = r.slot < 930
        c = (m.asia == asia).to_numpy() & (np.abs(m.s - r.slot) <= (tma if asia else tm)).to_numpy() & (m.i != r.i).to_numpy() & (m.seg == r.seg).to_numpy()
        c &= ~m.sig.to_numpy()
        if mode == 0: c &= ~m.touch.to_numpy()
        if mode == 1: c &= m.touch.to_numpy()
        c = np.where(c)[0]
        dz = (Z[c][:, ft] - Z[k, ft]) / sd[int(asia)][ft]; dist = np.sqrt((dz ** 2).mean(1))
        t = c[np.argsort(dist)[:K]]; out.append((k, t)); qual.append(np.sort(dist)[:K].mean())
    return out, np.mean(qual)
def summ(name, M):
    M, q = M; use = [j for j, x in enumerate(M) if x is not None]
    d = ev.dir.to_numpy()[use]; day = ev.date.to_numpy()[use]; k = np.array([M[j][0] for j in use]); T = np.array([M[j][1] for j in use])
    lo, sh, x = m.L.to_numpy(), m.S.to_numpy(), m.x.to_numpy()
    res = []
    for lab in ("方向優勢", "淨點", "60 分 %ADR"):
        def f(ix):
            dd = d if ix.ndim == 1 else d[:, None]
            if lab == "淨點": return np.where(dd == 1, lo[ix], sh[ix]) - 2.4
            if lab == "方向優勢": return dd * (lo[ix] - sh[ix]) / 2
            return dd * x[ix]
        a, b = f(k), f(T); diff = a - b.mean(1); B = boot(diff, day)[:, 0]
        pick = rng.integers(0, K, (5000, len(k))); nul = b[np.arange(len(k)), pick].mean(1)
        # 迴歸補正沒配齊的部分：只在對照上配 y ~ 條件，再把真訊號與對照的條件差扣掉
        X = Z[T] / sd[(ev.slot.to_numpy()[use] < 930).astype(int)][:, None]; X = X * np.where(np.isin(np.arange(8), [0, 3, 6, 7]), d[:, None, None], 1)
        X0 = Z[k] / sd[(ev.slot.to_numpy()[use] < 930).astype(int)]; X0 = X0 * np.where(np.isin(np.arange(8), [0, 3, 6, 7]), d[:, None], 1)
        yb = b.ravel(); Xb = X.reshape(-1, 8); be = np.linalg.lstsq(Xb - Xb.mean(0), yb - yb.mean(), rcond=None)[0]
        adj = diff - (X0 - X.mean(1)) @ be
        res.append(f"{a.mean():+.1f} vs {b.mean():+.1f}，差 {diff.mean():+.1f}（t={D.tday(diff, day):.2f}，95% {ci(B)[0]:+.1f}～{ci(B)[1]:+.1f}；補正後 {adj.mean():+.1f}、t={D.tday(adj, day):.2f}）")
    L.append(f"| {name} | {len(use)} | {q:.2f} | " + " | ".join(res) + " |")
    return M
L += ["| 對照 | 筆數 | 配對距離（標準差） | 方向優勢（點） | 淨點 | 60 分走勢 %ADR |", "|---|---:|---:|---|---|---|"]
M = summ("同時段、走勢波動相近、沒碰到價位", match(0))
summ("同上，但只配時間＋前 30 分走勢", match(0, feats=[0]))
summ("同時段、走勢波動相近、**有碰到價位但不是六點訊號**", match(1))
L += ["", "配得好不好（平均，單位 ADR，真訊號 vs 對照）："]
for k_, asia in (("早盤", False), ("亞洲", True)):
    u = [x for x, r in zip(M, ev.itertuples()) if x is not None and (r.slot < 930) == asia]
    L.append(f"- {k_}：" + "、".join(f"{f} {Z[[a for a, _ in u], j].mean():+.2f} vs {Z[np.array([t for _, t in u]).ravel(), j].mean():+.2f}" for j, f in enumerate(F)))
L += ["", "各點方向優勢（第一種對照）：", "| 點 | 筆數 | 真 | 對照 | 差（t） |", "|---|---:|---:|---:|---:|"]
lo, sh = m.L.to_numpy(), m.S.to_numpy()
for kd in D.KINDS:
    u = [(x, r.dir, r.date) for x, r in zip(M, ev.itertuples()) if x is not None and r.kind == kd]
    a = np.array([d * (lo[x[0]] - sh[x[0]]) / 2 for x, d, _ in u]); b = np.array([(d * (lo[x[1]] - sh[x[1]]) / 2).mean() for x, d, _ in u])
    L.append(f"| {kd} | {len(u)} | {a.mean():+.1f} | {b.mean():+.1f} | {(a-b).mean():+.1f}（{D.tday(a-b, [t for *_, t in u]):.2f}） |")
md("out_a2_match.md", L)
