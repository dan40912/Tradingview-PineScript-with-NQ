"""攻擊 6：多重檢定、論文同一段資料、1970～1998 收盤到收盤、其他 ETF、開盤價品質、要等多久才驗得出來。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt3 import *
import rt3
from scipy.stats import norm
a, da = v1a(); b, _ = v1b(); out = ["## 多重檢定", "", "| 題 | 用哪個 t | 單尾 p | × 5（本輪） | × 10（加第 1 輪 D1～D5） | × 20（三輪事先登記的方向題約 20 題） |", "|---|---|---:|---:|---:|---:|"]
for nm, s in (("V1a", a), ("V1b", b)):
    x, m, _ = st(s)
    for l, t in (("Newey-West", nw(x)), ("以月叢集", cl(x, m))): p = 1 - norm.cdf(t); out.append(f"| {nm} | {l} {t:.2f} | {p:.4f} | {min(1,5*p):.3f} | {min(1,10*p):.3f} | {min(1,20*p):.3f} |")
# 要等多久
out += ["", "## 往後要幾天才驗得出來（單尾 2.5%、檢定力 80%）", ""]
for nm, s in (("V1a", a), ("V1b", b)):
    x, m, _ = st(s, H2); sd = x.std(); out.append(f"- {nm}：2012～2023 平均 {x.mean():+.1f}、標準差 {sd:.0f} 基點。真的有這麼多要 {(2.8*sd/x.mean())**2:,.0f} 天＝{(2.8*sd/x.mean())**2/(len(x)/12):.0f} 年；只剩一半要 {4*(2.8*sd/x.mean())**2/(len(x)/12):.0f} 年")
# 論文期間以外：^GSPC 收盤到收盤 1970～1998
g = pd.read_csv(os.path.join(H, "data", "GSPC.csv.gz")).set_index("date"); r = (g.close / g.close.shift(1) - 1).fillna(0); y = rd("TNX").close.reindex(g.index).ffill().bfill()
sv = (rt3.n, rt3.rs, rt3.fst, rt3.lst, rt3.mon, rt3.ix)
rt3.n = len(g); rt3.rs = r.to_numpy(); rt3.ix = g.index.to_numpy(); rt3.mon = np.array([d[:7] for d in rt3.ix]); mm = rt3.mon; F = np.ones(rt3.n, int); L = np.ones(rt3.n, int)
for i in range(1, rt3.n): F[i] = 1 if mm[i] != mm[i - 1] else F[i - 1] + 1
for i in range(rt3.n - 2, -1, -1): L[i] = 1 if mm[i] != mm[i + 1] else L[i + 1] + 1
rt3.fst, rt3.lst = F, L; rb = (y.shift(1) / 100 / 252 - 8 * (y - y.shift(1)) / 100).fillna(0).to_numpy(); A = rt3.v1a(rb=rb)[0]; B = rt3.v1b(rb=rb)[0]; X = r.to_numpy() * 1e4
out += ["", "## 論文期間（1997～2023）以外：S&P 500 指數、收盤到收盤（1970 年代起的開盤價不可用，只能看整天）", "", "| 題 | 1970～1979 | 1980～1989 | 1990～1998 | 1970～1998 | 1999～2023 | 2024～26-11 |", "|---|---:|---:|---:|---:|---:|---:|"]
def cc(s, p, q): k = (s != 0) & (rt3.ix >= p) & (rt3.ix <= q); return f"{(s*X)[k].mean():+.1f}（{cl((s*X)[k], mm[k]):.2f}）"
PP = (("1970-02-01", "1979-12-31"), ("1980-01-01", "1989-12-31"), ("1990-01-01", "1998-12-31"), ("1970-02-01", "1998-12-31"), ("1999-01-01", "2023-12-31"), ("2024-01-01", "2026-11-30"))
for nm, s in (("V1a 月底版", A), ("V1b 門檻版", B), ("月底每次都做多", np.where(L <= 5, 1, 0))): out.append(f"| {nm} | " + " | ".join(cc(s, *p) for p in PP) + " |")
rt3.n, rt3.rs, rt3.fst, rt3.lst, rt3.mon, rt3.ix = sv
# 其他 ETF（訊號不變）
out += ["", "## 同樣訊號做別的 ETF（白天，1999～2023；月 t）", "", "| ETF | V1a | 前半 | 後半 | V1b | 前半 | 後半 |", "|---|---:|---:|---:|---:|---:|---:|"]
for e in ("SPY", "QQQ", "DIA", "IWM", "XLF", "XLK", "XLU", "XLP", "EWJ", "EWG", "EWU"):
    d = rd(e); v = ((d.close / d.open - 1) * 1e4).reindex(IX).to_numpy(); c = []
    for s in (a, b):
        for w in (MAIN, H1, H2): k = (s != 0) & w & np.isfinite(v); c.append(f"{(s*v)[k].mean():+.1f}（{cl((s*v)[k], mon[k]):.2f}）" if w is MAIN else f"{(s*v)[k].mean():+.1f}")
    out.append(f"| {e} | " + " | ".join(c) + " |")
# 開盤價品質
S = Z["SPY"]; Q = Z["QQQ"]; out += ["", "## SPY、QQQ 開盤價品質：開盤剛好等於前一天收盤的比例；開盤就是當天最高或最低的比例", ""]
for k, d in Z.items(): yy = d.index.str[:4]; e = (d.open == d.close.shift(1)); h = (d.open >= d.high - 1e-9) | (d.open <= d.low + 1e-9); out.append(f"- {k}：" + "、".join(f"{y} {100*e[yy == y].mean():.0f}%／{100*h[yy == y].mean():.0f}%" for y in ("1999", "2001", "2003", "2005", "2008", "2012", "2016", "2020", "2023")))
out += [f"- 拿掉 1999～2001：V1a {fm(a, per('2002-01-01','2023-12-31'))}；V1b {fm(b, per('2002-01-01','2023-12-31'))}"]
o = pd.concat([S.on, Q.on], axis=1).mean(axis=1).reindex(IX).to_numpy(); k = (a != 0) & MAIN & np.isfinite(o); out += [f"- V1a 夜盤 {(a*o)[k].mean():+.1f}、白天 {(a*DAY)[k].mean():+.1f}、合計 {(a*(o+DAY))[k].mean():+.1f}；V1b 夜盤 {(b*o)[(b!=0)&MAIN&np.isfinite(o)].mean():+.1f}"]
save("out_a5.md", out)
