"""攻擊 8：週末和美股休市日。加密貨幣 24 小時都開，如果 I2 v1 靠的是美股 09:30 開盤，休市日的 09:30 應該沒有效果。
用 prep.py 下載的 Binance 原始月檔（含週末）；前一天＝前一個日曆日；振幅＝前 10 個日曆日。用法：a12_weekend.py build BTC｜build ETH｜run"""
from rt4 import *
import glob; BN = os.path.join(W, "..", "bn"); P = lambda s: os.path.join(W, "cache", "rt4", f"full_{s}.npz"); d0 = pd.Timestamp("2017-08-01"); ND = (pd.Timestamp("2024-01-05") - d0).days
if sys.argv[1] == "build":
    s = sys.argv[2]; d = pd.concat([pd.read_csv(f, header=None, usecols=range(6), names=["t", "open", "high", "low", "close", "volume"]) for f in sorted(glob.glob(f"{BN}/{s}USDT-1m-*.zip"))]).drop_duplicates("t"); d = d[d.volume > 0]
    et = pd.to_datetime(d.t, unit="ms", utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None); k = ((et - d0).dt.total_seconds() // 60).astype(int).to_numpy(); q = (k >= 0) & (k < ND * 1440); np.savez(P(s), **{c: (lambda a: (a.__setitem__(k[q], d[c].to_numpy(float)[q]), a)[1])(np.full(ND * 1440, np.nan)) for c in ("open", "high", "low", "close", "volume")}); sys.exit()
def cal(s, clock=570, F=None):
    f = F or dict(np.load(P(s))); ds = [str((d0 + pd.Timedelta(days=i)).date()) for i in range(ND)]; ds = [d for d in ds if "2017-08-17" <= d <= "2023-12-29"]; X = []
    for c in ("open", "high", "low", "close", "volume"):
        A = np.full((len(ds), 1440), np.nan)
        for i, d in enumerate(ds): a = (pd.Timestamp(d) - d0).days * 1440 + clock - 930; A[i] = f[c][a:a + 1440]
        X.append(A)
    return mk(s, np.array(ds), *X)
spy = set(SPYD); A, B, C = [], [], []; hm = lambda c: f"{c//60:02d}:{c%60:02d}"
for s in ("BTC", "ETH"):
    F = dict(np.load(P(s)))
    for c in (570,) if len(sys.argv) > 2 else range(0, 1440, 60) if False else (570, 0, 180, 300, 420, 540, 600, 720, 840, 960, 1080, 1200, 1320):
        g = cal(s, c, F); v = va(g)
        for L, q in ((A, i2_trades(g, v)), (B, ib_trades(g, v))): L.append(q.assign(clock=c))
A, B = pd.concat(A), pd.concat(B); out = ["前一天＝前一個日曆日（和登記版不同，登記版的週一接上週五）", "", "| 09:30 進場的日子 | I2 v1 筆數、方向優勢（t） | 前半／後半 | IB30 筆數、方向優勢（t） | 前半／後半 |", "|---|---:|---|---:|---|"]; hf = lambda q: f"{q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f}"
for T in (A, B): T["us"] = T.date.isin(spy); T["wd"] = pd.to_datetime(T.date).dt.dayofweek
a, b = A[A.clock == 570], B[B.clock == 570]
for n, f in (("美股有開", lambda q: q.us), ("週二～週五有開（前一天也有開）", lambda q: q.us & (q.wd > 0)), ("週一", lambda q: q.us & (q.wd == 0)), ("**美股沒開（週末＋假日）**", lambda q: ~q.us), ("週六", lambda q: q.wd == 5), ("週日", lambda q: q.wd == 6)): out.append(f"| {n} | {fm(a[f(a)])} | {hf(a[f(a)])} | {fm(b[f(b)])} | {hf(b[f(b)])} |")
def dif(q): u, w = q[q.us], q[~q.us]; r = np.r_[(u.x - u.x.mean()) / len(u), -(w.x - w.x.mean()) / len(w)]; h = pd.Series(r).groupby(np.r_[u.date, w.date]).sum(); d = u.x.mean() - w.x.mean(); return f"{d:+.1f}（t {d/np.sqrt((h**2).sum()):.2f}）"
out += ["", f"有開減沒開：I2 {dif(a)}、IB30 {dif(b)}", "", "完整 24 小時資料的其他時鐘（每天都做；括號＝t）", "| 假開盤 | I2 平日 | I2 美股沒開 | IB30 平日 | IB30 美股沒開 |", "|---|---:|---:|---:|---:|"]
for c in sorted(set(A.clock)): x, y = A[A.clock == c], B[B.clock == c]; z = lambda q: f"{q.x.mean():+.1f}（{t(q.x, q.date):.1f}、{len(q)}）"; out.append(f"| {hm(c)} | {z(x[x.us])} | {z(x[~x.us])} | {z(y[y.us])} | {z(y[~y.us])} |")
save("out_a12.md", out)
