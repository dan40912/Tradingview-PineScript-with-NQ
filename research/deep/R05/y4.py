"""Y4：I2 v1 在 NQ「真的賺錢」的機率。δ_NQ ＝ 共同 δ＋市場差異 N(0, τ²)；共同 δ 事前 N(0, 5²)。"""
import os, sys, contextlib, io
import numpy as np
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__)); V8 = os.path.join(HERE, "..", "R03", "v8.py"); src = open(V8).read().split("W4 = {")[0]; ns = {"__file__": V8, "__name__": "v8"}; sys.path.insert(0, os.path.join(HERE, "..", "R02")); exec(compile(src, V8, "exec"), ns)
nets = np.arange(-16, 25, 1.0)
from numba import njit, prange
vol = np.clip(ns["ev"].adr.to_numpy() / 255.2, 1, 3)
@njit(parallel=True)
def mcv(P, U, A, vol, cp, n, seed, uv):
    """v8.mc 加上「除以波動倍數」。第一次跑時用了 v8.mc，它固定 4 口、只隨回撤縮，不是現行公式（紅隊抓到）。"""
    st = np.zeros((n, 5))
    for r in prange(n):
        np.random.seed(seed + r); e = pk = deep = 0.0; s = 0; t = 0
        while t < 250:
            u = (pk - e) / 6000.0; k = min(np.searchsorted(cp, np.random.random()), len(cp) - 1); q = 4.0 * (.25 if u > 2/3 else .5 if u > 1/3 else 1.0) / (vol[k] if uv else 1.0); q = max(1.0, np.floor(q + .5)); t += 1; lo = e - A[k] * 2 * q; deep = max(deep, pk - lo)
            if lo <= pk - 6000: s = 2; e = pk - 6000; break
            pk = max(pk, e + 2 * q * U[k]); e += q * (2 * P[k] - 4.8); pk = max(pk, e); deep = max(deep, pk - e)
            if e >= 9000: s = 1; break
            if e <= pk - 6000: s = 2; break
        st[r, 0] = s == 1; st[r, 1] = s == 2; st[r, 2] = deep >= 5000; st[r, 3] = e; st[r, 4] = t
    return st
T_ = {uv: np.array([mcv(ns["p0"], ns["r"][:, 2], ns["r"][:, 3], vol, ns["tilt"](m), 5000, 77, uv).mean(0) for m in nets]) for uv in (True, False)}; sim = T_[True]
def acct(m, s, sim): w = norm.pdf(nets, m - 2.4, s); w /= w.sum(); return w @ sim
R4, A, Ba, Bb, C = (6.6, 3.2 * 1.5), (3.1, 3.1 / 1.09 * 1.5), (-.8, .8 / .37 * 1.5), (-4.0, 4.0 / 1.62 * 1.5), (-2.1, 2.1 / .57)
def post(ev, nq, tau):
    w = 1 / 25 + sum(1 / (s * s + tau * tau) for _, s in ev); m = sum(a / (s * s + tau * tau) for a, s in ev) / w; pv = 1 / w + tau * tau; W = 1 / pv + 1 / nq[1]**2; return (m / pv + nq[0] / nq[1]**2) / W, W ** -.5
out = ["加密三項標準誤乘 1.5。口數與規則＝現行（獨立抽籤模擬，5,000 次）", "| 情況 | δ_NQ | P(扣成本賺錢) | P(淨 > +3) | 過關 | 實質出局 |", "|---|---:|---:|---:|---:|---:|"]
for lab, ev, nq, tau in (("第 4 輪結束時", [R4], (1.8, 5), 4), ("**第 5 輪後（主要）**", [R4, A, Ba, C], (1.8, 5), 4), ("Y1B 改用 (b)", [R4, A, Bb, C], (1.8, 5), 4), ("市場差異 2", [R4, A, Ba, C], (1.8, 5), 2), ("市場差異 8", [R4, A, Ba, C], (1.8, 5), 8), ("NQ 不扣挑選運氣", [R4, A, Ba, C], (10.3, 5), 4)):
    m, s = post(ev, nq, tau); w = norm.pdf(nets, m - 2.4, s); w /= w.sum(); z = w @ sim; out.append(f"| {lab} | {m:+.1f} ± {s:.1f} | {100*norm.sf(2.4, m, s):.0f}% | {100*norm.sf(5.4, m, s):.0f}% | {100*z[0]:.0f}% | {100*z[2]:.0f}% |")
import pandas as pd; ev = pd.read_csv(os.path.join(HERE, "..", "R01", "events.csv.gz")); ev["e"] = (ev.pts - ev.rev) / 2; s4 = ev[ev.seg == "S4"].e
six = [(3.0, 2.5), (s4.mean(), ev[ev.seg != "S4"].e.std() / np.sqrt(len(s4)))]
w = 1 / 25 + sum(1 / b**2 for _, b in six); m = sum(a / b**2 for a, b in six) / w; sd = w ** -.5; a, b = acct(m, sd, T_[True]), acct(m, sd, T_[False]); out += ["", f"更正第 4 輪 X8 的六個點（δ {m:+.1f} ± {sd:.1f}）：固定 4 口（當時誤當成現行）過關 {100*b[0]:.0f}%、實質出局 {100*b[2]:.0f}%、平均 {b[3]:+,.0f}；**真正的現行公式（除以波動倍數）過關 {100*a[0]:.0f}%、實質出局 {100*a[2]:.0f}%、平均 {a[3]:+,.0f}**"]
open(os.path.join(HERE, "out_y4.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
