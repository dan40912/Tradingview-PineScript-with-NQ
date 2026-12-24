"""攻擊 3 t 值灌水、4 集中度與衰退、6 S4 的虧損機率。"""
from rt import *
ev = ev_load(); g = D.load("NQ")
q = ev[ev.seg.isin(IN)].copy().sort_values(["date", "slot"]).reset_index(drop=True)
L = ["# 攻擊 3 t 值灌水"]
# 同方向、持有時間重疊的單併成一群；前面的單還沒出場就又進場
grp = []; last = {}; c = 0
for r in q.itertuples():
    k = (r.date, r.dir)
    if k in last and r.slot <= last[k][1]: gid = last[k][0]; last[k] = (gid, max(last[k][1], r.xslot))
    else: c += 1; gid = c; last[k] = (gid, r.xslot)
    grp.append(gid)
q["grp"] = grp; q["same"] = q.groupby(["date", "slot", "dir"]).cumcount()
nd = q.date.nunique()
L.append(f"- S1～S3 共 {len(q)} 筆、{nd} 個不同日子、{q.grp.nunique()} 個不重疊部位（同日同向重疊併一群）；同一分鐘同方向完全重複 {int((q.same > 0).sum())} 筆；一天 ≥3 筆的有 {int((q.groupby('date').size() >= 3).sum())} 天、佔 {q.groupby('date').size()[lambda x: x >= 3].sum() / len(q):.0%} 的單")
L += ["", "| 單位 | 每筆方向優勢 | t | 95% 區間（自助重抽 10,000 次） | 每筆淨點 | t | 95% 區間 | 60 分 %ADR 95% 區間 |", "|---|---:|---:|---|---:|---:|---|---|"]
def row(n, z, unit, block=1):
    a = boot(z[["edge", "net"]].to_numpy(), z[unit], block=block); y = z.dropna(subset=["x60"]); h = boot(y.x60 * 100, y[unit], block=block)
    f = lambda c: D.tday(z[c], z[unit]) if block == 1 else z[c].mean() / a[:, 0 if c == "edge" else 1].std()
    L.append(f"| {n} | {z.edge.mean():+.1f} | {f('edge'):.2f} | {ci(a[:,0])[0]:+.1f}～{ci(a[:,0])[1]:+.1f} | {z.net.mean():+.1f} | {f('net'):.2f} | {ci(a[:,1])[0]:+.1f}～{ci(a[:,1])[1]:+.1f} | {y.x60.mean()*100:+.1f}（{ci(h[:,0])[0]:+.1f}～{ci(h[:,0])[1]:+.1f}） |")
