"""攻擊 5：U1、U4、U6 有沒有算錯或解讀過頭。"""
from rt2 import *
L = ["# 攻擊 5 U1、U4、U6"]
# ---- U1：直接執行 u1.py 前半段
src = open(os.path.join(HERE2, "..", "u1.py")).read().split('out = ["平均絕對')[0].split("from common import *", 1)[1]; exec(src)
rg = np.random.default_rng(1); L += ["", "## U1", "| 樣本 | B 比現行少幾 % | 95% 區間（20 天一塊重抽） | 少於 5% 的機率 | A 少幾 % |", "|---|---:|---|---:|---:|"]
def bl(d, m, N=4000, b=20):
    p = pred(d); a, c = (d.y - p["現行"]).abs().to_numpy(), (d.y - p[m]).abs().to_numpy(); k = len(a) // b + 1; j = rg.integers(0, len(a) - b, (N, k)); ix = (j[:, :, None] + np.arange(b)).reshape(N, -1)[:, :len(a)]; r = 100 * (1 - c[ix].mean(1) / a[ix].mean(1)); return 100 * (1 - c.mean() / a.mean()), r
for nm, d in [("QQQ 2012～2023", q[(q.date >= "2012") & (q.date < "2024")]), ("QQQ 2024～26", q[q.date >= "2024"]), ("NQ S1～S3", n[n.seg.isin(["S1", "S2", "S3"])]), ("NQ S4", n[n.seg == "S4"])]:
    x, r = bl(d, "B"); y, _ = bl(d, "A"); L.append(f"| {nm} | {x:+.1f} | {np.quantile(r,.025):+.1f}～{np.quantile(r,.975):+.1f} | {(r<5).mean()*100:.0f}% | {y:+.1f} |")
P = pred(n); n["pB"] = np.exp(P["B"]) * n.open; n["pA"] = np.exp(P["A"]) * n.open; n["pM"] = np.exp(P["現行"]) * n.open; n["real"] = n.high - n.low
nn = n[n.seg.isin(["S1", "S2", "S3"])]; f = lambda x: f"{x.mean():+.1f}（{tt(x):.2f}）"
for c, l in (("pM", "現行"), ("pA", "A"), ("pB", "B")): e = nn.real / nn[c]; L.append(f"- 實際振幅÷預測（{l}）：超過 1.5 倍的日子 {(e>1.5).mean()*100:.0f}%、低於 0.67 倍 {(e<.67).mean()*100:.0f}%")
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])]; s0 = sx.merge(n[["i", "pB", "pA", "pM"]], on="i"); s0["net"] = s0.pts - 2.4
L += ["", "六點依預測振幅分三組：B 用到 09:30 的跳空，亞洲盤的單在前一晚就進場，**當時還不知道跳空**（偷看未來）。拆開看：", "| 用什麼分組 | 哪些單 | 小 | 中 | 大 | 大－小 |", "|---|---|---:|---:|---:|---:|"]
for lab, m in (("全部六點", s0.slot > 0), ("只有早盤四點", s0.slot >= 930), ("只有亞洲兩點", s0.slot < 930)):
    for c, l in (("pB", "B（u1 的做法）"), ("pA", "A（前一天就知道）"), ("pM", "現行 10 天平均")):
        z = s0[m].copy(); z["q"] = pd.qcut(z[c], 3, labels=False); a = [z.net[z.q == k] for k in range(3)]; L.append(f"| {l} | {lab} | " + " | ".join(f(v) for v in a) + f" | {a[2].mean()-a[0].mean():+.1f}（t {(a[2].mean()-a[0].mean())/np.sqrt(a[2].var()/len(a[2])+a[0].var()/len(a[0])):.2f}） |")
# 用處：拿來調口數，損益會不會比較平穩
L += ["", "拿來調口數（口數 ∝ 1÷預測振幅，平均口數調成一樣）：六點每日損益的 t 與最大回撤（點，1 口）", "| 口數依據 | 每日平均 | 標準差 | t | 最大回撤 |", "|---|---:|---:|---:|---:|"]
for l, w in (("固定口數", np.ones(len(s0))), ("÷現行", 1 / s0.pM), ("÷A", 1 / s0.pA), ("÷B", 1 / s0.pB)):
    w = np.asarray(w) / np.mean(w); y = pd.Series(s0.net.to_numpy() * w).groupby(s0.i.to_numpy()).sum(); c = y.cumsum(); L.append(f"| {l} | {y.mean():+.1f} | {y.std():.0f} | {tt(y):.2f} | {(c - c.cummax()).min():.0f} |")
