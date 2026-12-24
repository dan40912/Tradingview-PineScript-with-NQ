"""攻擊 2：U7 的 D1 是不是開盤價失真。"""
from rt2 import *
DD = os.path.join(HERE2, "..", "..", "daily"); S = "XLK XLF XLE XLV XLI XLY XLP XLU XLB EWJ EWG EWU".split(); BIG = "SPY QQQ DIA IWM".split()
def get(s):
    d = pd.read_csv(os.path.join(DD, s + ".csv.gz")); r = d.high - d.low; d = d[~((d.open == d.close) & (r == 0))].copy(); r = d.high - d.low
    d["adr"] = r.rolling(10).mean().shift(1); d["x"] = (d.close - d.open) / d.adr * 100; d["s"] = np.where(d.open > d.high.shift(1), -1, np.where(d.open < d.low.shift(1), 1, 0)); d["loc"] = ((d.close - d.low) / r.replace(0, np.nan)).shift(1)
    d["pc"] = d.close.shift(1); d["gap"] = d.open / d.pc - 1; d["sym"] = s; d["adrp"] = d.adr / d.pc; d["ext"] = (d.open == d.high) | (d.open == d.low); d["nx"] = d.open.shift(-1); d["no"] = d.open.shift(-1); d["nc"] = d.close.shift(-1)
    return d.replace([np.inf, -np.inf], np.nan).dropna(subset=["x", "adr", "loc"])
Z = pd.concat([get(s) for s in S + BIG], ignore_index=True); spy = Z[Z.sym == "SPY"].set_index("date"); Z["sgap"] = Z.date.map(spy.gap); Z["sx"] = Z.date.map((spy.close / spy.open - 1)); Z["y"] = Z.date.str[:4].astype(int)
Z["cc"] = Z.close / Z.pc - 1; Z["scc"] = Z.date.map(spy.close / spy.pc - 1); Z["oc"] = Z.close / Z.open - 1
# beta：前 60 天收盤對收盤（只用過去）
Z["beta"] = Z.groupby("sym", group_keys=False).apply(lambda d: (d.cc.rolling(60).cov(d.scc) / d.scc.rolling(60).var()).shift(1)); Z["dev"] = (Z.gap - Z.beta * Z.sgap) / Z.adrp       # 開盤價偏離「SPY 推算的合理開盤」幾個 ADR
Z["fx"] = ((1 + Z.oc) * (1 + Z.gap) / (1 + Z.beta * Z.sgap) - 1) / Z.adrp * 100     # 如果開盤成交在合理價：合理開盤 → 收盤
P = [("1999～2011", 1999, 2011), ("2012～2023", 2012, 2023), ("2024～26", 2024, 2026)]
def st(x): return f"{x.mean():+.1f}（{tt(x):.2f}）" if len(x) > 20 else "—"
def pool(z, col="x", ab=None):
    z = z.copy(); z["ex"] = z[col] - z.groupby("sym")[col].transform("mean"); z = z[z.s != 0]; return z.assign(f=z.s * z.ex).groupby("date").f.mean()
A = Z[Z.sym.isin(S)]; L = ["# 攻擊 2 U7 的 D1（12 檔 ETF，單位 ADR 的 %，括號 t；每天平均成一個數字）", "| 做法 | " + " | ".join(p[0] for p in P) + " |", "|---|---:|---:|---:|"]
def row(nm, z, col="x"): L.append(f"| {nm} | " + " | ".join(st(pool(z[(z.y >= a) & (z.y <= b)], col)) for _, a, b in P) + " |")
row("原版（12 檔）", A); row("SPY、QQQ、DIA、IWM 同一題（流動性好）", Z[Z.sym.isin(BIG)]); row("只有 XLK、XLF、XLE（較熱門）", A[A.sym.isin(["XLK", "XLF", "XLE"])]); row("其餘 9 檔", A[~A.sym.isin(["XLK", "XLF", "XLE"])])
A = A.reset_index(drop=True); Z = Z.reset_index(drop=True)
def rowf(nm, fn, col="x"):
    c = []
    for _, a, b in P:
        z = A[(A.y >= a) & (A.y <= b)].copy(); z["ex"] = z[col] - z.groupby("sym")[col].transform("mean"); q = z[(z.s != 0) & fn(z)]; c.append(st(q.assign(f=q.s * q.ex).groupby("date").f.mean()) + f" {len(q)}")
    L.append(f"| {nm} | " + " | ".join(c) + " |")
