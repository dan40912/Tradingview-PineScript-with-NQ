"""攻擊 7：T5 日線為什麼看不到？拆成（a）規則差多少（b）檢定力夠不夠（c）更像盤中規則的日線版本。"""
from rt import *
g = D.load("NQ"); ev = ev_load(); lv = D.levels(g)
Cf = pd.DataFrame(g.C).ffill(axis=1).to_numpy(); n = len(g.dates)
ok = g.trad & (g.prev >= 0) & np.isfinite(g.adr) & np.isin(g.seg, IN) & np.isfinite(g.O[:, 930]) & np.isfinite(lv[:, 0])
op, cl, A = g.O[:, 930], Cf[:, 1319], g.adr
oc = (cl - op) / A * 100; base = oc[ok].mean()
i2 = ev[(ev.kind == "I2") & ev.seg.isin(IN)].set_index("i"); has = np.zeros(n, bool); has[i2.index] = True
s_va = np.where(op > lv[:, 1], -1, np.where(op < lv[:, 0], 1, 0)); s_rg = np.where(op > lv[:, 2], -1, np.where(op < lv[:, 3], 1, 0))
def one(x): x = np.asarray(x, float); return f"{x.mean():+.1f}（{x.mean()/(x.std(ddof=1)/np.sqrt(len(x))):.2f}、{len(x)}）"
L = ["# 攻擊 7 為什麼日線看不到", "## a 同一段 NQ 資料（S1～S3），從日線版一步一步走到 I2（%ADR，括號 t、天數）", "| 步驟 | 結果 |", "|---|---:|"]
f = lambda m, s: s[m] * (oc[m] - base)
m1 = ok & (s_rg != 0); m2 = ok & (s_va != 0)
L.append(f"| 1. T5 的 D1：開在前日高低之外，開盤反向做到收盤 | {one(f(m1, s_rg))} |")
L.append(f"| 2. 改成開在價值區之外 | {one(f(m2, s_va))} |")
L.append(f"| 3a. 其中後來 I2 有進場的日子，仍從開盤做 | {one(f(m2 & has, s_va))} |")
L.append(f"| 3b. 其中後來 I2 沒進場的日子，從開盤做 | {one(f(m2 & ~has, s_va))} |")
I = i2.index[ok[i2.index]]; q = i2.loc[I]
for nm, h in (("4. I2 真正的進場點 → 15:59", None), ("5. 進場點 → 60 分鐘", 60)):
    x = q.dir.to_numpy() * ((cl[I] if h is None else Cf[I, q.slot + h - 1]) - q.entry.to_numpy()) / A[I] * 100; L.append(f"| {nm} | {one(x)} |")
L.append(f"| 6. 55／145 的方向優勢（點） | {one(q.edge)} |")
same = m1 & has
L.append(f"\n- D1 的 {m1.sum()} 天裡 I2 只有 {same.sum()} 天進場（{same.sum()/m1.sum():.0%}）；I2 的 {len(I)} 天裡只有 {same.sum()/len(I):.0%} 是 D1 日（其餘開在價值區外、但仍在前日高低之內）")
z = [(s_rg[i] * (oc[i] - base), i2.loc[i, "edge"]) for i in np.where(same)[0]]; L.append(f"- 兩者都有的日子，日線 D1 報酬和 I2 方向優勢的相關 {np.corrcoef(*zip(*z))[0,1]:.2f}")
# b 檢定力
D1 = f(m1, s_rg); x4 = q.dir.to_numpy() * (cl[I] - q.entry.to_numpy()) / A[I] * 100
DD = os.path.join(HERE, "..", "..", "daily")
def day(s):
    d = pd.read_csv(os.path.join(DD, s + ".csv.gz")); r = d.high - d.low; d["adr"] = r.rolling(10).mean().shift(1); d["ph"], d["pl"] = d.high.shift(1), d.low.shift(1); return d.dropna().reset_index(drop=True)
