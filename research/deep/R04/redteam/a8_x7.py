"""次要攻擊：X7 夜盤波動預測上午振幅，拿來決定口數，風險會不會更平均（不看賺賠）。係數只用 S1，看 S2～S4。"""
from rt4 import *
src = open(os.path.join(HERE, "..", "x7.py")).read(); HERE_ = HERE; HERE = os.path.join(HERE_, ".."); vix = pd.read_csv(os.path.join(HERE, "..", "daily", "^VIX.csv.gz")).set_index("date").close.sort_index(); import statsmodels.api as sm, warnings; warnings.simplefilter("ignore")
body = src[src.index("    g = D.load(sym); op"):src.index("    for s in (\"S1\", \"S2\"")]; body = "\n".join(l[4:] for l in body.splitlines()); out = []
@njit(parallel=True, cache=True)
def risk(O, H, L, C, ix):
    """每天：09:35～11:25 每 10 分鐘、多空都做。回傳 [55／145 的平均虧損, 55／145 損益均方根, 不設停損抱到 12:29 的均方根]（點、每口）。"""
    R = np.full((len(ix), 3), np.nan)
    for x in prange(len(ix)):
        i = ix[x]; n = 0; a = b = c = 0.0
        for s in range(935, 1050, 10):
            if not np.isfinite(O[i, s]): continue
            for d in (1, -1):
                p = D.sim(O[i], H[i], L[i], C[i], s, d, 55.0, 145.0, 1109)[0]; q = D.sim(O[i], H[i], L[i], C[i], s, d, 1e9, 1e9, 1109)[0]; n += 1; a += max(-p, 0); b += p * p; c += q * q
        if n: R[x] = a / n, (b / n) ** .5, (c / n) ** .5
    return R
