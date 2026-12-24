"""攻擊 4：時鐘。同樣規則把「開盤」搬到別的時間（每 30 分鐘一個，共 48 個），日盤一樣 390 分鐘、進場到 +180 分鐘為止。
週五 18:00 以後和週末沒有資料（prep.py 只留 SPY 交易日），所以前一天的日盤不完整就不做。用法：a4_clock.py run BTC｜run ETH｜sum"""
from rt4 import *
P = lambda s: os.path.join(W, "cache", "rt4", f"clock_{s}.csv")
if sys.argv[1] == "run":
    s = sys.argv[2]; F = flat(s); A = []
    for c in range(0, 1440, 30):
        g = grid(s, c, F); pf = np.where(g.prev >= 0, g.last[g.prev], -1) >= 380; v = va(g)
        for nm, q in (("I2", i2_trades(g, v, ok=pf)), ("IB30", ib_trades(g, v, ok=pf))): q = q.assign(clock=c, rule=nm, adrp=(g.adr / g.O[:, 930])[q.i.to_numpy()] if len(q) else 0.0, days=(g.trad & pf & np.isfinite(v[0])).sum()); A.append(q)
    pd.concat(A).to_csv(P(s), index=False); sys.exit()
T = pd.concat([pd.read_csv(P(s)) for s in ("BTC", "ETH")]); hm = lambda c: f"{c//60:02d}:{c%60:02d}"; out = []
z = [pd.DataFrame({"date": 0, "x": 0}, index=[0])]
for r, lab in (("I2", "I2 v1"), ("IB30", "順勢突破 IB30")):
    q = T[T.rule == r]; R = []
    for c, a in q.groupby("clock"): R.append((c, len(a), a.x.mean(), t(a.x, a.date), a.net.mean(), a.x[a.yr <= 2020].mean(), a.x[a.yr > 2020].mean(), a.x[a.sym == "BTC"].mean(), a.x[a.sym == "ETH"].mean(), (a.x * a.adrp / 255.2 * 1e4).mean()))
    R = pd.DataFrame(R, columns="c n x t net h1 h2 btc eth bp".split()).set_index("c"); o = R.drop(index=570); me = R.loc[570]
    far = o[(np.abs((o.index.to_numpy() - 570 + 720) % 1440 - 720) >= 120)]
    out += [f"## {lab}", f"48 個時鐘：09:30 是 {me.x:+.1f}（t {me.t:.2f}、{int(me.n)} 筆），排第 {(R.x >= me.x).sum()}（方向優勢）、第 {(R.t >= me.t).sum()}（t）；其他 47 個平均 {o.x.mean():+.1f}、標準差 {o.x.std():.1f}、範圍 {o.x.min():+.1f}～{o.x.max():+.1f}；t≥2 的 {(o.t >= 2).sum()} 個；離 09:30 至少 2 小時的 {len(far)} 個平均 {far.x.mean():+.1f}", "", "| 假開盤 | 筆數 | 方向優勢（t） | 淨點 | 前半／後半 | BTC／ETH | 基點 |", "|---|---:|---:|---:|---|---|---:|"]
    for c in sorted(set([0, 60, 120, 180, 210, 240, 300, 360, 390, 420, 480, 510, 540, 570, 600, 630, 660, 720, 750, 780, 840, 900, 930, 960, 1020, 1080, 1140, 1200, 1260, 1320, 1380]) & set(R.index)): a = R.loc[c]; b = "**" if c == 570 else ""; out.append(f"| {b}{hm(c)}{b} | {int(a.n)} | {a.x:+.1f}（{a.t:.2f}） | {a.net:+.1f} | {a.h1:+.1f}／{a.h2:+.1f} | {a.btc:+.1f}／{a.eth:+.1f} | {a.bp:+.1f} |")
    rb = R.x.to_numpy(); ac = np.corrcoef(rb, np.roll(rb, 1))[0, 1]; allm = o.x.mean(); out += ["", f"相鄰時鐘的相關 {ac:.2f}；全部時鐘合併每筆 {q[q.clock != 570].x.mean():+.2f}（以日期分組 t {t(q[q.clock != 570].x, q[q.clock != 570].date):.2f}）；09:30 減其他的平均 {me.x - allm:+.1f}", f"09:30 在 48 個裡的排名：2017～2020 第 {(R.h1 >= me.h1).sum()}、2021～2023 第 {(R.h2 >= me.h2).sum()}；BTC 第 {(R.btc >= me.btc).sum()}、ETH 第 {(R.eth >= me.eth).sum()}；用基點算第 {(R.bp >= me.bp).sum()}", f"其他 47 個時鐘的 t，標準差 {o.t.std():.2f}（純運氣應該約 1）。用它們當尺，09:30 高出 {(me.x - o.x.mean())/o.x.std():.1f} 個標準差", ""]
save("out_a4.md", out)
