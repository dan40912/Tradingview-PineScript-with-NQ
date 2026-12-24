"""攻擊 1b：資料問題。缺分鐘、停機、美股提早收盤日、換年第一天、週一；I2 v1 與 IB30 去掉這些日子後還剩多少。"""
from rt4 import *
ok = okday(); out = ["| 去掉哪些日子 | I2 v1 筆數、方向優勢（t） | IB30 筆數、方向優勢（t） |", "|---|---:|---:|"]; T1, T2 = [], []
import pandas.tseries.offsets as po; spy = pd.read_csv(os.path.join(HERE, "..", "..", "daily", "SPY_adj.csv.gz")).date
hol = set()                                              # 13:00 提早收盤：感恩節隔天、12/24、7/3
for y in range(2017, 2024):
    th = [d for d in pd.date_range(f"{y}-11-01", f"{y}-11-30") if d.dayofweek == 3][3]; hol |= {str((th + pd.Timedelta(days=1)).date()), f"{y}-12-24", f"{y}-07-03"}
for s in ("BTC", "ETH"):
    g = grid(s); k = np.isin(g.dates, list(ok[s])); mt = np.isnan(g.c[:, 930:1110]).sum(1); mp = np.isnan(g.c[:, 930:1320]).sum(1); pm = np.where(g.prev >= 0, mp[g.prev], 999); gapd = np.where(g.prev >= 0, np.arange(len(g.dates)) - g.prev, 9)
    fy = np.r_[True, g.yr[1:] != g.yr[:-1]]; dd = np.r_[9, np.diff(pd.to_datetime(g.dates).to_numpy()).astype("timedelta64[D]").astype(int)]
    for q, L in ((i2_trades(g, ok=k), T1), (ib_trades(g, ok=k), T2)): L.append(q.assign(mt=mt[q.i], pm=pm[q.i], early=np.isin(q.date, list(hol)), fy=fy[q.i], dd=dd[q.i], gd=gapd[q.i]))
    print(s, "09:30～12:29 有缺分鐘的可考日", (mt[k] > 0).sum(), "前一天日盤有缺", (pm[k] > 0).sum(), "前一天整天沒資料", (gapd[k] > 1).sum())
A, B = pd.concat(T1), pd.concat(T2); f = lambda c: out.append(f"| {c[0]} | {fm(A[c[1](A)])} | {fm(B[c[1](B)])} |")
[f(c) for c in (("都不去掉", lambda q: q.i >= 0), ("當天或前一天日盤缺任何一分鐘", lambda q: (q.mt == 0) & (q.pm == 0)), ("美股提早收盤日", lambda q: ~q.early), ("每年第一個交易日", lambda q: ~q.fy), ("前一交易日不是昨天（週一、假日後）", lambda q: q.dd == 1), ("以上全部", lambda q: (q.mt == 0) & (q.pm == 0) & ~q.early & ~q.fy & (q.dd == 1)))]
save("out_a10.md", out)
