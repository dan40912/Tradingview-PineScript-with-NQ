"""攻擊 1b：小幣資料品質。跳動單位相對 ADR、5 點格子比跳動單位還小的比例、缺分鐘、換價值區定義。用法：b2_quality.py run 幣｜sum"""
from rt5 import *
P = lambda s: f"{R5}/q_{s}.csv"
@njit(cache=True)
def tick(c):
    """相鄰收盤不同時的最小價差（取 1% 分位，避免浮點雜訊）。"""
    k = [abs(c[i + 1] - c[i]) for i in range(len(c) - 1) if np.isfinite(c[i]) and np.isfinite(c[i + 1]) and c[i] != c[i + 1]]
    return np.quantile(np.array(k), .01) if len(k) > 20 else np.nan
if sys.argv[1] == "run":
    s = sys.argv[2]; g = grid(s, "2017-08-17", "2026-12-23"); z = np.load(f"{R5}/day_{s}.npz"); base = z["era"] != ""; R = []; tk = np.array([tick(g.C[i, 930:1320]) for i in range(len(g.dates))]); tp = tk * g.f            # 一個跳動＝幾個縮放點
    c = g.C[:, 930:1320]; miss = np.isnan(c).mean(1); flat0 = np.array([np.mean(np.diff(r[np.isfinite(r)]) == 0) if np.isfinite(r).sum() > 2 else np.nan for r in c]); q = pd.DataFrame({"sym": s, "date": g.dates, "tick": tk, "tp": tp, "miss": miss, "flat": flat0, "era": z["era"]})[base]; q.to_csv(f"{R5}/qd_{s}.csv", index=False)
    ok = g.trad & base
    for b in (2.5, 5, 10, 20):
        for f in (.6, .7, .8):
            for a in (0, 1, 2): t = i2_trades(g, va(g, b, f, a), ok=ok); t["bin"], t["frac"], t["al"] = b, f, a; R.append(t)
    # 格子不小於 2 個跳動：逐日用 max(5 點, 2 跳動) 的格子（取整數倍跳動，格線對齊價格）
    n = len(g.dates); A = np.full((n, 2), np.nan)
    for i in range(n):
        if g.last[i] >= 0 and np.isfinite(g.f[i]) and np.isfinite(tk[i]): m = max(1, int(np.ceil(5 / tp[i]))); b = m * tk[i]; h = slice(930, 1320); eps = tk[i] / 2; v = D._va(g.L[i, h] * 0 + g.H[i, h] + eps, g.L[i, h] + eps, g.C[i, h] + eps, np.where(np.isfinite(g.C[i, h]), g.V[i, h], np.nan), b, .7, 0); A[i] = v[0], v[2]
    o = np.full((n, 2), np.nan); k = g.prev >= 0; o[k] = A[g.prev[k]] * g.f[k, None]; t = i2_trades(g, (o[:, 0], o[:, 1]), ok=ok); t["bin"], t["frac"], t["al"] = -1, .7, 0; R.append(t)
    R = pd.concat(R); R["era"] = z["era"][R.i.to_numpy()]; R["tp"] = tp[R.i.to_numpy()]; R["miss"] = miss[R.i.to_numpy()]; R.to_csv(P(s), index=False); print(s, len(R)); sys.exit()
Q = pd.concat([pd.read_csv(f"{R5}/qd_{s}.csv") for s in COINS]); o = ["## 跳動單位有多大（單位＝縮放點；ADR＝255 點，格子＝5 點）", "| 幣 | ～2023：一個跳動＝幾點（中位數） | 格子比跳動小的日子 | 收盤沒動的分鐘 | 缺分鐘 | 2024～：幾點 | 格子比跳動小的日子 | 收盤沒動的分鐘 | 缺分鐘 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
for s in COINS:
    r = []
    for w in (Q[(Q.sym == s) & (Q.date < "2024")], Q[(Q.sym == s) & (Q.date >= "2024")]): r += [f"{w.tp.median():.2f}", f"{100*(w.tp > 5).mean():.0f}%", f"{100*w.flat.mean():.0f}%", f"{100*w.miss.mean():.1f}%"]
    o.append(f"| {s} | " + " | ".join(r) + " |")
R = pd.concat([pd.read_csv(P(s)) for s in COINS]); o += ["", "## 換價值區定義（36 種）：方向優勢平均、範圍、t ≥ 2 的有幾種、登記版排第幾", "| 組 | 登記版 | 36 種平均 | 範圍 | t 平均 | t ≥ 2 | 登記版排名 | 淨點平均 | 格子對齊跳動單位（t） |", "|---|---:|---:|---|---:|---:|---:|---:|---:|"]
big = R.sym.isin(["BTC", "ETH"])
for lab, m in (("第 4 輪（BTC、ETH）", R.era == "R4"), ("Y1A 10 幣", R.era == "Y1A"), ("　Y1A 的 BTC、ETH", (R.era == "Y1A") & big), ("　Y1A 的 8 個小幣", (R.era == "Y1A") & ~big), ("Y1B 8 小幣", R.era == "Y1B"), ("BTC、ETH 2017～2026", big), ("全部", R.era != "")):
    q = R[m & (R.bin > 0)]; z = q.groupby(["bin", "frac", "al"]).apply(lambda u: pd.Series({"x": u.x.mean(), "t": D.tday(u.x.to_numpy(), u.date.to_numpy()), "net": u.net.mean()}), include_groups=False); b = z.loc[(5.0, .7, 0)]; a = R[m & (R.bin < 0)]
    o.append(f"| {lab} | {b.x:+.1f}（{b.t:.2f}） | {z.x.mean():+.1f} | {z.x.min():+.1f}～{z.x.max():+.1f} | {z.t.mean():.2f} | {(z.t>=2).sum()} | {(z.x>=b.x).sum()} | {z.net.mean():+.1f} | {a.x.mean():+.1f}（{D.tday(a.x.to_numpy(), a.date.to_numpy()):.2f}） |")
o += ["", "## 登記版依資料品質切（事後）", "| 組 | 筆數（日期數） | 方向優勢（t） |", "|---|---:|---:|"]; T = R[(R.bin == 5) & (R.frac == .7) & (R.al == 0) & ~big]
for lab, m in (("小幣：跳動 ≤ 1 點", T.tp <= 1), ("小幣：跳動 1～5 點", (T.tp > 1) & (T.tp <= 5)), ("小幣：跳動 > 5 點（格子比跳動小）", T.tp > 5), ("小幣：當天缺分鐘 < 1%", T.miss < .01), ("小幣：當天缺分鐘 ≥ 1%", T.miss >= .01), ("小幣：跳動 ≤ 2.5 點而且缺分鐘 < 1%", (T.tp <= 2.5) & (T.miss < .01)), ("　其中 ～2023", (T.tp <= 2.5) & (T.miss < .01) & (T.date < "2024")), ("　其中 2024～", (T.tp <= 2.5) & (T.miss < .01) & (T.date >= "2024"))): o.append(f"| {lab} | {fm(T[m])} |")
out("out_b2.md", o)