# ---- U4
g = D.load("NQ"); s1 = sx.reset_index(drop=True); en = ends(s1); src4 = open(os.path.join(HERE2, "..", "u4.py")).read().split('g = D.load("NQ")')[0].split("from common import *", 1)[1].replace("cache=True", "cache=False"); exec(src4)
gap = np.array([d * (g.O[i, s] - g.C[i, s-1]) for i, s, d in zip(s1.i, s1.slot, s1.dir)]); m0 = run(g, s1)[:, 0] - 2.4; l8 = s1.copy(); l8["slot"] = [D._next(g.O[i], s + 1, s + 30) for i, s in zip(s1.i, s1.slot)]; m1 = run(g, l8)[:, 0] - 2.4
r = np.array([limit(g.O[i], g.H[i], g.L[i], g.C[i], s, d, .25, x) for i, s, d, x in zip(s1.i, s1.slot, s1.dir, en)])
L += ["", "## U4", f"- 限價（訊號 K 收盤）和下一分鐘開盤只差：中位 {np.nanmedian(np.abs(gap)):.2f} 點、95% 在 {np.nanquantile(np.abs(gap),.95):.2f} 點內 → 這題其實是「市價 vs 市價」，不是「等回檔」"]
for sv in (0, .5, 1., 2.): z = r[:, 0] + sv * (r[:, 1] > 0); L.append(f"- 假設限價每筆省 {sv} 點滑價：比市價晚 1 分 {np.mean(z-m1):+.2f}（t {D.tday(z-m1, s1.i):.2f}）、比市價準時 {np.mean(z-m0):+.2f}（t {D.tday(z-m0, s1.i):.2f}）")
# ---- U6：對照換成同一分鐘
L += ["", "## U6（對照從「早盤四個時間」換成「每筆同一分鐘、同方向、每天都做」）", "| 止盈／止損 | 六點勝率 | u6 的對照多贏 | 同一分鐘對照多贏 | 早盤四點（同一分鐘） | 亞洲兩點（同一分鐘） |", "|---|---:|---:|---:|---:|---:|"]
ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); seg = {k: np.where(g.trad & (g.seg == k) & np.isfinite(g.adr))[0] for k in ("S1", "S2", "S3")}
u = s1.groupby(["seg", "slot", "dir"]).size().reset_index(); avg, avg0 = [], []
for tp, sl in ((15., 55.), (30., 55.), (55., 55.), (110., 55.), (55., 100.), (110., 100.), (30., 145.), (55., 145.), (110., 145.), (145., 145.), (55., 200.), (145., 200.)):
    mp = {}
    for a in u.itertuples(): e = 539 if a.slot < 930 else 1109; mp[a.seg, a.slot, a.dir] = np.mean([path(g.H[i], g.L[i], g.C[i], g.O[i], a.slot, a.dir, tp, sl, e)[0] > 2.4 for i in seg[a.seg] if np.isfinite(g.O[i, a.slot])])
    w = run(g, s1, tp, sl)[:, 0] > 2.4; b = np.array([mp[a, c, d] for a, c, d in zip(s1.seg, s1.slot, s1.dir)]); b0 = (run(g, ev, tp, sl)[:, 0] > 2.4).mean(); rt = (s1.slot >= 930).to_numpy(); avg.append((w - b).mean()); avg0.append(w.mean() - b0)
    L.append(f"| {tp:.0f}／{sl:.0f} | {w.mean()*100:.1f}% | {100*(w.mean()-b0):+.1f} | {100*(w-b).mean():+.1f} | {100*(w-b)[rt].mean():+.1f} | {100*(w-b)[~rt].mean():+.1f} |")
L.append(f"12 格平均：u6 的對照 {100*np.mean(avg0):+.1f}、同一分鐘 {100*np.mean(avg):+.1f} 個百分點")
md("out_e.md", L)
