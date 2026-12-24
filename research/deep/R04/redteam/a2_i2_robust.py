"""攻擊 2：I2 v1 的穩定度（逐年、去掉最好幾筆、多空、同一天只算一次）、定義、延後、止盈止損。"""
from rt4 import *
ok = okday(); G = {s: grid(s) for s in ("BTC", "ETH")}; OK = {s: np.isin(G[s].dates, list(ok[s])) for s in G}
def tr(VA=None, **k): return pd.concat([i2_trades(G[s], VA=None if VA is None else va(G[s], *VA), ok=OK[s], **k) for s in G], ignore_index=True)
def two(T): a, b = T[T.yr <= 2020], T[T.yr >= 2021]; return f"{a.x.mean():+.1f}／{b.x.mean():+.1f}"
T = tr(); T.to_csv(os.path.join(W, "cache", "rt4", "i2.csv"), index=False); out = ["## 基本", "| 切法 | 筆數 | 方向優勢（t） | 每筆淨點（t） |", "|---|---:|---:|---:|"]; row = lambda n, q: out.append(f"| {n} | {fm(q)} | {q.net.mean():+.1f}（{t(q.net, q.date):.2f}） |")
row("全部", T); [row(str(y), T[T.yr == y]) for y in range(2017, 2024)]; row("做多（開在價值區下）", T[T.d == 1]); row("做空（開在價值區上）", T[T.d == -1]); row("做多 2021～", T[(T.d == 1) & (T.yr > 2020)]); row("做空 2021～", T[(T.d == -1) & (T.yr > 2020)])
s = T.sort_values("x", ascending=False); [row(f"拿掉最好 {k} 筆", s.iloc[k:]) for k in (5, 10, 20)]
dd = T.groupby("date").x.sum().sort_values(ascending=False); [row(f"拿掉最好 {k} 天", T[~T.date.isin(dd.index[:k])]) for k in (5, 10)]
one = T.groupby("date").agg(x=("x", "mean"), net=("net", "mean"), n=("x", "size"), yr=("yr", "first")).reset_index(); row("同一天只算一次（平均）", one); row("兩個同一天都有訊號", T[T.date.isin(one[one.n == 2].date)]); row("只有一個有訊號", T[T.date.isin(one[one.n == 1].date)]); row("沒有星期一", T[pd.to_datetime(T.date).dt.dayofweek != 0]); row("星期一", T[pd.to_datetime(T.date).dt.dayofweek == 0]); row("同日先進場的那筆", T.sort_values(["date", "e"]).drop_duplicates("date"))
m = T.date.str[:7]; mm = T.groupby(m).x.sum(); out.append(f"\n以月分組的 t：{t(T.x, m):.2f}；以季分組：{t(T.x, T.date.str[:4] + ((T.date.str[5:7].astype(int) - 1) // 3).astype(str)):.2f}；最好的月 {mm.idxmax()}（{mm.max():+.0f} 點／總和 {mm.sum():+.0f}）；賺的季數 {(T.groupby(T.date.str[:4] + ((T.date.str[5:7].astype(int) - 1) // 3).astype(str)).x.sum() > 0).mean()*100:.0f}%")
h = T[T.yr <= 2020].x, T[T.yr > 2020].x; d1 = T[T.yr <= 2020].date, T[T.yr > 2020].date; se = [a.mean() / t(a, b) for a, b in zip(h, d1)]; out.append(f"前後兩半差 {h[1].mean()-h[0].mean():+.1f}，t {(h[1].mean()-h[0].mean())/np.hypot(*se):.2f}")
P = np.load(os.path.join(W, "cache", "x2_BTC.npz"))["tot"][1:, 0] + np.load(os.path.join(W, "cache", "x2_ETH.npz"))["tot"][1:, 0]; out.append(f"假價位每次平均筆數 {P[:,0].mean():.0f}（真 {len(T)}）")
out += ["", "## 價值區定義（36 種＝格子 × 比例 × 量的分配）：方向優勢（t）、前半／後半", "| 格子 | 比例 | 量平均分給高低之間 | 量放收盤 | 量放（高＋低＋收）÷3 |", "|---|---|---:|---:|---:|"]; al = []
for b in (2.5, 5, 10, 20):
    for f in (.6, .7, .8):
        r = []
        for a in (0, 1, 2): q = tr((b, f, a)); al.append((q.x.mean(), t(q.x, q.date), q.net.mean(), q[q.yr <= 2020].x.mean(), q[q.yr > 2020].x.mean())); r.append(f"{al[-1][0]:+.1f}（{al[-1][1]:.2f}、{len(q)} 筆）{two(q)}")
        out.append(f"| {b} | {f:.0%} | " + " | ".join(r) + " |")
al = np.array(al); out.append(f"\n36 種：方向優勢平均 {al[:,0].mean():+.1f}，範圍 {al[:,0].min():+.1f}～{al[:,0].max():+.1f}；t 平均 {al[:,1].mean():.2f}、t≥2 的 {(al[:,1]>=2).sum()} 種；淨點平均 {al[:,2].mean():+.1f}；前半平均 {al[:,3].mean():+.1f}、後半 {al[:,4].mean():+.1f}；登記版排第 {(al[:,0]>=T.x.mean()).sum()}")
out += ["", "## 確認根數、延後、視窗、過濾", "| 做法 | 筆數 | 方向優勢（t） | 淨點 | 前半／後半 |", "|---|---:|---:|---:|---|"]
for n, k in [("登記版（連兩根）", {})] + [(f"連 {n} 根", {"need": n}) for n in (1, 3, 4)] + [(f"延後 {n} 分鐘", {"delay": n}) for n in (1, 3, 5, 10, 30)] + [("不跳過 09:58～10:02", {"skip": False}), ("看到 10:29 為止", {"last": 60}), ("看到 12:29 為止", {"last": 180}), ("沒有暴衝過濾", {"shock": 1e9})]: q = tr(**k); out.append(f"| {n} | {fm(q)} | {q.net.mean():+.1f} | {two(q)} |")
out += ["", "## 止盈／止損（方向優勢；括號＝t；淨點）", "| 止盈＼止損 | 55 | 80 | 145 | 250 |", "|---|---:|---:|---:|---:|"]
for tp in (30, 55, 80, 145, 250): out.append(f"| {tp} | " + " | ".join((lambda q: f"{q.x.mean():+.1f}（{t(q.x, q.date):.2f}）{q.net.mean():+.1f}")(tr(tp=float(tp), sl=float(sl))) for sl in (55, 80, 145, 250)) + " |")
out.append(f"\n不設止盈止損、抱到 12:29：{T.hold.mean():+.1f} 點（t {t(T.hold, T.date):.2f}）")
save("out_a2.md", out)
