"""攻擊 3b、3c：多空差、廣度。扣同時間同方向走勢、換門檻、換時鐘、第 4＋5 輪合併；以及「4 題出現 2～3 個 t≈2 是不是運氣」。"""
from rt5 import *
def brd(T): T = T.copy(); T["b0"] = [0] * len(T); a = T.reset_index(drop=True); k = a.groupby(["date", "d"]).e; a["b0"] = k.rank(method="max").astype(int); a["bd"] = 0; return a
T = brd(load()); o = ["## 多空：扣掉同一幣、同一年、同一分鐘、同方向的其他日子（＝純走勢）", "| 資料 | 做空（t） | 做多（t） | 空 − 多（t） | 同時間沒有訊號：空 − 多 | 扣掉後 空 − 多（t） |", "|---|---:|---:|---:|---:|---:|"]
f1 = lambda q, c="x": f"{q[c].mean():+.1f}（{D.tday(q[c].to_numpy(), q.date.to_numpy()):.2f}）"
for lab, m in (("第 4 輪 BTC、ETH", T.era == "R4"), ("Y1A（登記的 Y2c）", T.era == "Y1A"), ("　2024", (T.era == "Y1A") & (T.yr == 2024)), ("　2025", (T.era == "Y1A") & (T.yr == 2025)), ("　2026", (T.era == "Y1A") & (T.yr == 2026)), ("Y1B 小幣 ～2023", T.era == "Y1B"), ("第 4 輪＋Y1A", T.era != "Y1B"), ("全部", T.era != "")):
    q = T[m]; u, w = q[q.d == -1], q[q.d == 1]; a, b = dif(u, w), dif(u, w, "ex"); o.append(f"| {lab} | {f1(u)} | {f1(w)} | {a[0]:+.1f}（{a[1]:.2f}） | {u.ctl.mean()-w.ctl.mean():+.1f} | {b[0]:+.1f}（{b[1]:.2f}） |")
gz = {s: np.load(f"{R5}/day_{s}.npz") for s in COINS}; dr = []
for s, z in gz.items(): m = z["era"] == "Y1A"; g_ = (z["op"] - z["pc"])[m]; X = z["Xl"][m][:, 1:23]; dr.append((np.nanmean(X), np.nanmean(X[g_ > 0]), np.nanmean(X[g_ < 0])))
dr = np.array(dr).mean(0); o.append(f"\n2024～2026，10 幣，09:40～11:25 任一時間「做多」的方向優勢平均：全部日子 {dr[0]:+.1f}；跳空向上的日子 {dr[1]:+.1f}、跳空向下的日子 {dr[2]:+.1f}")
C = pd.concat([pd.read_csv(f"{W}/cache/coins5/clock_{s}.csv") for s in COINS]); K = {c: brd(q) for c, q in C.groupby("clock")}; R = []
for c, q in K.items(): a = dif(q[q.d == -1], q[q.d == 1]); r = [c, *a]; [r.extend(dif(q[q.b0 >= n], q[q.b0 < n])) for n in (3, 4, 5)]; R.append(r)
R = np.array(R); oth = R[R[:, 0] != 570]; me = R[R[:, 0] == 570][0]; o += ["", "## 換時鐘（10 幣 2024～2026，48 個假開盤）", "| 對比 | 09:30（t） | 排第幾 | 其他 47 個：平均、標準差 | t 的標準差 | |t| ≥ 2 的個數 |", "|---|---:|---:|---|---:|---:|"]
for lab, j in (("空 − 多", 1), ("廣度 ≥3 − <3", 3), ("廣度 ≥4 − <4（登記）", 5), ("廣度 ≥5 − <5", 7)): x, t = oth[:, j], oth[:, j + 1]; o.append(f"| {lab} | {me[j]:+.1f}（{me[j+1]:.2f}） | {1+(x>=me[j]).sum()} | {x.mean():+.1f}、{x.std(ddof=1):.1f} | {t.std(ddof=1):.2f} | {(np.abs(t)>=2).sum()} |")
o += ["", "## 廣度（進場當下已知的家數，含自己）", "| 資料 | 門檻 | 達到：筆數（日期數）、方向（t） | 淨點 | 沒達到 | 差（t） | 扣同時間走勢後的差（t） |", "|---|---:|---:|---:|---:|---:|---:|"]
ea = T[T.era != "Y1A"].copy()
for lab, q0 in (("Y1A（登記）", T[T.era == "Y1A"]), ("2017～2023 全部幣（第 4 輪＋Y1B）", ea), ("合併 2017～2026", T)):
    q = brd(q0)
    for n in (2, 3, 4, 5, 6): u, w = q[q.b0 >= n], q[q.b0 < n]; a, b = dif(u, w), dif(u, w, "ex"); o.append(f"| {lab} | ≥ {n} | {fm(u)} | {u.net.mean():+.1f} | {f1(w)} | {a[0]:+.1f}（{a[1]:.2f}） | {b[0]:+.1f}（{b[1]:.2f}） |".replace("）、", "）、"))
q = brd(T[T.era == "Y1A"]); o += ["", "Y1A ≥ 4 家：逐年 " + "、".join(f"{y} {f1(q[(q.b0>=4)&(q.yr==y)])}" for y in (2024, 2025, 2026)) + f"；做空 {f1(q[(q.b0>=4)&(q.d==-1)])}、做多 {f1(q[(q.b0>=4)&(q.d==1)])}"]; dd = q[q.b0 >= 4].groupby("date").x.sum().sort_values(ascending=False); o += [f"≥ 4 家：拿掉最好 3 天剩 {f1(q[(q.b0>=4)&~q.date.isin(dd.index[:3])])}、最好 5 天剩 {f1(q[(q.b0>=4)&~q.date.isin(dd.index[:5])])}（共 {len(dd)} 天）"]
q["late"] = q.e - q.groupby(["date", "d"]).e.transform("min"); o += [f"≥ 4 家時，每天只取第 4 家出訊號那一刻進場的那幾筆平均（可執行的寫法）：{f1(q[q.b0>=4].sort_values('e').groupby(['date','d']).head(1).assign(x=lambda z: z.x))}，{len(q[q.b0>=4].groupby(['date','d']))} 次"]
q["n1"] = q.sort_values("e").groupby(["date", "d"]).cumcount() + 1
from scipy.stats import binom; o += ["", "## 是不是運氣", f"4 個機制題完全沒有效果時，至少 2 個 t ≥ 2（Y2c 算雙尾）的機率：約 {100*(1-np.prod([.977,.977,.955,.977])-sum(np.prod([(1-p if i==j else p) for i, p in enumerate([.977,.977,.955,.977])]) for j in range(4))):.1f}%；上表 47 個假時鐘裡，同一個時鐘「空−多 |t|≥2」與「廣度 t≥2」兩項同時成立的有 {((np.abs(oth[:,2])>=2)&(oth[:,6]>=2)).sum()} 個，至少一項成立的有 {((np.abs(oth[:,2])>=2)|(oth[:,6]>=2)).sum()} 個"]
out("out_b5.md", o)
