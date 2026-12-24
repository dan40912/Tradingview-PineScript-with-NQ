"""攻擊 5 執行：晚進場、滑價、止盈要穿過才算成交、止損多滑。"""
from rt import *
from numba import njit
g = D.load("NQ"); ev = ev_load(); q = ev[ev.seg.isin(IN)].reset_index(drop=True)
@njit(cache=True)
def sim2(O, H, L, C, e, d, tp, sl, end, thru, sslip):
    """止盈要穿過 thru 點才成交；止損成交在止損價再差 sslip 點，跳空穿過就用開盤價。同一根先算止損。"""
    p = O[e]; lastc = p
    for s in range(e, end + 1):
        if not np.isfinite(C[s]): continue
        if (L[s] <= p - sl) if d == 1 else (H[s] >= p + sl):
            gapx = d * (O[s] - p) if s > e else 0.0
            return min(-sl, gapx) - sslip
        if (H[s] >= p + tp + thru) if d == 1 else (L[s] <= p - tp - thru): return tp
        lastc = C[s]
    return d * (lastc - p)
def run(delay=0, thru=0., ss=0.):
    a, b = np.full(len(q), np.nan), np.full(len(q), np.nan)
    for x, r in enumerate(q.itertuples()):
        end = 539 if r.slot < D.RTH else 1109; s = D._next(g.O[r.i], r.slot + delay, end)
        if s < 0: continue
        a[x] = sim2(g.O[r.i], g.H[r.i], g.L[r.i], g.C[r.i], s, r.dir, D.TP, D.SL, end, thru, ss); b[x] = sim2(g.O[r.i], g.H[r.i], g.L[r.i], g.C[r.i], s, -r.dir, D.TP, D.SL, end, thru, ss)
    return a, b
L = ["# 攻擊 5 執行", "| 情況 | 淨點／筆（t） | 95%（以天重抽） | 方向優勢／筆（t） | S1+S2 淨點 | S3 淨點 |", "|---|---:|---|---:|---:|---:|"]
def row(n, a, b, cost):
    m = np.isfinite(a); y = a[m] - cost; dy = q.date[m]; ed = (a[m] - b[m]) / 2; B = ci(boot(y, dy)[:, 0]); s3 = (q.seg[m] == "S3").to_numpy()
    L.append(f"| {n} | {y.mean():+.1f}（{D.tday(y, dy):.2f}） | {B[0]:+.1f}～{B[1]:+.1f} | {ed.mean():+.1f}（{D.tday(ed, dy):.2f}） | {y[~s3].mean():+.1f} | {y[s3].mean():+.1f} |")
row("原版（成本 2.4 點）", *run(), 2.4); row("多滑 2 點", *run(), 4.4)
for k in (1, 2, 3, 5, 10): row(f"晚 {k} 分鐘", *run(k), 2.4)
row("晚 1 分＋多滑 2 點", *run(1), 4.4); row("晚 3 分＋多滑 2 點", *run(3), 4.4)
row("止盈要穿過 1 跳", *run(0, .25), 2.4); row("止盈穿過 2 點、止損再滑 3 點", *run(0, 2., 3.), 2.4)
row("最壞：晚 3 分＋多滑 2 點＋止盈穿過 2 點＋止損再滑 3 點", *run(3, 2., 3.), 4.4)
L += ["", "| 點（淨點／筆） | 準時 | 晚 1 | 晚 2 | 晚 3 | 晚 3＋滑 2 |", "|---|---:|---:|---:|---:|---:|"]
R = {k: run(k)[0] for k in (0, 1, 2, 3)}
for kd in D.KINDS:
    m = (q.kind == kd).to_numpy(); L.append(f"| {kd} | " + " | ".join(f"{np.nanmean(R[k][m])-2.4:+.1f}" for k in (0, 1, 2, 3)) + f" | {np.nanmean(R[3][m])-4.4:+.1f} |")
md("out_a5.md", L)
