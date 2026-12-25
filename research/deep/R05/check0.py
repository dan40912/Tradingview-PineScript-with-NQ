"""自我檢查：新資料檔＋這輪的程式，重現第 4 輪 BTC、ETH 2017～2023 的筆數與平均。"""
from common5 import *
A = []
for s in ("BTC", "ETH"): g = grid(s, "2017-08-17", "2023-12-29"); ok = np.isin(g.dates, np.load(f"{W}/cache/x2_{s}.npz")["dates"]); v = va(g); A.append((i2_trades(g, v, ok=ok), ib_trades(g, v, ok=ok)))
for k, n in enumerate(("I2", "IB30")): T = pd.concat([a[k] for a in A]); print(n, len(T), round(T.x.mean(), 2), round(T.net.mean(), 2))
