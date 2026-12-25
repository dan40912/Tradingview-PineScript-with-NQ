"""Y2a 休市日、Y2b 假開盤（A 資料 10 個幣）。"""
from z_core import *
L = []; spy = spy_days(); us = set(spy); A0, A1 = "2024-01-01", "2026-12-23"
def P(x): print(x, flush=True); L.append(x)
arr = {s: coin(s) for s in COINS}
cal = [d.strftime("%Y-%m-%d") for d in pd.date_range("2023-10-01", A1)]
def lab(x): x = x[(x.date >= A0) & (x.date <= A1)].copy(); x["us"] = x.date.isin(us); return x
def ab(n, X):
    a, b = X[X.us], X[~X.us]; show(f"  {n}｜有開", a); show(f"  {n}｜沒開", b); m, se, t = cdiff(X.edge, X.date, X.us)
    P(f"{n}：有開 {a.edge.mean():+.2f}（{len(a)} 筆 {a.date.nunique()} 天）、沒開 {b.edge.mean():+.2f}（{len(b)} 筆 {b.date.nunique()} 天），差 {m:+.2f} ± {se:.2f}（t {t:.2f}）→ {'成功' if m>0 and t>=2 else '沒成功'}")
X = lab(pd.concat([Mkt(arr[s], cal).run(True).assign(sym=s) for s in COINS])); ab("Y2a 前一個日曆日", X); X.to_csv(f"{CACHE}/y2a_trades.csv", index=False)
wd = pd.to_datetime(X.date).dt.dayofweek; Y = X[X.us | (wd < 5)]; ab("  只看平日的假日 vs 有開", Y); Y = X[X.us | (wd >= 5)]; ab("  只看週末 vs 有開", Y)
Z = X.assign(us=X.us & (X.date != "2026-12-23")); ab("  若把 12-23 誤當休市", Z)
base = lab(pd.concat([Mkt(arr[s], spy).run(True).assign(sym=s) for s in COINS]))
C = pd.concat([base, X[~X.us]]); ab("  有開改用交易日版（Y1A）vs 沒開", C)
R = []; days = [d for d in spy if d >= "2023-10-01"]
for ck in range(0, 1440, 30):
    q = lab(pd.concat([Mkt(arr[s], days, clock=ck).run(True).assign(sym=s) for s in COINS])); m, se, t, n, G = ct(q.edge, q.date); R.append((ck, f"{ck//60:02d}:{ck%60:02d}", n, m, t, q.net.mean()))
R = pd.DataFrame(R, columns=["ck", "clock", "n", "edge", "t", "net"]).sort_values("edge", ascending=False).reset_index(drop=True); R.to_csv(f"{CACHE}/y2b.csv", index=False); k = R.index[R.ck == 570][0]; o = R[R.ck != 570]
z = (R.edge[k] - o.edge.mean()) / o.edge.std(ddof=1); P(f"Y2b：09:30 優勢 {R.edge[k]:+.2f}，排第 {k+1}／48；其他 47 個平均 {o.edge.mean():+.2f}、標準差 {o.edge.std(ddof=1):.2f}，高 {z:.2f} 個標準差 → {'成功' if k<3 and z>=2 else '沒成功'}"); print(R.round(2).to_string())
open(f"{CACHE}/z2.txt", "w").write("\n".join(L))
