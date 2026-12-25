"""第 5 輪共用。訊號與出場直接用 R04/redteam/rt4.py 的重寫版（已和 exam.py 逐筆核對過 392、922 筆相同）。"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "R04", "redteam"), os.path.join(HERE, "..", "R04"), os.path.join(HERE, "..", "lib")]
import rt4 as R4; from rt4 import mk, va, i2_trades, ib_trades, np, pd, njit, prange, D
W = os.environ["W"]; COINS = "BTC ETH BNB XRP LTC ADA SOL DOGE LINK TRX".split(); D0 = pd.Timestamp("2017-08-01"); US = np.array(sorted(set(R4.SPYD) | {"2026-12-23"})); USS = set(US)
def flat(s): z = np.load(f"{W}/coins/{s}.npz"); return {c: z[c] for c in z.files}
def arr(f, ds, clock=570):
    n = len(f["open"]); X = [np.full((len(ds), 1440), np.nan) for _ in range(5)]
    for i, d in enumerate(ds):
        a = (pd.Timestamp(str(d)) - D0).days * 1440 + clock - 930; b = min(a + 1440, n)
        if a >= 0:
            for A, c in zip(X, ("open", "high", "low", "close", "volume")): A[i, :b - a] = f[c][a:b]
    return X
def grid(s, a, b, clock=570, F=None, cal=False):
    ds = np.array([str((pd.Timestamp(a) + pd.Timedelta(days=i)).date()) for i in range((pd.Timestamp(b) - pd.Timestamp(a)).days + 1)]) if cal else US[(US >= a) & (US <= b)]
    return mk(s, ds, *arr(F or flat(s), ds, clock))
def enough(g, k=60): return np.cumsum(np.isfinite(g.adr)) > k                 # 同 exam：至少 60 天的波動歷史
def st(x, d):                                                              # 平均、t（以日期為群）、筆數、日期數
    x = np.asarray(x, float); return (x.mean(), D.tday(x, np.asarray(d)), len(x), len(set(d))) if len(x) > 5 else (np.nan, np.nan, len(x), 0)
def ci(m, t): return f"{m-1.96*abs(m/t):+.1f}～{m+1.96*abs(m/t):+.1f}"
def judge(m, t, net, p=None): return "成功" if t >= 2 and (p is None or p <= .05) and net > 0 else "失敗" if m <= 0 or m + 1.96 * abs(m / t) < 4 else "還不夠"
def line(nm, T, p=""): m, t, n, k = st(T.x, T.date); return f"| {nm} | {n}（{k}） | {(T.net > 0).mean()*100:.0f}% | {T.net.mean():+.1f}（{D.tday(T.net.to_numpy(), T.date.to_numpy()):.2f}） | {m:+.1f}（{t:.2f}） | {ci(m, t)} | {p} |"
HD = ["| 組 | 筆數（日期數） | 勝率 | 每筆淨點（t） | 方向優勢（t） | 95% 區間 | 假價位平均（5%～95%）、p |", "|---|---:|---:|---:|---:|---|---|"]
def save(n, out): open(os.path.join(HERE, n), "w").write("\n".join(out) + "\n"); print("\n".join(out))
