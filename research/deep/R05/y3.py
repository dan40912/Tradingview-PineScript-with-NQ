"""Y3：口數除以波動倍數有沒有用。真實日順序重抽（20 天一塊、滿 250 筆），兩組交易：六個點、每天隨機一筆。"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "R02")); from common import D, every, six, path, ends, np, pd, njit, prange
N = int(os.environ.get("N", 20000)); T = 250; WD = [-2.4, 2.0, 4.0, 7.0]; g = D.load("NQ"); SG = ["S1", "S2", "S3"]
@njit(cache=True)
def shrink(q, dd): u = dd / 6000.0; return q * (.25 if u > 2/3 else .5 if u > 1/3 else 1.0)
@njit(parallel=True, cache=True)
def boot(base, uv, one, sh, P, U, A, vol, st, en, n, seed):
    out = np.zeros((n, 5)); nd = len(st)
    for r in prange(n):
        np.random.seed(seed + r); e = pk = deep = 0.0; t = 0; s = 0
        while t < T and s == 0:
            j = np.random.randint(0, nd - 19)
            for a in range(j, j + 20):
                d0 = e; k0, k1 = st[a], en[a]
                if one and k1 > k0: k0 = np.random.randint(k0, k1); k1 = k0 + 1
                for k in range(k0, k1):
                    if t >= T or e - d0 <= -3000: break
                    m = shrink(float(base), pk - e) / (vol[k] if uv else 1.0); m = max(1.0, np.floor(m + .5)); t += 1; out[r, 4] += m
                    lo = e - A[k] * 2 * m; deep = max(deep, pk - lo)
                    if lo <= pk - 6000: s = 2; e = pk - 6000; break
                    pk = max(pk, e + 2 * m * U[k]); e += max(m * (2 * (P[k] + sh) - 4.8), -3000 - (e - d0)); pk = max(pk, e); deep = max(deep, pk - e)
                    if e >= 9000: s = 1; break
                    if e <= pk - 6000: s = 2; break
                if s or t >= T: break
        out[r, 0] = s == 1; out[r, 1] = s == 2; out[r, 2] = deep >= 5000; out[r, 3] = e; out[r, 4] /= t
    return out
def group(ev):
    ev = ev[ev.seg.isin(SG) & np.isfinite(ev.adr)].sort_values(["i", "slot"]).reset_index(drop=True); v = np.clip(ev.adr.to_numpy() / 255.2, 1, 3); x = ends(ev); X = {}
    for nm, w in (("fix", np.ones(len(ev))), ("adr", v)): X[nm] = np.array([path(g.H[i], g.L[i], g.C[i], g.O[i], s, d, 55 * k, 145 * k, q) for i, s, d, k, q in zip(ev.i, ev.slot, ev.dir, w, x)])
    days = [i for i in range(len(g.dates)) if g.trad[i] and g.seg[i] in SG and np.isfinite(g.adr[i])]; ii = ev.i.to_numpy(); return X, v, np.searchsorted(ii, days, "left"), np.searchsorted(ii, days, "right")
S = [("**甲 現行：4 ÷ 倍數**", 4, True, "fix"), ("乙 固定 4 口", 4, False, "fix"), ("丙 固定 3 口", 3, False, "fix"), ("丁 固定 2 口", 2, False, "fix"), ("戊 4 ÷ 倍數，停損停利也乘倍數", 4, True, "adr")]; out = [f"{N:,} 次；每格＝過關％／真出局％／實質出局％／平均最後損益。S1～S3。四種世界＝每筆平均淨點平移到這個數"]; Q = {}
for gi, (nm, ev, one) in enumerate((("六個點", six(), False), ("每天隨機一筆", every(g), True))):
    X, v, st, en = group(ev); out += ["", f"### {nm}（倍數平均 {v.mean():.2f}）", "| 做法 | 平均口數 | " + " | ".join(f"{w:+g} 點" for w in WD) + " |", "|---|---:|" + "---:|" * len(WD)]
    for a, (lab, b, uv, k) in enumerate(S):
        x = X[k]; z = [boot(b, uv, one, w + 2.4 - x[:, 0].mean(), x[:, 0], x[:, 2], x[:, 3], v, st, en, N, 10**6 * (wi + 1)).mean(0) for wi, w in enumerate(WD)]; Q[gi, a] = z; out.append(f"| {lab} | {z[2][4]:.2f} | " + " | ".join(f"{100*q[0]:.1f}／{100*q[1]:.1f}／{100*q[2]:.1f}／{q[3]:+,.0f}" for q in z) + " |")
def ok(a):
    f = []
    for gi in (0, 1): z, c = Q[gi, a], Q[gi, 0]; f.append([z[2][0] - c[2][0] > .03, z[3][0] - c[3][0] > -.02, z[0][1] - c[0][1] <= .03, z[0][2] - c[0][2] <= .03, z[0][3] - c[0][3] >= -100])
    return f
nm5 = ["+4 過關 +3", "+7 不低於 −2", "真出局", "實質出局", "平均損益"]; out += ["", "| 做法 | 六個點沒過的條件 | 每天隨機沒過的條件 | 判定 |", "|---|---|---|---|"]
for a in range(1, 5): f = ok(a); out.append(f"| {S[a][0]} | " + " | ".join("、".join(n for n, y in zip(nm5, q) if not y) or "都過" for q in f) + f" | {'建議' if all(map(all, f)) else '不換'} |")
open(os.path.join(HERE, "out_y3.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
