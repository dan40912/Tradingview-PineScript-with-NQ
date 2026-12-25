"""比對：把我的引擎改成主程式的讀法（格子用「價值區那天」的 ADR、要有 60 天歷史），逐筆對主程式的中間檔，再看每個差異來自哪個定義。"""
from z_core import *
C5 = f"{W}/cache/coins5"; spy = spy_days(); us = set(spy); arr = {s: coin(s) for s in COINS}
def h60(a): return np.cumsum(np.isfinite(a)) > 60
def allc(days, va, clock=570, syms=COINS, need60=True):
    R = []
    for s in syms: m = Mkt(arr[s], days, clock=clock, va_adr=va); t = m.run(True); R.append(t[h60(m.adr)[t.i]].assign(sym=s) if need60 else t.assign(sym=s))
    return pd.concat(R, ignore_index=True)
def match(n, a, b):
    m = a.merge(b, on=["date", "sym"], how="outer", suffixes=("", "_t"), indicator=True); z = m[m._merge == "both"]; print(f"{n}：我 {len(a)}、主 {len(b)}；兩邊都有 {len(z)}，方向進場都同 {((z.d==z.d_t)&(z.e==z.e_t)).sum()}，優勢最大差 {(z.edge-z.x).abs().max():.1e}；只有我 {(m._merge=='left_only').sum()}（{sorted(set(m[m._merge=='left_only'].date))[:5]}）、只有主 {(m._merge=='right_only').sum()}", flush=True)
rd = lambda f: pd.concat([pd.read_csv(f"{C5}/{f}_{s}.csv").assign(sym=s) for s in COINS], ignore_index=True)
def fix(t): t = t.copy(); t["e"] = t.e - 930; return t
A = allc(spy, "prev"); X = A[A.date >= "2024-01-01"]; match("Y1A", X, fix(rd("i2")))
CK = rd("clock"); match("Y2b 09:30", X, fix(CK[CK.clock == 570]))
cal = [d.strftime("%Y-%m-%d") for d in pd.date_range("2023-06-01", "2026-12-23")]; CA = rd("cal"); Ym = CA[CA.rule == "I2"]; Y = {}
for va in ("prev", "use"): y = allc(cal, va); Y[va] = y[y.date >= "2024-01-01"].assign(us=lambda q: q.date.isin(us))
match("Y2a", Y["prev"], fix(Ym))
def yd(n, q): m, se, t = cdiff(q.edge, q.date, q.us); print(f"  Y2a {n}：有開 {q.edge[q.us].mean():+.2f}（{q.us.sum()}）、沒開 {q.edge[~q.us].mean():+.2f}（{(~q.us).sum()}），差 {m:+.2f}（t {t:.3f}）")
for va in Y: yd("格子＝" + va, Y[va])
def br(q):
    k = q.merge(q[["date", "d", "e", "sym"]], on=["date", "d"], suffixes=("", "_k")); return k[k.e_k <= k.e].groupby(["date", "sym"]).size().reindex(pd.MultiIndex.from_frame(q[["date", "sym"]])).to_numpy()
XU = pd.read_csv(f"{CACHE}/y1a_trades.csv")
def two(n, q):
    m, se, t = cdiff(q.edge, q.date, br(q) >= 4); m2, _, t2 = cdiff(q.edge, q.date, q.d == -1); a, s_, ta, *_ = ct(q.edge, q.date); print(f"  {n}：{len(q)} 筆 {a:+.2f}（t {ta:.2f}）；Y2d {m:+.2f}（t {t:.3f}）；Y2c 空−多 {m2:+.2f}（t {t2:.3f}）")
two("格子＝use（我）", XU); two("格子＝prev", X); two("格子＝prev、去 2025-11-28（主程式 Y1A）", X[X.date != "2025-11-28"])
# 其他格寬：看 Y2a、Y2c、Y2d 會不會翻
for bw in (2.5, 4., 6., 7.5, 10.):
    for va in ("prev", "use"):
        q = pd.concat([Mkt(arr[s], cal, va_adr=va, binw=bw).run(True).assign(sym=s) for s in COINS]); q = q[q.date >= "2024-01-01"].assign(us=lambda z: z.date.isin(us)); yd(f"格寬 {bw}、{va}", q)
        q = pd.concat([Mkt(arr[s], spy, va_adr=va, binw=bw).run(True).assign(sym=s) for s in COINS], ignore_index=True); two(f"格寬 {bw}、{va}", q[q.date >= "2024-01-01"].reset_index(drop=True))
# Y1B
big = A[A.sym.isin(["BTC", "ETH"]) & (A.date < "2024")].groupby(["date", "d"]).e.min().rename("be"); B = A[(A.date < "2024") & ~A.sym.isin(["BTC", "ETH"])].merge(big, on=["date", "d"], how="left"); show("Y1B(a) prev", B); show("Y1B(b) prev", B[~(B.be <= B.e)]); show("Y1B 登記版 prev", B[B.be.isna()]); late = B[B.be > B.e]; show("  BTC/ETH 較晚才出訊號", late)
# Y2b
R = []
for ck in range(0, 1440, 30): q = allc([d for d in spy if d >= "2023-06-01"], "prev", ck); q = q[q.date >= "2024-01-01"]; R.append((ck, len(q), q.edge.mean(), (CK.clock == ck).sum(), CK.x[CK.clock == ck].mean()))
R = pd.DataFrame(R, columns=["ck", "n", "edge", "n_t", "x_t"]); o = R[R.ck != 570]; k = R[R.ck == 570].edge.iloc[0]; print(f"Y2b prev：筆數全同 {(R.n==R.n_t).all()}、最大差 {(R.edge-R.x_t).abs().max():.1e}；排第 {(R.edge>=k).sum()}，高 {(k-o.edge.mean())/o.edge.std():.2f} 個標準差")
