"""追原因：Y1C 的半天日（2026-11-27 的 13:00 收盤競價根）與暴衝視窗、Y1D 校正少 1 筆、Y2a 去 2025-11-28。"""
from z_core import *
import io, contextlib, shutil
keep = open(f"{CACHE}/z3.txt").read() if os.path.exists(f"{CACHE}/z3.txt") else None
with contextlib.redirect_stdout(io.StringIO()): sys.argv = ["z3", "10"]; import z3_stocks as Z
if keep: open(f"{CACHE}/z3.txt", "w").write(keep)
raw = pd.read_csv(f"{W}/stocks/5m.csv.gz"); raw = raw[(raw.date <= "2026-12-23") & (raw.volume > 0) & (raw.time < "16:00")]; T5 = pd.read_csv(f"{W}/cache/y1c.csv"); T5["e"] -= 930
@nb.njit(cache=True)
def jump7(c, e):
    k = np.empty(7); m = 0; r = 0.0
    for i in range(max(0, e - 7), e):
        if c[i] == c[i]: k[m] = c[i]; m += 1
    for i in range(m - 1): r = max(r, abs(k[i + 1] - k[i]))
    return r
def run(bug, seven):
    X = []; hv = set()
    for s, d in raw.groupby("sym"):
        ds = np.array(sorted(d.date.unique())); k = (d.time.str[:2].astype(int) * 60 + d.time.str[3:].astype(int) - 570).to_numpy() // 5; i = np.searchsorted(ds, d.date); b = []
        for c in ("open", "high", "low", "close", "volume"): x = np.full((len(ds), 78), np.nan); x[i, k] = d[c]; b.append(x)
        if not bug:
            h = np.isin(ds, list(Z.HALF)); [x.__setitem__((h, 42), np.nan) for x in b]
        full = np.isfinite(b[3])[:, 42:].any(1); hv |= {s} if full[ds == "2026-11-27"].any() else set(); q = Z.G5(b, list(ds), full=full); s0 = q.s0; q.val[:] = np.nan
        for i in range(1, len(ds)):
            if np.isfinite(q.adr[i - 1]) and np.isfinite(q.f[i]): q.val[i], q.vah[i] = value_area(q.h, q.l, q.v, s0[i - 1], s0[i - 1] + 78, 5 / q.f[i - 1])
        q.ok = q.full & np.isfinite(q.val) & np.isfinite(q.op); t = q.run(); 
        if seven: t = t[[jump7(q.c, s0[list(ds).index(a)] + e // 5) * q.f[list(ds).index(a)] < 250 for a, e in zip(t.date, t.e)]]
        X.append(t.assign(sym=s))
    X = pd.concat(X); m = X.merge(T5, on=["date", "sym"], how="outer", suffixes=("", "_t"), indicator=True); b = m[m._merge == "both"]; print(f"Y1C 半天日{'當整天' if bug else '不算'}、暴衝 {'7' if seven else '6'} 根：{len(X)} 筆（主 {len(T5)}），都有 {len(b)}，最大差 {(b.edge-b.x).abs().max():.1e}，不同 {(m._merge!='both').sum()}；被當整天的檔數 {len(hv)}"); Y = X[X.date != "2026-11-27"]; show("   去 11-27", Y); return X
for bug in (True, False):
    for sv in (True, False): run(bug, sv)
g = Z.g; h = Z.hour(Z.h1)
for nm, fu in (("半天日不算進振幅（我）", g.last > 209), ("半天日算進振幅（主程式）", np.isfinite(h[3][:, 3:]).any(1))):
    x = Z.rough(*h, g.dates, fu, g.prev, tradable=g.trad); x = x[x.date <= "2026-11-11"]; print("Y1D 校正 NQ", nm, len(x), round(x.ret.mean(), 2), "t", round(ct(x.ret, x.date)[2], 2))
y = pd.read_csv(f"{C}/cal.csv") if os.path.exists(f"{(C:=f'{W}/cache/coins5')}/cal.csv") else pd.concat([pd.read_csv(f"{C}/cal_{s}.csv") for s in COINS]); y = y[y.rule == "I2"]; us = set(spy_days()); y["us"] = y.date.isin(us)
for nm, q in (("主程式全部", y), ("去 2025-11-28", y[y.date != "2025-11-28"]), ("去 12-23", y[y.date != "2026-12-23"])): m, se, t = cdiff(q.x, q.date, q.us); print(f"Y2a {nm} 差 {m:+.2f}（t {t:.3f}）")
