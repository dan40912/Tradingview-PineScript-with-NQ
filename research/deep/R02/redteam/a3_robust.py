"""攻擊 1c：逐季、拿掉最好幾筆、晚進場、成本、S4、真正沒看過的時間、和六點的關係、ES 為什麼弱。"""
from rt2 import *
L = ["# 攻擊 1c 順勢突破 IB30（登記版）穩不穩"]
g = setup("NQ"); T = real(g); T["net"] = T.p - 2.4; I = T[T.seg != "S4"]; f = lambda x: f"{x.mean():+.1f}（t {tt(x):.2f}、{len(x)} 筆）" if len(x) > 1 else f"—（{len(x)}）"
T["qtr"] = T.date.str[:4] + "Q" + ((T.date.str[5:7].astype(int) + 2) // 3).astype(str)
L += ["", "## 逐季（淨點）", "| " + " | ".join(k for k, _ in T.groupby("qtr")) + " |", "|" + "---:|" * T.qtr.nunique(), "| " + " | ".join(f"{b.net.mean():+.0f}（{len(b)}）" for _, b in T.groupby("qtr")) + " |"]
L += ["", "## 逐段：" + "；".join(f"{k} {f(T.net[T.seg==k])}" for k in ("S1", "S2", "S3", "S4"))]
L += [f"多／空（S1～S3）：多 {f(I.net[I.d==1])}、空 {f(I.net[I.d==-1])}"]
L += ["做法文件（combo docs/11）寫於 2026-10-31，當時挑選用到 2026-09，測試看到 10/19；所以：", f"- 挑選用過的 2024-01～2026-09：{f(T.net[T.date<'2026-10-01'])}", f"- 2026-10-01～10-19（文件的測試期）：{f(T.net[(T.date>='2026-10-01')&(T.date<='2026-10-19')])}", f"- 2026-10-20 以後（挑選時完全沒看過）：{f(T.net[T.date>='2026-10-20'])}；其中 S3 尾巴 {f(T.net[(T.date>='2026-10-20')&(T.seg=='S3')])}"]
z = T[T.date >= "2026-10-01"]; rg = np.random.default_rng(1); pre = T.net[T.date < "2026-10-01"].to_numpy(); s4 = T.net[T.seg == "S4"]; o = T.net[T.date >= "2026-10-20"]
for nm, x in (("S4", s4), ("2026-10-20 以後", o)): b = rg.choice(pre, (200000, len(x))).mean(1); L.append(f"- 如果真實和挑選期一樣好，{nm} 這 {len(x)} 筆平均會 ≤ {x.mean():+.1f} 的機率：{(b<=x.mean()).mean()*100:.2f}%；如果真實平均是 0（同形狀往下移）：{(b-pre.mean()<=x.mean()).mean()*100:.1f}%")
s = I.net.sort_values(ascending=False); L += ["", "## 拿掉最好幾筆（S1～S3）：" + "；".join(f"拿掉 {k} 筆 {f(s[k:])}" for k in (0, 1, 5, 10, 20))]
sl = [min(max(abs(g.O[i, e] - (np.nanmax(g.H[i, 930:960]) + np.nanmin(g.L[i, 930:960])) / 2), 30), 80) for i, e in zip(I.i, I.e)]; I = I.assign(sl=sl); L.append(f"停損打在上限 80 點的比例 {np.mean(np.array(sl)>=80)*100:.0f}%、打在下限 30 的 {np.mean(np.array(sl)<=30)*100:.0f}%；用「R」算平均 {np.mean(I.net/I.sl):+.2f}R（t {tt(I.net/I.sl):.2f}）")
L += ["", "## 晚進場、成本加倍（S1～S3；成本 2.4→4.8）", "| 晚幾分鐘 | 每筆淨點 | 成本加倍 | S1 | S2 | S3 | S4 |", "|---:|---:|---:|---:|---:|---:|---:|"]
for k in range(0, 6):
    h = setup("NQ", k) if k else g; t = real(h); t["net"] = t.p - 2.4; b = t[t.seg != "S4"]; L.append(f"| {k} | {f(b.net)} | {f(b.net-2.4)} | " + " | ".join(f"{t.net[t.seg==q].mean():+.1f}" for q in ("S1", "S2", "S3", "S4")) + " |")
# S4 逐筆
L += ["", "## S4 逐筆", "| 日期 | 方向 | 進場 | 跳空 ADR | 淨點 | 反方向 | 同天六點 |", "|---|---|---|---:|---:|---:|---|"]
sx = six(); hm = lambda s: f"{(s//60+18)%24:02d}:{s%60:02d}"
for t in T[T.seg == "S4"].itertuples(): b = sx[sx.i == t.i]; L.append(f"| {t.date} | {'多' if t.d==1 else '空'} | {hm(t.e)} | {t.gap:+.2f} | {t.net:+.1f} | {t.q-2.4:+.1f} | " + "；".join(f"{q.kind}{'多' if q.dir==1 else '空'} {hm(q.slot)} {q.pts-2.4:+.0f}" for q in b.itertuples()) + " |")
bs = T[T.seg == "S4"]; ds = [i for i in np.where(g.ok & (g.seg == "S4"))[0]]; L.append(f"S4 共 {len(ds)} 個可交易日，開在前日範圍外 {sum(pick(g.rel[i],2)[0]!=0 for i in ds)} 天，平均 ADR {np.mean(g.adr[ds]):.0f}（S1～S3 {np.nanmean(g.adr[g.ok & (g.sg<3)]):.0f}）")
# 和六點的關係
E = sx[sx.seg != "S4"]; days = set(I.i); rth = E[E.slot >= 930]; same = rth[rth.i.isin(days)].merge(I[["i", "d", "e", "net", "p"]], on="i"); L += ["", "## 和六個點的關係（S1～S3）"]
opp = same[same.dir != same.d]; L.append(f"- 順勢 118 天裡，同天有早盤四點訊號的 {same.i.nunique()} 天；其中方向相反 {opp.i.nunique()} 天、方向相同 {same[same.dir==same.d].i.nunique()} 天")
for nm, q in (("反向", opp), ("同向", same[same.dir == same.d])):
    if len(q): L.append(f"- {nm}：六點那邊每筆 {f(q.pts-2.4)}，順勢那邊（以天計）{f(q.drop_duplicates('i').net)}；依種類 " + "、".join(f"{k} {len(b)}" for k, b in q.groupby("kind")) + f"；六點在順勢進場之前 {(q.slot<q.e).sum()} 筆、之後 {(q.slot>=q.e).sum()} 筆")
a = E.groupby("i").apply(lambda b: (b.pts - 2.4).sum()); b2 = I.set_index("i").net; idx = np.where(g.ok & (g.sg < 3))[0]; u = pd.DataFrame({"a": a.reindex(idx).fillna(0), "b": b2.reindex(idx).fillna(0)}); L.append(f"- 每日損益相關（沒做＝0）{u.corr().iloc[0,1]:+.2f}；兩邊同天都有做的 {len(a.index.intersection(b2.index))} 天，相關 {pd.DataFrame({'a':a,'b':b2}).dropna().corr().iloc[0,1]:+.2f}")
I2 = I.set_index("i"); no6 = I2[~I2.index.isin(E.i)]; L.append(f"- 順勢日裡，當天完全沒有六點訊號的 {len(no6)} 天：{f(no6.net)}；有六點訊號的 {len(I2)-len(no6)} 天：{f(I2.net[I2.index.isin(E.i)])}")
rngd = np.array([np.nanmax(g.H[i, 930:1320]) - np.nanmin(g.L[i, 930:1320]) for i in idx]) / g.adr[idx]; rs = pd.Series(rngd, idx); L.append(f"- 當天振幅÷ADR：順勢日 {rs[I2.index].mean():.2f}、六點早盤日 {rs[rs.index.intersection(rth.i.unique())].mean():.2f}、全部 {rs.mean():.2f}")
for nm, m in (("ADR 小的一半", I.adr <= I.adr.median()), ("ADR 大的一半", I.adr > I.adr.median())): L.append(f"- {nm}：{f(I.net[m])}")
# ES
h = setup("ES"); U = real(h); U["net"] = U.p - h.cost; ei = {d: i for i, d in enumerate(h.dates)}; L += ["", "## ES 為什麼弱（S1～S3）"]
V = U[U.seg != "S4"]; both = set(I.date) & set(V.date); k = h.k
L.append(f"- NQ 118 天、ES {len(V)} 天，同天都有 {len(both)}；NQ：兩邊都有 {f(I.net[I.date.isin(both)])}、只有 NQ {f(I.net[~I.date.isin(both)])}")
L.append(f"- ES（換成 NQ 等值點 ÷{k:.3f}）：兩邊都有 {f(V.net[V.date.isin(both)]/k)}、只有 ES {f(V.net[~V.date.isin(both)]/k)}")
R = []
for t in I.itertuples():
    j = ei.get(t.date, -1)
    if j < 0 or not np.isfinite(h.O[j, t.e]): continue
    s = min(max(abs(h.O[j, t.e] - (np.nanmax(h.H[j, 930:960]) + np.nanmin(h.L[j, 930:960])) / 2), 30 * k), 80 * k); R.append((t.seg, (trade(h.O[j], h.H[j], h.L[j], h.C[j], t.e, t.d, s, 2 * s, True, 1109)[0] - h.cost) / k, t.net))
R = pd.DataFrame(R, columns="seg es nq".split()); L.append(f"- 用 NQ 的訊號日、方向、進場時間，改做 ES：NQ 等值 {f(R.es)}（S1 {R.es[R.seg=='S1'].mean():+.1f}、S2 {R.es[R.seg=='S2'].mean():+.1f}、S3 {R.es[R.seg=='S3'].mean():+.1f}）；同一批 NQ {f(R.nq)}；差 {f(R.nq-R.es)}")
R2 = []
ni = {d: i for i, d in enumerate(g.dates)}
for t in V.itertuples():
    j = ni.get(t.date, -1)
    if j < 0 or not np.isfinite(g.O[j, t.e]): continue
    s = min(max(abs(g.O[j, t.e] - (np.nanmax(g.H[j, 930:960]) + np.nanmin(g.L[j, 930:960])) / 2), 30), 80); R2.append(trade(g.O[j], g.H[j], g.L[j], g.C[j], t.e, t.d, s, 2 * s, True, 1109)[0] - 2.4)
L.append(f"- 反過來，用 ES 的訊號日、方向、進場時間做 NQ：{f(pd.Series(R2))}")
L.append(f"- ES 成本若用 $32（0.64 點，1 跳×2＋手續費）每筆 {V.p.mean()-.64:+.2f} 點")
md("out_a3.md", L)
