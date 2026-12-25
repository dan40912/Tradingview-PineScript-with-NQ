"""攻擊 4：順勢突破 IB30。拆成「大跳空」「開盤 30 分鐘突破」「價值區」三塊，看哪一塊有用；2026 是不是少數日子；假價位逐年。用法：b6_ib30.py run 幣（或 NQ）｜sum"""
from rt5 import *
N = 200
@njit(cache=True, parallel=True)
def pib(O, H, L, C, op, ov, oh, oph, opl, P):
    m, n = P.shape; X = np.full((m, n), np.nan, np.float32); Q = np.full((m, n), np.nan, np.float32)
    for a in prange(m):
        for i in range(n):
            j = P[a, i]
            if j < 0 or not (np.isfinite(op[i]) and np.isfinite(ov[j]) and np.isfinite(oph[j])): continue
            e, d, sl = R4.ib_ev(O[i], H[i], L[i], C[i], op[i], op[i] + ov[j], op[i] + oh[j], op[i] + oph[j], op[i] + opl[j], 0, 30)
            if e < 0: continue
            p = R4.ib_bt(O[i], H[i], L[i], C[i], e, d, sl); X[a, i] = (p - R4.ib_bt(O[i], H[i], L[i], C[i], e, -d, sl)) / 2; Q[a, i] = p - 2.4
    return X, Q
def brk(o, h, l, c):
    """開盤 30 分鐘區間後，第一個 5 分 K 收在區間外的方向（不看價位、不看跳空）。"""
    return R4.ib_ev(o, h, l, c, 0., 0., 0., 0., 0., 2, 30)
if sys.argv[1] == "run":
    s = sys.argv[2]
    if s == "NQ": q = D.load("NQ"); g = mk("NQ", q.dates, q.O, q.H, q.L, q.C, q.V); g.prev = q.prev.copy(); base = q.trad & np.isfinite(q.adr) & (q.prev >= 0) & np.isin(q.seg, ["S1", "S2", "S3"]); g.pc = np.where(q.prev >= 0, g.pc, np.nan); era = np.where(base, "NQ", "")
    else: g = grid(s, "2017-08-17", "2026-12-23"); z = np.load(f"{R5}/day_{s}.npz"); era = z["era"]; base = g.trad & (era != "") & np.isfinite(z["val"])
    R = []
    for i in np.where(base & np.isfinite(g.gap))[0]:
        a = (g.o[i], g.h[i], g.l[i], g.c[i]); gp = g.gap[i]; dg = 1 if gp > 0 else -1
        def add(k, e, d, sl):
            if e < 0 or not np.isfinite(g.o[i, e]): return
            p, m = R4.ib_bt(*a, e, d, sl), R4.ib_bt(*a, e, -d, sl); lc = g.c[i, e:1110]; lc = lc[np.isfinite(lc)]; R.append((g.dates[i], s, era[i], k, e, d, gp, (p - m) / 2, p - 2.4, d * (lc[-1] - g.o[i, e]) if len(lc) else 0.))
        for k, e in (("09:35", 935), ("10:05", 965), ("10:30", 990), ("11:00", 1020)): add("跳空 " + k, D._next(g.o[i], e, e + 5), dg, 60.)
        e, d, sl = brk(*a); add("突破", e, d, sl)
        if np.isfinite(g.o[i, 965]): m = g.o[i, 965] - g.op[i]; add("前35分", 965, 1 if m > 0 else -1, 60.)
    R = pd.DataFrame(R, columns="date sym era k e d gap x net hold".split()); R.to_csv(f"{R5}/ibs_{s}.csv", index=False)
    if s != "NQ": P = np.load(f"{R5}/perm.npz")["P"][:N + 1].astype(np.int64); op = np.where(base, g.op, np.nan); X, Q = pib(g.o, g.h, g.l, g.c, op, np.where(base, z["val"] - g.op, np.nan), z["vah"] - g.op, z["ph"] - g.op, z["pl"] - g.op, P); np.savez(f"{R5}/ibnull_{s}.npz", X=X, Q=Q, dates=g.dates, era=era)
    print(s, len(R), flush=True); sys.exit()