Q = day("QQQ"); Q["x"] = (Q.close - Q.open) / Q.adr * 100; Q["s"] = np.where(Q.open > Q.ph, -1, np.where(Q.open < Q.pl, 1, 0)); Z = Q[(Q.date >= "1999") & (Q.date < "2024")]; se = (Z.s * (Z.x - Z.x.mean()))[Z.s != 0]; se = se.std() / np.sqrt(len(se))
from scipy.stats import norm
exp = same.sum() / m1.sum() * x4.mean()
L += ["", "## b 檢定力", f"- D1 的標準誤 {se:.2f}% ADR → 單尾 t≥2 有八成把握抓到的最小效果是 {se*(2+.84):.1f}% ADR", f"- 假如 I2 完全是真的（進場到收盤 {x4.mean():+.1f}% ADR），而且只在 D1 日裡 I2 有進場的 {same.sum()/m1.sum():.0%} 天出現，稀釋後 D1 預期只有 {exp:+.1f}% ADR → 通過 t≥2 的機率 {1-norm.cdf(2-exp/se):.0%}（1999～2023 實際 +3.1）"]
# c 用日線就能模擬、不偷看的版本：開盤在前低之上、盤中碰到前低 → 掛在前低買，抱到收盤（前高放空同理）；再把價位平移當假價位
G = np.round(np.arange(-.3, .301, .1), 2)
def touch(d, a, b, dl, side):
    d = d[(d.date >= a) & (d.date <= b)]; lev = (d.pl if side == 1 else d.ph) + side * -dl * d.adr       # dl>0＝離開盤更遠
    hit = (d.open > lev) & (d.low <= lev) if side == 1 else (d.open < lev) & (d.high >= lev)
    return (side * (d.close - lev) / d.adr * 100)[hit]
PER = [("1999-01-01", "2011-12-31"), ("2012-01-01", "2023-12-31"), ("2024-01-01", "2026-12-23")]
L += ["", "## c 更像「前低多／前高空」的日線版：碰到前一日低（高）就在那個價位反向進場、抱到收盤（%ADR，括號 t、筆數）", "平移 0＝真價位；正＝比前日低（高）更遠 0.1 ADR。這是事後加的探索，只供參考。", "| 標的 | 方向 | 期間 | " + " | ".join(f"{x:+.1f}" for x in G) + " |", "|---|---|---|" + "---:|" * len(G)]
rth = pd.DataFrame({"date": g.dates, "open": op, "high": np.nanmax(np.where(np.isfinite(g.H[:, 930:1320]), g.H[:, 930:1320], -1), 1), "low": np.nanmin(np.where(np.isfinite(g.L[:, 930:1320]), g.L[:, 930:1320], 1e9), 1), "close": cl, "adr": A, "ph": lv[:, 2], "pl": lv[:, 3]})[g.trad].dropna()
S = {}
for nm in ("QQQ", "SPY", "DIA", "IWM"):
    d = day(nm)
    for sd, sn in ((1, "前低買"), (-1, "前高空")):
        for a, b in PER:
            c = [touch(d, a, b, x, sd) for x in G]; S[nm, sd, a] = c
            if nm == "QQQ": L.append(f"| {nm} | {sn} | {a[:4]}～{b[:4]} | " + " | ".join(one(v) for v in c) + " |")
for sd, sn in ((1, "前低買"), (-1, "前高空")): L.append(f"| NQ 期貨 | {sn} | 2024～26-12 | " + " | ".join(one(touch(rth, "2024", "2027", x, sd)) for x in G) + " |")
L += ["", "真價位（平移 0）－平移 ±0.1、±0.2 的平均，1999～2023："]
for sd, sn in ((1, "前低買"), (-1, "前高空")):
    r = []
    for nm in ("QQQ", "SPY", "DIA", "IWM"):
        v = [np.concatenate([S[nm, sd, PER[0][0]][k], S[nm, sd, PER[1][0]][k]]) for k in range(len(G))]
        r.append(f"{nm} 真 {one(v[3])}、差 {v[3].mean() - np.mean([v[k].mean() for k in (1, 2, 4, 5)]):+.1f}")
    L.append(f"- {sn}：" + "；".join(r))
md("out_a7.md", L)