q["one"] = np.arange(len(q)); q["ym"] = q.date.str[:7]
row("每筆當獨立（錯的算法）", q, "one"); row("以天", q, "date"); row("連續 5 個訊號日一塊", q, "date", 5); row("連續 20 個訊號日一塊", q, "date", 20); row("以月", q, "ym")
row("每個不重疊部位只取第一筆，以天", q.groupby("grp").head(1), "date"); row("每天只取第一筆", q.groupby("date").head(1), "date")
ds = q.groupby("date")[["edge", "net"]].sum()
L.append(f"\n- 一天一個數字：平均每個訊號日 {ds.net.mean():+.1f} 淨點、方向優勢 {ds.edge.mean():+.1f}；賺錢的日子 {(ds.net > 0).mean():.0%}；T2 的「差」換成以月為單位 t＝{D.tday(q.exc, q.ym):.2f}")
sh = q[["exc", "edge"]].mean(); L.append(f"- T2 的 18 點拆開：方向 {sh.edge:+.1f} 點，另外 {sh.exc - sh.edge:+.1f} 點是「本方向和反方向都比平常好做」（波動／出場結構），不是方向")
# 4 集中度
L += ["", "# 攻擊 4 集中度與衰退", "| 拿掉 | 剩幾筆 | 淨點／筆（t） | 方向優勢／筆（t） |", "|---|---:|---:|---:|"]
def r4(n, z): L.append(f"| {n} | {len(z)} | {z.net.mean():+.1f}（{D.tday(z.net, z.date):.2f}） | {z.edge.mean():+.1f}（{D.tday(z.edge, z.date):.2f}） |")
top = ds.net.sort_values(ascending=False); r4("不拿", q)
for k in (5, 10, 20): r4(f"最賺 {k} 天", q[~q.date.isin(top.index[:k])])
tm = q.groupby("ym").net.sum().sort_values(ascending=False); r4(f"最好 1 個月（{tm.index[0]}）", q[q.ym != tm.index[0]]); r4(f"最好 3 個月（{'、'.join(tm.index[:3])}）", q[~q.ym.isin(tm.index[:3])])
te = ds.edge.sort_values(ascending=False); r4("方向優勢最高 5 天", q[~q.date.isin(te.index[:5])]); r4("方向優勢最高 20 天", q[~q.date.isin(te.index[:20])])
for kd in D.KINDS: r4(f"整個「{kd}」", q[q.kind != kd])
ev["qr"] = pd.PeriodIndex(ev.date, freq="Q").astype(str); t = ev.groupby("qr").agg(n=("net", "size"), net=("net", "mean"), edge=("edge", "mean"), exc=("exc", "mean"), adr=("adr", "mean"))
L += ["", "| 季 | " + " | ".join(t.index) + " |", "|---|" + "---:|" * len(t)] + [f"| {n} | " + " | ".join(f"{v:{f}}" for v in t[c]) + " |" for n, c, f in (("筆數", "n", ".0f"), ("淨點／筆", "net", "+.0f"), ("方向優勢／筆", "edge", "+.0f"), ("訊號日平均 ADR", "adr", ".0f"))]
q["qr"] = pd.PeriodIndex(q.date, freq="Q").astype(str); u = q.groupby("qr")[["net", "edge"]].mean()
m3 = q.groupby("date").date.transform("size") >= 3
L.append(f"\n- 一天 ≥3 筆的 {q[m3].date.nunique()} 天（佔訊號日 {q[m3].date.nunique()/nd:.0%}）貢獻 {q[m3].net.sum()/q.net.sum():.0%} 的淨點；最賺 20 天貢獻 {top.iloc[:20].sum()/q.net.sum():.0%}（事後才知道是哪些天）")
mm = q.groupby("ym")[["net", "edge"]].mean()
L.append(f"\n- 只看 S1～S3：{len(u)} 季裡淨點為正 {(u.net > 0).sum()} 季、方向優勢為正 {(u.edge > 0).sum()} 季；{len(mm)} 個月裡 {(mm.net > 0).sum()}／{(mm.edge > 0).sum()} 個月")
x = pd.to_datetime(q.date).astype("int64").to_numpy() / 8.64e13; x = x / (365.25 if x.max() < 1e6 else 365.25 * 1e3 if x.max() < 1e9 else 365.25 * 1e6); x = x - x.min(); x = x * (2.85 / x.max())
un, inv = np.unique(q.date, return_inverse=True); rng = np.random.default_rng(2)
def slope(w, y): 
    mx = (w * x).sum() / w.sum(); my = (w * y).sum() / w.sum(); return (w * (x - mx) * (y - my)).sum() / (w * (x - mx) ** 2).sum()
for c, n in (("net", "淨點"), ("edge", "方向優勢")):
    y = q[c].to_numpy(); b = [slope(np.bincount(rng.integers(0, len(un), len(un)), minlength=len(un))[inv], y) for _ in range(5000)]
    L.append(f"- {n}對時間的斜率：每年 {slope(np.ones(len(q)), y):+.1f} 點（95% {ci(b)[0]:+.1f}～{ci(b)[1]:+.1f}）")
# 6 S4
s4 = ev[ev.seg == "S4"]; L += ["", "# 攻擊 6 S4", f"- S4：{len(s4)} 筆、{s4.date.nunique()} 天，淨點／筆 {s4.net.mean():+.1f}、方向優勢／筆 {s4.edge.mean():+.1f}、勝率 {(s4.net > 0).mean():.0%}（S1～S3 {(q.net > 0).mean():.0%}）；訊號日 ADR 平均 {s4.adr.mean():.0f}（S1～S3 {q.adr.mean():.0f}，最高 {q.adr.max():.0f}）；S4 的 60 分走勢 {s4.x60.mean()*100:+.1f}% ADR"]
bb = boot(s4[["net", "edge"]].to_numpy(), s4.date); s4b = s4.pts.mean() - s4.edge.mean(); qb = q.pts.mean() - q.edge.mean()
L.append(f"- S4 自己的 95% 區間：淨點 {ci(bb[:,0])[0]:+.0f}～{ci(bb[:,0])[1]:+.0f}、方向優勢 {ci(bb[:,1])[0]:+.0f}～{ci(bb[:,1])[1]:+.0f}（幾乎什麼都包得住）")
L.append(f"- 未扣成本拆開：S4 每筆 {s4.pts.mean():+.1f}＝方向 {s4.edge.mean():+.1f}＋非方向 {s4b:+.1f}；S1～S3 每筆 {q.pts.mean():+.1f}＝方向 {q.edge.mean():+.1f}＋非方向 {qb:+.1f}（t={D.tday(q.pts - q.edge, q.date):.2f}）")
hv = q[q.adr >= 500]; L.append(f"- 高波動不是藉口：S1～S3 裡 ADR ≥ 500 的 {len(hv)} 筆／{hv.date.nunique()} 天，淨點 {hv.net.mean():+.1f}、方向優勢 {hv.edge.mean():+.1f}")
def luck(z, shift_net=0, shift_edge=0, n=50000, seed=4):
    """隨機抽 S4 同樣天數的日子（保留一天多筆），回傳每筆平均。"""
    u, iv = np.unique(z.date, return_inverse=True); S = np.zeros((len(u), 3)); np.add.at(S, iv, np.column_stack([z.net - shift_net, z.edge - shift_edge, z.x60.fillna(z.x60.mean()) * 100])); c = np.bincount(iv)
    k = np.random.default_rng(seed).integers(0, len(u), (n, s4.date.nunique())); return S[k].sum(1) / c[k].sum(1)[:, None]
