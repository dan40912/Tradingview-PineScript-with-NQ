"""攻擊 7：六點合併的假價位。exam.py 用當天 09:30 的跳空分組，但六點裡有兩個是亞洲單（前一晚 18:00 就開始找），等於用了未來資訊。
改成：亞洲單的價位用 18:00 的跳空分組對調，其他不變。另外兩個商品用同一天的假價位。"""
import os, sys, tempfile; ME = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ME, "..")); os.environ["NUMBA_NUM_THREADS"] = "2"
from crypto import *
from numba import njit, prange
import warnings; warnings.simplefilter("ignore"); setup(); N = 1000; src = open(os.path.join(ME, "..", "..", "exam", "exam.py")).read(); c0, c1, c2 = src.index("def scale(q)"), src.index("@njit(cache=True)\ndef ibrk"), src.index("# 假價位：同一年"); fn = src[c1:c2].replace("cache=True", "")
old = "i, j = days[x], P[r, x]; a, b = REF[i] + DD[j], eREF[i] + eDD[j]"; assert fn.count(old) == 1; fn = fn.replace(old, "i, j = days[x], P[r, x]; ja = PA[r, x]; a, b = REF[i] + DD[j], eREF[i] + eDD[j]; a[5:] = REF[i, 5:] + DD[ja, 5:]; b[5:] = eREF[i, 5:] + eDD[ja, 5:]").replace("def run(P, days", "def run(P, PA, days")
F = {"D": D, "np": np, "njit": njit, "prange": prange}; exec(fn, F); run = F["run"]; Q = {}
for A, B in (("BTC", "ETH"), ("ETH", "BTC")):
    q = {"D": D, "np": np, "pd": pd, "YR": list(range(2017, 2024)), "g": D.load(A), "e": D.load(B)}; exec(src[c0:c1].replace("cost = 2.4 * F", "cost = 0"), q); q["gapA"] = np.nan_to_num(q["REF"][:, 5] - q["pc"]); Q[A] = q
assert (Q["BTC"]["g"].dates[Q["BTC"]["days"]] == Q["ETH"]["g"].dates[Q["ETH"]["days"]]).all(); KN = ["I2", "前高空", "前低多", "早盤夜低多", "亞洲前低多", "亞洲VAL多", "IB30"]; yr = Q["BTC"]["yr"][Q["BTC"]["days"]]; nd = len(yr)
def perm(v, n, first, rng, m=5):
    q = np.zeros(nd, int)
    for u in set(yr): k = yr == u; q[k] = u * 100 + pd.qcut(pd.Series(v[k]).rank(method="first"), m, labels=False).to_numpy()
    P = np.tile(np.arange(nd), (n, 1)); ws = [np.where(q == u)[0] for u in np.unique(q)]
    for r in range(first, n):
        for w in ws: P[r, w] = rng.permutation(w)
    return P
def go(asia, joint):
    rng = np.random.default_rng(1); T = np.zeros((N + 1, 7, 3))
    for c in range(0, N + 1, 100):
        n = min(100, N + 1 - c); f = int(c == 0); gp = lambda k, s: Q[s][k][Q[s]["days"]]
        if joint: P = perm(gp("gap", "BTC") + gp("gap", "ETH"), n, f, rng); PA = perm(gp("gapA", "BTC") + gp("gapA", "ETH"), n, f, rng) if asia else P; L = [(P, PA)] * 2
        else:
            L = []
            for s in Q: P = perm(gp("gap", s), n, f, rng); L.append((P, perm(gp("gapA", s), n, f, rng) if asia else P))
        for (s, q), (P, PA) in zip(Q.items(), L): d = q["days"]; T[c:c+n] += run(d[P], d[PA], d, q["O"], q["H"], q["L"], q["C"], q["VW"], q["eH"], q["eL"], q["eC"], q["REF"], q["DD"], q["eREF"], q["eDD"], q["vol"]).sum(1)
    return T
out = ["| 假價位的分組 | 六點合併：真 | 假平均（5%～95%） | p | 亞洲兩點：真／假／p | 早盤四點：真／假／p | I2 p | IB30 p |", "|---|---:|---|---:|---|---|---:|---:|"]
for nm, a, j in (("登記版：全部用 09:30 跳空、兩商品各自對調", False, False), ("**亞洲單改用 18:00 跳空**", True, False), ("同上，兩商品用同一天的假價位", True, True)):
    T = go(a, j); f = lambda k: (lambda v: (v, (1 + (v[1:] >= v[0]).sum()) / (N + 1)))(T[:, k, 2].sum(1) / T[:, k, 0].sum(1)); v, p = f(range(6)); s = lambda k: (lambda z, q: f"{z[0]:+.1f}／{z[1:].mean():+.1f}／{q:.3f}")(*f(k)); out.append(f"| {nm} | {v[0]:+.1f} | {v[1:].mean():+.1f}（{np.quantile(v[1:], .05):+.1f}～{np.quantile(v[1:], .95):+.1f}） | {p:.3f} | {s([4, 5])} | {s([0, 1, 2, 3])} | {f([0])[1]:.3f} | {f([6])[1]:.3f} |"); print(out[-1], flush=True)
open(os.path.join(ME, "out_a11.md"), "w").write("\n".join(out) + "\n")
