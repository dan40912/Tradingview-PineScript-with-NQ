"""比對（續）：Y2b 哪些時鐘不同；Y1C、Y1D 改用主程式讀法逐筆對。"""
from z_core import *
import io, contextlib
C5 = f"{W}/cache/coins5"; spy = [d for d in spy_days() if d >= "2023-06-01"]; arr = {s: coin(s) for s in COINS}
CK = pd.concat([pd.read_csv(f"{C5}/clock_{s}.csv").assign(sym=s) for s in COINS]); CK["e"] -= 930
for ck in range(0, 1440, 30):
    R = []
    for s in COINS: m = Mkt(arr[s], spy, clock=ck, va_adr="prev"); t = m.run(True); R.append(t[(np.cumsum(np.isfinite(m.adr)) > 60)[t.i]].assign(sym=s))
    a = pd.concat(R); a = a[a.date >= "2024-01-01"]; m = a.merge(CK[CK.clock == ck], on=["date", "sym"], how="outer", suffixes=("", "_t"), indicator=True); b = m[(m._merge != "both") | ((m.edge - m.x).abs() > 1e-6) | (m.e != m.e_t)]
    if len(b): print(f"{ck//60:02d}:{ck%60:02d} 不同 {len(b)} 筆", b[["date", "sym", "e", "e_t", "edge", "x"]].head(4).to_string(index=False, header=False).replace("\n", " | "))
with contextlib.redirect_stdout(io.StringIO()): sys.argv = ["z3", "10"]; import z3_stocks as Z
# Y1C：格子用前一天的 ADR（所以前一天也要有 ADR）、去掉成交量 0 的 5 分 K
def g5prev(a, days, **kw):
    q = Z.G5(a, days, **kw); n = len(days); pv = kw.get("prev"); s = q.s0
    if pv is None: pv = np.arange(n) - 1
    q.val[:] = np.nan; q.vah[:] = np.nan
    for i in range(n):
        j = pv[i]
        if j >= 0 and np.isfinite(q.adr[j]) and np.isfinite(q.f[i]): q.val[i], q.vah[i] = value_area(q.h, q.l, q.v, s[j], s[j] + 78, 5 / q.f[j])
    q.ok = q.full & np.isfinite(q.val) & np.isfinite(q.f) & np.isfinite(q.op); return q
g = Z.g; Q = g5prev(Z.nq5, list(g.dates), prev=g.prev, full=g.trad); a5 = Q.run(); r = []
for i in np.where(g.trad & (g.prev >= 0) & np.isfinite(g.adr))[0]:
    j = g.prev[i]
    if not np.isfinite(g.adr[j]): continue
    va = value_area(g.H[j], g.L[j], g.V[j], 930, 1320, 5 * g.adr[j] / REFV); r.append((g.dates[i],) + i2(g.O[i], g.H[i], g.L[i], g.C[i], 930, va[0], va[1], REFV / g.adr[i], 1, True))
a1 = pd.DataFrame(r, columns=["date", "e", "d", "p", "q"]); nd = len(a1); a1 = a1[a1.e >= 0]; m = a1.merge(a5, on="date", how="outer", suffixes=("1", "5")); same = (m.e1 == m.e5) & (m.d1 == m.d5); print(f"NQ 5 分 vs 1 分（主程式讀法）：1 分 {len(a1)}、5 分 {len(a5)}、相同 {same.sum()}／{len(m)}＝{same.mean()*100:.1f}%；同天同方向 {(m.d1==m.d5).mean()*100:.1f}%；逐日一致 {100*(1-(~same).sum()/nd):.1f}%；優勢 1 分 {((a1.p-a1.q)/2).mean():+.2f}、5 分 {a5.edge.mean():+.2f}")
T5 = pd.read_csv(f"{W}/cache/y1c.csv"); T5["e"] -= 930; X = []
S, T, a = Z.table("5m", 5, nb_=78); T = np.array(T); k = T <= "2026-12-23"; T = T[k]; a = {c: v[:, k] for c, v in a.items()}; z0 = ~(a["volume"] > 0); a = {c: np.where(z0, np.nan, v) for c, v in a.items()}; full = np.array([d not in Z.HALF for d in T])
for i, s in enumerate(S):
    b = [a[c][i] for c in ("open", "high", "low", "close", "volume")]; h = np.isfinite(b[3]).any(1); X.append(g5prev([q[h] for q in b], list(T[h]), full=full[h]).run().assign(sym=s))
X = pd.concat(X); m = X.merge(T5, on=["date", "sym"], how="outer", suffixes=("", "_t"), indicator=True); b = m[m._merge == "both"]; print(f"Y1C：我 {len(X)}、主 {len(T5)}；都有 {len(b)}，進場方向同 {((b.e==b.e_t)&(b.d==b.d_t)).sum()}，優勢最大差 {(b.edge-b.x).abs().max():.1e}"); print(m[(m._merge != "both") | (m.e != m.e_t)][["date", "sym", "e", "e_t", "d", "d_t", "_merge"]].head(8).to_string(index=False)); show("Y1C 我（主程式讀法）", X)
for hz in (1,):
    U = pd.read_csv(f"{CACHE}/y1c_trades.csv"); show("Y1C 我（原本）", U); show("  去掉第一天", U[U.date > "2026-10-15"])
# Y1D 校正：格子用使用那天的 ADR（主程式這題和我一樣），差別只在 60 天歷史
for s in ("BTC", "ETH"): x = Z.cal[1 if s == "BTC" else 2]; y = x[x.date >= "2017-11-20"]; print("Y1D 校正", s, "全部", len(x), round(x.ret.mean(), 2), "；2017-11-20 起", len(y), round(y.ret.mean(), 2)); 
