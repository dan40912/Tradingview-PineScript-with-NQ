"""補充：T2 的 18 點裡有 5 點不是方向。是「前日價位本來就容易來回震盪」，還是挑選留下的痕跡？只讀 t7_raw.npy，不重做 T7。"""
from rt import *
o = np.load(os.path.join(HERE, "..", "t7_raw.npy")).astype(float).sum(2)      # 次 × 76 組 × (筆數, 損益, 方向優勢)
nd = lambda ix: (o[:, ix, 1] - o[:, ix, 2]).sum(1) / o[:, ix, 0].sum(1)
raw = [m for m in range(76) if (m < 48 and m % 3 == 0) or (48 <= m < 72 and m % 2 == 0) or m in (72, 74)]
six = [3 * 6 + 3 + 1, 4 * 6 + 1, 48 + 4 * 4 + 1, 48 + 1, 72, 74]                 # 前高空+VWAP、前低多+VWAP、亞洲前低多+ES、亞洲VAL多+ES、I2 多空
L = ["# 補充：非方向的部分（本方向與反方向的平均，未扣成本）", "| 組 | 真 | 假（5%～95%） | p |", "|---|---:|---|---:|"]
for n, ix in (("六點裡的五點（T7 家族沒有「早盤夜低多＋波動」）", six), ("T7 全部 76 個", list(range(76))), ("T7 沒過濾的 30 個", raw), ("T7 扣掉這幾個之後的 70 個", [m for m in range(76) if m not in six])):
    x = nd(ix); L.append(f"| {n} | {x[0]:+.1f} | {x[1:].mean():+.1f}（{np.quantile(x[1:],.05):+.1f}～{np.quantile(x[1:],.95):+.1f}） | {(1+(x[1:]>=x[0]).sum())/len(x):.3f} |")
ev = ev_load(); q = ev[ev.seg.isin(IN)]
L += ["", "# 補充：不同「天」的算法", "| 指標 | 每筆等重、以天叢集 t | 每天等重（先算每天平均）：平均、t | 每天合計：平均、t |", "|---|---:|---:|---:|"]
for c, n, k in (("x60", "T1 60 分 %ADR", 100), ("exc", "T2 訊號−每天都做", 1), ("edge", "方向優勢", 1), ("net", "淨點", 1)):
    z = q.dropna(subset=[c]); a = z.groupby("date")[c].mean() * k; b = z.groupby("date")[c].sum() * k
    L.append(f"| {n} | {z[c].mean()*k:+.1f}、{D.tday(z[c], z.date):.2f} | {a.mean():+.1f}、{D.tstat(a):.2f} | {b.mean():+.1f}、{D.tstat(b):.2f} |")
n = q.groupby("date").date.transform("size")
L.append("\n每天筆數 → 60 分 %ADR／方向優勢／淨點：" + "；".join(f"{lab} {len(z)} 筆 {z.x60.mean()*100:+.1f}／{z.edge.mean():+.1f}／{z.net.mean():+.1f}" for lab, z in (("1 筆", q[n == 1]), ("2 筆", q[n == 2]), ("3 筆以上", q[n >= 3]))))
md("out_a8.md", L)
