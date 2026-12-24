"""攻擊 4c：u2 的「真實日順序重抽」為什麼讓最佳表看起來輸給現行？檢查抽幾塊（每塊 20 天）。"""
from rt2 import *
pre, post = open(os.path.join(HERE2, "d_u2.py")).read().split("n = 40000"); exec(pre.split("from rt2 import *", 1)[1])
mid = "sx = six()" + post.split("sx = six()", 1)[1].split("mean = q[:, 0].mean()")[0]; exec(mid.replace("range(60)", "range(NB)").replace("uv, reps, seed)", "uv, reps, seed, NB)")); mean = q[:, 0].mean() - 2.4
b_old = solve(ap, au, ad, w7, -np.ones((T, NE + 1, ND + 1), np.int64))[1].astype(np.int64); L = ["# 攻擊 4c 真實日順序重抽：塊數的影響（過關％／出局％；六點「剩一半」世界）", f"S1～S3 可交易日 {len(allday)} 天、六點 {len(sx)} 筆（其中落在這些日子 {int((st1-st0).sum())} 筆）→ 20 天一塊平均 {20*(st1-st0).sum()/len(allday):.1f} 筆；u2 抽 13 塊平均只有 {260*(st1-st0).sum()/len(allday):.0f} 筆，不到 250 筆", "| 抽幾塊 | 現行 | 現行÷波動 | U2 最佳表（+7） |", "|---:|---:|---:|---:|"]
for nb in (13, 16, 20, 60): L.append(f"| {nb} | " + " | ".join((lambda s: f"{100*s[0]:.0f}／{100*s[1]:.0f}")(bt(p, q[:, 0], q[:, 2], q[:, 3], vol, st0, st1, mean / 2 - mean, uv, 10000, 1, nb)) for p, uv in ((cur(4), False), (cur(4), True), (b_old, False))) + " |")
md("out_d3.md", L)
