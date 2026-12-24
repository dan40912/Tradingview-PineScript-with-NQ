"""U6 換止盈止損時，勝率有多少是數學、多少是訊號。"""
from common import *
g = D.load("NQ"); ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); sx = six(); s4 = sx[sx.seg == "S4"].reset_index(drop=True); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True)
TP, SL = [15., 30., 55., 80., 110., 145.], [55., 100., 145., 200.]
out = [f"「每天都做」{len(ev)} 筆、六點 {len(sx)} 筆（S1～S3）。勝率＝扣成本後賺錢的比例；打平勝率＝（止損＋2.4）÷（止盈＋止損），假設沒有時間出場。", "| 止盈／止損 | 打平勝率 | 每天都做：勝率 | 每天都做：每筆淨點 | 六點：勝率 | 六點：每筆淨點（t） | 六點多贏幾個百分點 | S4 六點淨點 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
X, Y = [], []
for sl in SL:
    for tp in TP:
        a, b, c = run(g, ev, tp, sl)[:, 0] - 2.4, run(g, sx, tp, sl)[:, 0] - 2.4, run(g, s4, tp, sl)[:, 0] - 2.4
        X.append((a > 0).mean()); Y.append((b > 0).mean())
        out.append(f"| {tp:.0f}／{sl:.0f} | {100*(sl+2.4)/(tp+sl):.1f}% | {100*(a>0).mean():.1f}% | {a.mean():+.1f} | {100*(b>0).mean():.1f}% | {b.mean():+.1f}（{D.tday(b, sx.i):.1f}） | {100*((b>0).mean()-(a>0).mean()):+.1f} | {c.mean():+.1f} |")
X, Y = np.array(X), np.array(Y); d = Y - X
out += ["", f"24 格裡，六點的勝率差異有 {100*(1-d.var()/Y.var()):.0f}% 可以由「每天都做」的勝率解釋（也就是結構）；訊號平均多贏 {100*d.mean():+.1f} 個百分點（{100*d.min():+.1f}～{100*d.max():+.1f}）。"]
save("u6", out)
