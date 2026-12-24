"""X3：13 個國外指數小時線。a＝掃過前日高低又收回；b＝開在前日範圍外、第一小時沒收回的順勢突破。"""
import glob, os
import numpy as np, pandas as pd
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); N = int(os.environ.get("N", 1000)); REG = {"歐洲": "^GDAXI ^FTSE ^FCHI ^STOXX50E ^SSMI", "亞洲": "^N225 ^HSI ^KS11 ^TWII ^AXJO ^NSEI", "美洲": "^GSPTSE ^BVSP"}
IX = [s for v in REG.values() for s in v.split()]; R = []
for k, s in enumerate(IX):
    d = pd.read_csv(os.path.join(HERE, "..", "hourly", f"H_{s}.csv.gz")); d = d[d.date <= "2026-12-22"]; ds = [(x, q) for x, q in d.groupby("date") if len(q) >= 5]; rng = np.array([q.high.max() - q.low.min() for _, q in ds])
    for i in range(10, len(ds)): x, q = ds[i]; p = ds[i - 1][1]; R.append((k, x, len(q), p.high.max(), p.low.min(), p.close.iloc[-1], rng[i-10:i].mean(), *(np.concatenate([q[c].to_numpy(float)[:12], np.full(12 - min(12, len(q)), np.nan)]) for c in ("open", "high", "low", "close"))))
T = pd.DataFrame([r[:7] for r in R], columns="k date nb ph pl pc adr".split()); O, H, L, C = (np.array([r[j] for r in R]) for j in (7, 8, 9, 10)); nb = np.minimum(T.nb.to_numpy(), 12); adr = T.adr.to_numpy(); dl = np.column_stack([T.ph - O[:, 0], T.pl - O[:, 0]]) / adr[:, None]; gap = (O[:, 0] - T.pc) / adr
@njit(parallel=True, cache=True)
def sweep(P, O, H, L, C, nb, adr, dl):
    out = np.full((P.shape[0], len(nb), 2, 3), np.nan)
    for r in prange(P.shape[0]):
        for i in range(len(nb)):
            for a in range(2):
                sd = -1 if a == 0 else 1; z = O[i, 0] + dl[P[r, i], a] * adr[i]; e = O[i, 0]
                for k in range(nb[i] - 2):
                    e = max(e, H[i, k]) if a == 0 else min(e, L[i, k])
                    if (e > z and C[i, k] < z) if a == 0 else (e < z and C[i, k] > z):
                        p = O[i, k + 1]
                        for m, x in enumerate((C[i, k + 1], C[i, k + 2], C[i, nb[i] - 1])): out[r, i, a, m] = sd * (x - p) / adr[i] * 100
                        break
    return out
n = len(T); grp = np.zeros(n, int)
for k in range(len(IX)): w = np.where(T.k == k)[0]; grp[w] = k * 10 + pd.qcut(pd.Series(gap[w]).rank(method="first"), 5, labels=False).to_numpy()
rng = np.random.default_rng(3); P = np.tile(np.arange(n), (N + 1, 1))
for q in np.unique(grp):
    w = np.where(grp == q)[0]
    for r in range(1, N + 1): P[r, w] = rng.permutation(w)
o = sweep(P, O, H, L, C, nb, adr, dl); day = T.date.to_numpy(); half = day >= "2025-07-01"
def cl(x, d): h = pd.Series(x).groupby(np.asarray(d)).agg(["sum", "size"]); m = h["sum"].sum() / h["size"].sum(); r = h["sum"] - m * h["size"]; G = len(h); return m, m / (np.sqrt((r**2).sum() * G / (G - 1)) / h["size"].sum()), len(x)
def row(nm, sel, m=1, a=slice(None)):
    v = o[:, :, a, m][:, sel]; v = v.reshape(N + 1, sel.sum(), -1); f = np.nanmean(v.reshape(N + 1, -1), 1); dd = np.repeat(day[sel][:, None], v.shape[2], 1); k = np.isfinite(v[0]); b, t, c = cl(v[0][k], dd[k]); p = (1 + (f[1:] >= f[0]).sum()) / (N + 1); return (b, t, p), f"| {nm} | {c} | {b:+.2f} | {t:.2f} | {f[1:].mean():+.2f}（{np.quantile(f[1:],.05):+.2f}～{np.quantile(f[1:],.95):+.2f}） | {p:.3f} |"