B = load("IB30"); S = pd.concat([pd.read_csv(f"{R5}/ibs_{s}.csv") for s in COINS]); NQ = pd.read_csv(f"{R5}/ibs_NQ.csv"); f1 = lambda q, c="x": f"{q[c].mean():+.1f}（{D.tday(q[c].to_numpy(), q.date.to_numpy()):.2f}）" if len(q) > 5 else "—"; o = []
Z = [np.load(f"{R5}/ibnull_{s}.npz") for s in COINS]; XX = np.stack([z["X"] for z in Z]); EE = np.stack([z["era"] for z in Z]); ds = Z[0]["dates"]
def nul(m): w = np.where(m[:, None, :], XX, np.nan); v = np.nanmean(w, (0, 2)); return f"{v[1:].mean():+.1f}（{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f}）、{(1+(v[1:]>=v[0]).sum())/len(v):.3f}"
yr = np.array([d[:4] for d in ds]); o += ["## 登記版 IB30，全部加密資料", "| 資料 | 筆數（日期數）、方向（t） | 淨點（t） | 扣同時間同方向走勢（t） | 假價位平均（5%～95%）、p |", "|---|---:|---:|---:|---|"]
A = lambda e: np.isin(EE, e); T3 = lambda c: np.broadcast_to(c, EE.shape)
for lab, m, w in (("第 4 輪 BTC、ETH", B.era == "R4", A(["R4"])), ("8 小幣 ～2023", B.era == "Y1B", A(["Y1B"])), ("Y1A 10 幣 2024～", B.era == "Y1A", A(["Y1A"])), ("　2024", (B.era == "Y1A") & (B.yr == 2024), A(["Y1A"]) & (yr == "2024")), ("　2025", (B.era == "Y1A") & (B.yr == 2025), A(["Y1A"]) & (yr == "2025")), ("　2026", (B.era == "Y1A") & (B.yr == 2026), A(["Y1A"]) & (yr == "2026")), ("**全部**", B.era != "", EE != "")): q = B[m]; o.append(f"| {lab} | {fm(q)} | {f1(q,'net')} | {f1(q,'ex')} | {nul(w)} |")
q = B; o.append(f"\n全部合併、以月份分群 t {D.tday(q.x.to_numpy(), q.date.str[:7].to_numpy()):.2f}；做空 {f1(q[q.d==-1])}、做多 {f1(q[q.d==1])}")
o += ["", "## 每天只算一次（事後家數平均會偷看，改用最早進場的那幾筆）"] + [f"- {lab}：最早進場的平均 {f1(w)}、淨 {f1(w,'net')}" for lab, m in (("Y1A", B.era == "Y1A"), ("全部", B.era != "")) for u in [B[m]] for w in [u[u.e == u.groupby("date").e.transform("min")].groupby("date")[["x", "net"]].mean().reset_index()]]
def rows(S, eras, tag):
    r = []; q = S[S.era.isin(eras)]; b = q[q.k == "突破"]; ag = b.d == np.sign(b.gap); G = b.gap.abs()
    L = [("只看突破：IB 第一個突破方向，不管跳空", b)] + [(f"突破＋跳空同方向，|跳空| ≥ {x} 點（{x/255:.2f} ADR）", b[ag & (G >= x)]) for x in (0, 64, 128, 191, 255)] + [("突破和跳空反方向，|跳空| ≥ 128", b[~ag & (G >= 128)]), ("突破，|跳空| < 64", b[G < 64])]
    for t in ("09:35", "10:05", "10:30", "11:00"): u = q[q.k == "跳空 " + t]; L += [(f"**最簡單**：{t} 直接順跳空做，|跳空| ≥ {x}", u[u.gap.abs() >= x]) for x in ((128, 255) if t != "10:05" else (0, 64, 128, 191, 255))]
    u = q[q.k == "前35分"]; sg = u.d == np.sign(u.gap); L += [("10:05 順前 35 分鐘方向，不管跳空", u), ("10:05 順前 35 分鐘方向，且和跳空同方向、|跳空| ≥ 128", u[sg & (u.gap.abs() >= 128)])]
    return [(l, v) for l, v in L]
o += ["", "## 拆開看：價值區和 IB 都不用，剩多少（停損 60 點、2 倍停利、賺 1 倍移保本；突破用原本 IB 停損）", "| 做法 | 2017～2023 全部幣 | 2024～2026 10 幣 | 淨點（t） | 合併（t） | NQ 2024～2026-11（看過） |", "|---|---:|---:|---:|---:|---:|"]
a, b, c, n = rows(S, ["R4", "Y1B"], ""), rows(S, ["Y1A"], ""), rows(S, ["R4", "Y1B", "Y1A"], ""), rows(NQ, ["NQ"], "")
for (l, u), (_, v), (_, w), (_, k) in zip(a, b, c, n): o.append(f"| {l} | {fm(u)} | {fm(v)} | {f1(v,'net')} | {f1(w)} | {fm(k)} |".replace("） | +", "）、+").replace("） | -", "）、-") if False else f"| {l} | {len(u)} 筆 {f1(u)} | {len(v)} 筆 {f1(v)} | {f1(v,'net')} | {f1(w)} | {len(k)} 筆 {f1(k)} |")
q = B[(B.era == "Y1A") & (B.yr == 2026)]; dd = q.groupby("date").agg(s=("x", "sum"), n=("x", "size")).sort_values("s", ascending=False); o += ["", f"## 2026（{len(q)} 筆、{len(dd)} 天）", "拿掉最好 k 天：" + "、".join(f"{k} 天 {f1(q[~q.date.isin(dd.index[:k])])}" for k in (3, 5, 10, 20)) + f"；最好 10 天佔全部點數 {100*dd.s.head(10).sum()/dd.s.sum():.0f}%；賺的天數 {(dd.s>0).mean()*100:.0f}%", "對照：2017～2025 拿掉最好 " + "、".join(f"{k} 天 {f1(w[~w.date.isin(e.index[:k])])}" for w in [B[B.yr < 2026]] for e in [w.groupby('date').x.sum().sort_values(ascending=False)] for k in (0, 10, 50)), "逐月：" + "、".join(f"{m[5:]} 月 {w.x.mean():+.0f}（{len(w)}）" for m, w in q.groupby(q.date.str[:7]))]
u, v = B[(B.era == "Y1A") & (B.yr == 2026)], B[(B.era == "Y1A") & (B.yr < 2026)]; d, t = dif(u, v); o.append(f"2026 減 2024～2025：{d:+.1f}（t {t:.2f}）；2026 減 2017～2025 全部：{dif(u, B[B.yr<2026])[0]:+.1f}（t {dif(u, B[B.yr<2026])[1]:.2f}）")
q = B[B.era == "Y1A"].reset_index(drop=True); q["b0"] = q.groupby(["date", "d"]).e.rank(method="max"); o.append("Y1A 依進場當下同方向家數：" + "、".join(f"{l} {fm(w)}".replace(" | ", " ") for l, w in (("1～3 家", q[q.b0 <= 3]), ("4～6 家", q[(q.b0 > 3) & (q.b0 <= 6)]), ("7 家以上", q[q.b0 > 6]))))
out("out_b6.md", o)