for sym in ("NQ", "ES"):
    exec(body); d["i"] = [np.where(g.dates == q)[0][0] for q in d.date]; k = 1 if sym == "NQ" else (255.2 / np.nanmedian(g.adr) if False else 1); R = risk(g.O, g.H, g.L, g.C, d.i.to_numpy()); d["loss"], d["rms"], d["raw"] = R.T
    A, B = ["m0", "v", "gap"], ["m0", "v", "gap", "on", "nr"]; q = lambda X: np.exp((sm.OLS(d[d.seg == "S1"].y, sm.add_constant(d[d.seg == "S1"][X])).fit()).predict(sm.add_constant(d[X], has_constant="add"))) * d.op
    d["現行：10 天平均日振幅"] = g.adr[d.i.to_numpy()]; d["前 10 天上午振幅"] = np.exp(d.m0) * d.op; d["基準模型"] = q(A); d["夜盤模型"] = q(B); d["10 天平均 × 夜盤波動（不用迴歸）"] = np.sqrt(d["前 10 天上午振幅"] * d.rv * d.op); d["固定口數"] = 1.0; d["事後真振幅（做不到）"] = d.r
    M = ["固定口數", "現行：10 天平均日振幅", "前 10 天上午振幅", "基準模型", "夜盤模型", "10 天平均 × 夜盤波動（不用迴歸）", "事後真振幅（做不到）"]
    if sym == "NQ": out += ["每天風險＝每口風險 ÷ 預測振幅。數字＝每天風險（取 log）的標準差，越小越平均；括號＝最大 5% 的日子是中位數的幾倍", ""]
    for seg, lab in ((("S2", "S3", "S4"), "S2～S4"), (("S2",), "S2"), (("S3",), "S3")):
        z = d[d.seg.isin(seg)]; out += [f"### {sym} {lab}（{len(z)} 天）", "| 決定口數的方法 | 上午振幅 | 不設停損的損益大小 | 55／145 的平均虧損 | 55／145 損益大小 |", "|---|---:|---:|---:|---:|"]
        for m in M: out.append(f"| {m} | " + " | ".join((lambda v: f"{np.log(v[v > 0]).std():.3f}（{np.quantile(v, .95)/np.median(v):.1f}）")(z[c] / z[m]) for c in ("r", "raw", "loss", "rms")) + " |")
    z = d[d.seg.isin(["S2", "S3", "S4"])]; rng = np.random.default_rng(1); f = lambda y, a, b, c: np.log(y[c] / y[a]).std() - np.log(y[c] / y[b]).std(); bs = [f(z.iloc[(np.concatenate([np.arange(s, s + 10) for s in rng.integers(0, len(z) - 10, len(z) // 10)]))], "現行：10 天平均日振幅", "夜盤模型", "r") for _ in range(500)]; out.append(f"\n{sym} 上午振幅：現行 − 夜盤模型 ＝ {f(z, '現行：10 天平均日振幅', '夜盤模型', 'r'):.3f}（10 天一塊重抽 95%：{np.quantile(bs, .025):+.3f}～{np.quantile(bs, .975):+.3f}）")
    e = lambda y, m: (np.log(y.r) - np.log(y[m]) - (np.log(d[d.seg == 'S1'].r) - np.log(d[d.seg == 'S1'][m])).mean()).abs()
    for s in ("S2", "S3"):
        y = d[d.seg == s]; a, b, c = e(y, "基準模型"), e(y, "夜盤模型"), e(y, "前 10 天上午振幅"); idx = [np.concatenate([np.arange(u, u + 10) for u in rng.integers(0, len(y) - 10, len(y) // 10)]) for _ in range(500)]; h = [1 - b.to_numpy()[i].mean() / a.to_numpy()[i].mean() for i in idx]; h2 = [1 - b.to_numpy()[i].mean() / c.to_numpy()[i].mean() for i in idx]; out.append(f"{sym} {s} 誤差改善：比基準 {100*(1 - b.mean()/a.mean()):+.1f}%（95% {100*np.quantile(h, .025):+.0f}～{100*np.quantile(h, .975):+.0f}%）；比單純前 10 天平均 {100*(1 - b.mean()/c.mean()):+.1f}%（{100*np.quantile(h2, .025):+.0f}～{100*np.quantile(h2, .975):+.0f}%）")
    out.append("")
    if sym == "NQ":
        ev = pd.read_csv(os.path.join(HERE, "..", "R01", "events.csv.gz")); out.append(f"六個點 {len(ev)} 筆裡，09:30 以前就進場的（亞洲單）{(ev.slot < 930).mean()*100:.0f}%；最早的早盤進場 slot {ev.slot[ev.slot >= 930].min()}（09:{ev.slot[ev.slot >= 930].min() - 900:02d}）")
        w = ev[ev.slot >= 930].merge(d[["date", "seg"] + M], on="date", suffixes=("", "_d")); w = w[w.seg.isin(["S2", "S3", "S4"])]; ls = w[w.pts < 0]; out.append(f"真的早盤單，S2～S4 虧損 {len(ls)} 筆，每筆虧損金額（÷ 平均）的標準差：" + "、".join(f"{m} {(lambda v: v.std()/v.mean())(-ls.pts / ls[m]):.2f}" for m in M[:5]))
        for m in ("固定口數", "現行：10 天平均日振幅", "夜盤模型"):
            z2 = d[d.seg.isin(["S2", "S3", "S4"])]; ref = 255.2 if "現行" in m else np.median(d[d.seg == "S1"][m]); v = np.clip(z2[m] / ref, 1, 3); qn = np.maximum(1, np.floor(4 / v + .5)); y = z2.rms * qn * 2; out.append(f"取整數口數（4 口 ÷ 倍數，倍數夾在 1～3）{m}：平均 {qn.mean():.2f} 口，55／145 損益大小的變異係數 {y.std()/y.mean():.2f}，振幅 × 口數的變異係數 {(z2.r*qn).std()/(z2.r*qn).mean():.2f}")
HERE = HERE_; save("out_a8.md", out)