side = lambda z: -z.s * z.dev                      # 正＝開盤比合理價更極端（往跳空方向多跑）
rowf("開盤偏離合理價 < 0.15 ADR（合理的開盤）", lambda z: z.dev.abs() < .15); rowf("開盤比合理價更極端 ≥ 0.15 ADR", lambda z: side(z) >= .15); rowf("同上 ≥ 0.40 ADR", lambda z: side(z) >= .40); rowf("開盤比合理價保守 ≥ 0.15 ADR", lambda z: side(z) <= -.15)
rowf("開盤價剛好是當天最高或最低", lambda z: z.ext); rowf("開盤價不是當天最高最低", lambda z: ~z.ext)
Z2 = A.copy(); Z2["sxa"] = Z2.sx * Z2.beta / Z2.adrp * 100; A["sxa"] = Z2.sxa; rowf("同樣訊號日，但改做 SPY（×beta，開盤→收盤）", lambda z: z.sxa.notna(), "sxa")
A["res"] = (A.oc - A.beta * A.sx) / A.adrp * 100; rowf("ETF 相對 SPY（扣掉大盤，開盤→收盤）", lambda z: z.res.notna(), "res")
# 不是「超出前日高低」也會彈回嗎：用 dev 的方向做
c = []
for _, a, b in P:
    z = A[(A.y >= a) & (A.y <= b) & (A.dev.abs() >= .15) & (A.s == 0)]; c.append(st((-np.sign(z.dev) * z.res).groupby(z.date).mean()) + f" {len(z)}")
L.append("| 沒超出前日高低，只因為開盤偏離合理價 ≥ 0.15 ADR 就反向做（相對 SPY） | " + " | ".join(c) + " |")
# 流動性：前 20 天平均成交金額（成交量另外從 Yahoo 抓，放在 $W/cache/etfvol）
import json
V = []
for s in S + BIG:
    f = os.path.join(os.environ["W"], "cache", "etfvol", s + ".json")
    r = json.load(open(f))["chart"]["result"][0]; q = r["indicators"]["quote"][0]; v = pd.DataFrame({"date": pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"), "v": q["volume"], "c": q["close"]}); v["dv"] = (v.v * v.c).rolling(20).mean().shift(1) / 1e6; v["sym"] = s; V.append(v[["date", "sym", "dv"]])
V = pd.concat(V).drop_duplicates(["date", "sym"]); A = A.merge(V, on=["date", "sym"], how="left"); Z = Z.merge(V, on=["date", "sym"], how="left")
for lo, hi in ((0, 3), (3, 15), (15, 75), (75, 300), (300, 1e9)): rowf(f"前 20 天平均成交金額 {lo}～{hi if hi < 1e8 else '∞'} 百萬美元", lambda z: (z.dv >= lo) & (z.dv < hi))
L += ["", "## 逐年（12 檔原版／四大 ETF／開盤最高或最低的比例：12 檔、四大）", "| 年 | 12 檔 t | 12 檔 % | 四大 % | 12 檔開盤＝極值 | 四大開盤＝極值 | 開盤偏離合理價的中位（ADR） |", "|---|---:|---:|---:|---:|---:|---:|"]
for y in range(1999, 2027):
    a, b = A[A.y == y], Z[(Z.y == y) & Z.sym.isin(BIG)]; p, q = pool(a), pool(b); L.append(f"| {y} | {tt(p):.2f} | {p.mean():+.1f} | {q.mean():+.1f} | {a.ext.mean()*100:.0f}% | {b.ext.mean()*100:.0f}% | {a.dev.abs().median():.2f} |")
L += ["", "## 各檔 1999～2011：D1（t）、開盤＝極值比例、偏離合理價中位（ADR）", "| 檔 | D1 | 2012～23 | 開盤＝極值 | 偏離中位 | 合理開盤的日子 |", "|---|---:|---:|---:|---:|---:|"]
for s in S + BIG:
    z = Z[(Z.sym == s) & (Z.y >= 1999) & (Z.y <= 2011)].copy(); m = z.x.mean(); q = z[z.s != 0]; f = q.s * (q.x - m); w = Z[(Z.sym == s) & (Z.y >= 2012) & (Z.y <= 2023)]; w2 = w[w.s != 0]; f2 = w2.s * (w2.x - w.x.mean()); L.append(f"| {s} | {st(f)} | {st(f2)} | {z.ext.mean()*100:.0f}% | {z.dev.abs().median():.2f} | {st(f[q.dev.abs()<.15])} |")
# 成本：1 個 ADR% 等於多少基點
z = A[(A.y >= 1999) & (A.y <= 2011)]; w = A[(A.y >= 2012) & (A.y <= 2023)]
L += ["", f"換成錢：1999～2011 的 +9.5% ADR ≈ {9.53*z.adrp.median()*100:.0f} 個基點、2012～2023 的 +1.7% ≈ {1.67*w.adrp.median()*100:.1f} 個基點（ADR 中位 {z.adrp.median()*100:.2f}%、{w.adrp.median()*100:.2f}%）。早年一跳 $1/16～$1/64 或 1 美分、價格約 ${z.close.median():.0f}，1 美分＝{100/z.close.median():.1f} 基點。"]
md("out_b.md", L)
