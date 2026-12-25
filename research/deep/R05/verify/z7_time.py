"""資料時間對不對：幣和 NQ 的每分鐘報酬在各種時間差的相關（對的話高點在 0）；美股 5 分 K 對 NQ 同樣檢查；2025 年微秒換算、夏令時間。"""
from z_core import *
sys.path.insert(0, os.path.join(DEEP, "lib")); import deep as D
g = D.load("NQ"); di = didx(g.dates); n = len(coin("BTC")[3]); nq = np.full(n + 1440, np.nan)
for i, a in enumerate(di * 1440 - 360): nq[a:a + 1440] = np.where(np.isfinite(g.C[i]), g.C[i], nq[a:a + 1440])
nq = nq[:n]; r = np.r_[np.nan, np.diff(np.log(nq))]; yr = (D0 + pd.to_timedelta(np.arange(n), unit="m")); mon = (yr.year * 100 + yr.month).to_numpy()
for s in COINS:
    c = coin(s)[3]; q = np.r_[np.nan, np.diff(np.log(c))]; o = []
    for a, b in ((202401, 202412), (202501, 202512), (202601, 202612), (202512, 202602), (202607, 202608)):
        w = np.where((mon >= a) & (mon <= b))[0]; w = w[(w > 700) & (w < n - 700)]; L = [-300, -60, -5, -1, 0, 1, 5, 60, 300]; k = [(lambda x, y: np.corrcoef(x[np.isfinite(x) & np.isfinite(y)], y[np.isfinite(x) & np.isfinite(y)])[0, 1])(r[w], q[w + l]) for l in L]; o.append(f"{a}-{b % 10000}: 高點在 {L[int(np.argmax(k))]}（{max(k):.2f}，±1 分 {k[3]:.2f}/{k[5]:.2f}）")
    print(s, "；".join(o))
d = pd.read_csv(f"{W}/stocks/5m.csv.gz"); d = d[d.time < "16:00"]; m = didx(d.date) * 1440 + d.time.str[:2].astype(int) * 60 + d.time.str[3:].astype(int); d["m"] = m; p = d.pivot_table(index="m", columns="sym", values="close"); x = np.log(p).diff().mean(axis=1); ok = np.r_[False, np.diff(p.index) == 5]; x = x[ok]
for l in (-10, -5, 0, 5, 10): i = x.index.to_numpy() + 4 + l; y = np.log(nq[i] / nq[i - 5]); z = np.isfinite(y); print("美股 5 分 K 平均 vs NQ，差", l, "分：", round(np.corrcoef(x[z], y[z])[0, 1], 3))
# 和第 4 輪的 BTC/ETH 檔案對一遍
for s in ("BTC", "ETH"):
    z = np.load(f"{W}/cache/rt4/flat_{s}.npz"); c = coin(s)[3]; k = min(len(c), len(z["close"])); a, b = c[:k], z["close"][:k]; f = np.isfinite(a) & np.isfinite(b); print(s, "和第 4 輪同一分鐘收盤不同的", (a[f] != b[f]).sum(), "／", f.sum(), "只有一邊有的", (np.isfinite(a) != np.isfinite(b)).sum())
