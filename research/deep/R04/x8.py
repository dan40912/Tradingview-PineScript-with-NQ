"""X8：六點、順勢突破「真的賺錢」的機率，以及照這個機率交易的帳戶結果。算法見 00_事先登記.md。"""
import contextlib, io, os, sys
import numpy as np, pandas as pd
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__)); V8 = os.path.join(HERE, "..", "R03", "v8.py"); src = open(V8).read().split("W4 = {")[0]; ns = {"__file__": V8, "__name__": "v8"}; sys.path.insert(0, os.path.join(HERE, "..", "R02")); exec(compile(src, V8, "exec"), ns)
ev = pd.read_csv(os.path.join(HERE, "..", "R01", "events.csv.gz")); ev["e"] = (ev.pts - ev.rev) / 2; s4 = ev[ev.seg == "S4"].e; sd6 = ev[ev.seg != "S4"].e.std()
K = np.load(os.path.join(ns["D"].W, "cache", "x2_pool.npy")); SDB = 65.0
EV = {"六點合併": [(3.0, 2.5), (s4.mean(), sd6 / np.sqrt(len(s4)))], "順勢突破 IB30": [(9.6, 6.0), (-51.06, SDB / np.sqrt(8))], "I2 v1（事後加）": [(10.3 - 8.53, 5.0)]}; KR = {"六點合併": K[0], "I2 v1（事後加）": K[1], "順勢突破 IB30": K[2]}
def post(tau, l): w = 1 / tau**2 + sum(1 / s**2 for _, s in l); return sum(m / s**2 for m, s in l) / w, w ** -.5
nets = np.arange(-16, 25, 1.0); sim = np.array([ns["mc"](4, 1, 0, ns["p0"], ns["r"][:, 2], ns["r"][:, 3], ns["tilt"](m), 10000, 77).mean(0) for m in nets])
def acct(m, s): w = norm.pdf(nets, m - 2.4, s); w /= w.sum(); return w @ sim
out = [f"δ＝每筆真正的方向優勢（點）。扣成本後賺錢＝δ > 2.4。六點 S4：{len(s4)} 筆、方向 {s4.mean():+.1f}", "| 題 | 事前看法 | 證據 | 後驗平均 δ | P(賺錢) | P(δ > 5.4) | 過關 | 實質出局 | 平均最後損益 |", "|---|---|---|---:|---:|---:|---:|---:|---:|"]
for nm, l in EV.items():
    for tau, tn in ((2, "懷疑"), (5, "**中性（主）**"), (10, "寬鬆")):
        for lab, x in (("NQ", l), ("NQ＋別的市場 1/4 份量", l + [(KR[nm][0], 2 * KR[nm][1])])):
            m, s = post(tau, x); a = acct(m, s); out.append(f"| {nm} | {tn} | {lab} | {m:+.1f} ± {s:.1f} | {100*(1-norm.cdf((2.4-m)/s)):.0f}% | {100*(1-norm.cdf((5.4-m)/s)):.0f}% | {100*a[0]:.0f}% | {100*a[2]:.0f}% | {a[3]:+,.0f} |")
out += ["", "對照（確定的世界，現行口數，250 筆）：" + "；".join(f"每筆淨 {m:+.0f} 點 → 過關 {100*sim[i][0]:.0f}%、實質出局 {100*sim[i][2]:.0f}%、平均 {sim[i][3]:+,.0f}" for m in (-2, 0, 3, 7, 13) for i in [int(m + 16)])]
out += ["", "再紙上做 n 筆，這 n 筆平均淨點要多少，P(賺錢) 才會升到 80%／降到 10%（中性、只用 NQ 證據；括號＝如果真實優勢就是後驗平均，出現的機率）", "| 題 | 每筆標準差 | n＝25 | 50 | 100 | 200 |", "|---|---:|---|---|---|---|"]
for nm, l in EV.items():
    sd = SDB if "IB30" in nm else sd6; m, s = post(5, l); r = []
    for n in (25, 50, 100, 200):
        v = sd**2 / n; s1 = (1 / s**2 + 1 / v) ** -.5; q = [((2.4 + z * s1) / s1**2 - m / s**2) * v for z in (norm.ppf(.8), norm.ppf(.1))]; pp = [1 - norm.cdf((q[0] - m) / np.sqrt(v)), norm.cdf((q[1] - m) / np.sqrt(v))]; r.append(f"≥ {q[0]-2.4:+.0f}（{100*pp[0]:.0f}%）／≤ {q[1]-2.4:+.0f}（{100*pp[1]:.0f}%）")
    out.append(f"| {nm} | {sd:.0f} | " + " | ".join(r) + " |")
open(os.path.join(HERE, "out_x8.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
