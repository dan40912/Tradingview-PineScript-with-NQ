"""Y4：I2 v1 在 NQ「真的賺錢」的機率。δ_NQ ＝ 共同 δ＋市場差異 N(0, τ²)；共同 δ 事前 N(0, 5²)。"""
import os, sys, contextlib, io
import numpy as np
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__)); V8 = os.path.join(HERE, "..", "R03", "v8.py"); src = open(V8).read().split("W4 = {")[0]; ns = {"__file__": V8, "__name__": "v8"}; sys.path.insert(0, os.path.join(HERE, "..", "R02")); exec(compile(src, V8, "exec"), ns)
nets = np.arange(-16, 25, 1.0); sim = np.array([ns["mc"](4, 1, 0, ns["p0"], ns["r"][:, 2], ns["r"][:, 3], ns["tilt"](m), 5000, 77).mean(0) for m in nets])
R4, A, Ba, Bb, C = (6.6, 3.2 * 1.5), (3.1, 3.1 / 1.09 * 1.5), (-.8, .8 / .37 * 1.5), (-4.0, 4.0 / 1.62 * 1.5), (-2.1, 2.1 / .57)
def post(ev, nq, tau):
    w = 1 / 25 + sum(1 / (s * s + tau * tau) for _, s in ev); m = sum(a / (s * s + tau * tau) for a, s in ev) / w; pv = 1 / w + tau * tau; W = 1 / pv + 1 / nq[1]**2; return (m / pv + nq[0] / nq[1]**2) / W, W ** -.5
out = ["加密三項標準誤乘 1.5。口數與規則＝現行（獨立抽籤模擬，5,000 次）", "| 情況 | δ_NQ | P(扣成本賺錢) | P(淨 > +3) | 過關 | 實質出局 |", "|---|---:|---:|---:|---:|---:|"]
for lab, ev, nq, tau in (("第 4 輪結束時", [R4], (1.8, 5), 4), ("**第 5 輪後（主要）**", [R4, A, Ba, C], (1.8, 5), 4), ("Y1B 改用 (b)", [R4, A, Bb, C], (1.8, 5), 4), ("市場差異 2", [R4, A, Ba, C], (1.8, 5), 2), ("市場差異 8", [R4, A, Ba, C], (1.8, 5), 8), ("NQ 不扣挑選運氣", [R4, A, Ba, C], (10.3, 5), 4)):
    m, s = post(ev, nq, tau); w = norm.pdf(nets, m - 2.4, s); w /= w.sum(); z = w @ sim; out.append(f"| {lab} | {m:+.1f} ± {s:.1f} | {100*norm.sf(2.4, m, s):.0f}% | {100*norm.sf(5.4, m, s):.0f}% | {100*z[0]:.0f}% | {100*z[2]:.0f}% |")
open(os.path.join(HERE, "out_y4.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