al = np.ones(n, bool); reg = np.array([[r for r, v in REG.items() if IX[k] in v.split()][0] for k in T.k]); out = [f"13 個指數、{n} 個指數日、{len(set(day))} 個日期；單位 % ADR（1%＝NQ 約 2.55 點）", "## X3a 掃過前日高低又收回", "| 組 | 筆數 | 走勢 | t（以日期） | 假價位平均（5%～95%） | p |", "|---|---:|---:|---:|---|---:|"]
A, s = row("**2 小時（主）**", al); out.append(s); h1, s1 = row("～2025-06", ~half); h2, s2 = row("2025-07～", half); out += [s1, s2] + [row("1 小時", al, 0)[1], row("抱到收盤", al, 2)[1], row("只看前日高空", al, 1, slice(0, 1))[1], row("只看前日低多", al, 1, slice(1, 2))[1]] + [row(r, reg == r)[1] for r in REG]
b, t, p = A; same = h1[0] * h2[0] > 0; ja = "支持" if t >= 3 and p <= .002 and same else "弱支持" if t >= 2 and p <= .05 and same else "不支持" if b <= 0 or (t < 2 and b + 1.96 * b / t < 3) else "看不出來"
E = []
for i in range(n):
    op = O[i, 0]; ph, pl = T.ph[i], T.pl[i]; w = 1 if op > ph else -1 if op < pl else 0
    for sd in ((w,) if w else (1, -1)):
        if w and (C[i, 0] - (ph if sd == 1 else pl)) * sd <= 0: continue
        for k in range(1, min(4, nb[i] - 1)):
            if w and (C[i, k] - (ph if sd == 1 else pl)) * sd <= 0: break
            if (C[i, k] > H[i, 0]) if sd == 1 else (C[i, k] < L[i, 0]): E.append((T.k[i], day[i], half[i], sd, abs(w), sd * (C[i, nb[i] - 1] - O[i, k + 1]) / adr[i] * 100, sd * (C[i, min(k + 2, nb[i] - 1)] - O[i, k + 1]) / adr[i] * 100)); break
E = pd.DataFrame(E, columns="k date half sd out x x2".split()); base = E[E.out == 0].groupby(["k", "sd"])[["x", "x2"]].mean(); G = E[E.out == 1].reset_index(drop=True); bb = base.loc[list(zip(G.k, G.sd))].to_numpy(); G["d"], G["d2"] = G.x - bb[:, 0], G.x2 - bb[:, 1]
out += ["", "## X3b 開在外面、第一小時沒收回 → 順勢突破", "| 組 | 筆數 | 減對照（t） | 未減對照（t） |", "|---|---:|---:|---:|"]; K = {}
for nm, q in [("**抱到收盤（主）**", G), ("～2025-06", G[~G.half]), ("2025-07～", G[G.half]), ("做多", G[G.sd == 1]), ("做空", G[G.sd == -1])] + [(r, G[G.k.isin([IX.index(s) for s in v.split()])]) for r, v in REG.items()]: K[nm] = (cl(q.d.to_numpy(), q.date), cl(q.x.to_numpy(), q.date)); out.append(f"| {nm} | {len(q)} | {K[nm][0][0]:+.2f}（{K[nm][0][1]:.2f}） | {K[nm][1][0]:+.2f}（{K[nm][1][1]:.2f}） |")
z = cl(G.d2.to_numpy(), G.date); z2 = cl(G.x2.to_numpy(), G.date); out.append(f"| 抱 2 根 | {len(G)} | {z[0]:+.2f}（{z[1]:.2f}） | {z2[0]:+.2f}（{z2[1]:.2f}） |")
b, t, _ = K["**抱到收盤（主）**"][0]; raw = K["**抱到收盤（主）**"][1][0]; same = K["～2025-06"][0][0] * K["2025-07～"][0][0] > 0; jb = "支持" if t >= 3 and same and raw >= 1 else "弱支持" if t >= 2 and same else "不支持" if b <= 0 or (t < 2 and b + 1.96 * b / t < 3) else "看不出來"
out += ["", f"判定：X3a {ja}、X3b {jb}"]; open(os.path.join(HERE, "out_x3.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