hi = q[q.adr >= q.adr.quantile(.75)]
L += ["", "| 假設的真實優勢 | 每筆淨點這麼差的機率 | 方向優勢這麼差的機率 | 60 分走勢這麼差的機率 |", "|---|---:|---:|---:|"]
P = {}
for n, z, a, b in (("和 S1～S3 一樣", q, 0, 0), ("只有 S1～S3 的一半", q, q.net.mean() / 2, q.edge.mean() / 2), ("完全沒有（淨點 −2.4、方向 0）", q, q.net.mean() + 2.4, q.edge.mean()), (f"和 S1～S3 裡 ADR 最高 25% 的日子一樣（{len(hi)} 筆，淨點 {hi.net.mean():+.1f}、方向 {hi.edge.mean():+.1f}）", hi, 0, 0)):
    B = luck(z, a, b); p = [(B[:, 0] <= s4.net.mean()).mean(), (B[:, 1] <= s4.edge.mean()).mean(), (B[:, 2] <= s4.x60.mean() * 100).mean()]; P[n] = p
    L.append(f"| {n} | {p[0]:.1%} | {p[1]:.1%} | {p[2]:.1%}{'（沒調整）' if a else ''} |")
# 滑動視窗：S1～S3 真實連續 15 個訊號日
dd = q.groupby("date").agg(net=("net", "sum"), edge=("edge", "sum"), n=("net", "size")); r = dd.rolling(s4.date.nunique()).sum().dropna(); w = r.net / r.n; w2 = r.edge / r.n
L.append(f"\n- S1～S3 任何連續 {s4.date.nunique()} 個訊號日：最差淨點 {w.min():+.1f}（{w.idxmin()} 結束），比 S4 更差的有 {(w <= s4.net.mean()).sum()}／{len(w)}；方向優勢最差 {w2.min():+.1f}，比 S4 差的有 {(w2 <= s4.edge.mean()).sum()}")
B = luck(q); B2 = luck(q, q.net.mean() + 2.4, q.edge.mean())
from scipy.stats import gaussian_kde
k = [gaussian_kde(b[:, j])(v)[0] for j, v in ((0, s4.net.mean()), (1, s4.edge.mean())) for b in (B, B2)]
L.append(f"- 概似比（「沒有優勢」÷「和 S1～S3 一樣」）：看淨點 {k[1]/k[0]:.1f} 倍、看方向優勢 {k[3]/k[2]:.1f} 倍")
B3 = luck(q, q.net.mean() / 2, q.edge.mean() / 2); kk = [gaussian_kde(b[:, j])(v)[0] for j, v in ((0, s4.net.mean()), (1, s4.edge.mean())) for b in (B3, B2)]
L.append(f"- 概似比（「沒有優勢」÷「只有一半」）：看淨點 {kk[1]/kk[0]:.1f} 倍、看方向優勢 {kk[3]/kk[2]:.1f} 倍")
sd = q.net.mean() / D.tday(q.net, q.date) * np.sqrt(len(q)); L.append(f"- 還要多少新單才分得出「有」和「沒有」（單尾 5%、八成把握，每筆有效標準差 {sd:.0f} 點）：真實淨點 {q.net.mean():.0f} 點要 {(2.486*sd/q.net.mean())**2:.0f} 筆；只有一半要 {(2.486*sd/q.net.mean()*2)**2:.0f} 筆（S1～S3 平均每月 {len(q)/35:.0f} 筆）")
L += ["", "| ADR（點） | 筆數 | 淨點／筆 | 方向優勢／筆 | 止損率 |", "|---|---:|---:|---:|---:|"]
for a, b in ((0, 200), (200, 300), (300, 400), (400, 500), (500, 600), (600, 9999)):
    z = ev[(ev.adr >= a) & (ev.adr < b)]
    if len(z): L.append(f"| {a}～{b if b < 9999 else '以上'} | {len(z)}（S4 佔 {(z.seg=='S4').sum()}） | {z.net.mean():+.1f} | {z.edge.mean():+.1f} | {(z.why==2).mean():.0%} |")
md("out_a3_a4_a6.md", L)
