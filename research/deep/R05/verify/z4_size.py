"""Y3 口數：甲（4÷倍數）乙（4）丙（3）丁（2）戊（4÷倍數且 55／145 也乘倍數）。真實日順序 20 天一塊重抽、滿 250 筆、所有規則同一串亂數。"""
from z_core import *
sys.path.insert(0, os.path.join(DEEP, "lib")); import deep as D
RUN = int(sys.argv[1]) if len(sys.argv) > 1 else 20000; L = []
def P(x): print(x, flush=True); L.append(x)
g = D.load("NQ"); mult = np.clip(g.adr / REFV, 1, 3)
@nb.njit(cache=True)
def path(o, h, l, c, e, end, d, tp, sl):
    """點數（未扣成本）、最大浮盈、最大浮虧（都不超過止盈止損）、最大浮虧是不是先於最大浮盈。"""
    p = o[e]; x = p; mf = 0.0; ma = 0.0; tf = e; ta = e
    for i in range(e, end + 1):
        if c[i] != c[i]: continue
        up = h[i] - p; dn = p - l[i]; adv = dn if d > 0 else up; fav = up if d > 0 else dn
        if adv >= sl: return -sl, mf, sl, tf, i
        if adv > ma: ma = adv; ta = i
        if fav >= tp: return tp, tp, ma, i, ta
        if fav > mf: mf = fav; tf = i
        x = c[i]
    return d * (x - p), mf, ma, tf, ta
def build(rows):
    """rows：(日序, slot, 方向, 最晚 slot)。回傳每筆 [一般 pts,mf,ma,虧先] 與 [放大版]、倍數。"""
    Z = np.empty((len(rows), 9))
    for q, (i, s, d, end) in enumerate(rows):
        m = mult[i]; a = path(g.O[i], g.H[i], g.L[i], g.C[i], s, end, d, 55., 145.); b = path(g.O[i], g.H[i], g.L[i], g.C[i], s, end, d, 55. * m, 145. * m)
        Z[q] = [a[0] - COST, a[1], a[2], a[4] <= a[3], b[0] - COST, b[1], b[2], b[4] <= b[3], m]
    return Z
S13 = np.isin(g.seg, ["S1", "S2", "S3"]) & g.trad & np.isfinite(g.adr) & (g.prev >= 0); D13 = np.where(S13)[0]
ev = pd.read_csv(os.path.join(DEEP, "R01", "events.csv.gz")); e3 = ev[ev.seg.isin(["S1", "S2", "S3"])].copy(); di = {d: i for i, d in enumerate(g.dates)}; e3["g"] = e3.date.map(di); P(f"六點 S1～S3 {len(e3)} 筆，其中沒有前 10 天振幅的 {(~np.isfinite(g.adr[e3.g])).sum()} 筆（倍數當 1）")
mult = np.where(np.isfinite(mult), mult, 1.0); e3 = e3.sort_values(["g", "slot"]); Z6 = build([(r.g, r.slot, r.dir, 539 if r.kind.startswith("亞洲") else 1109) for r in e3.itertuples()]); assert np.abs(Z6[:, 0] + COST - e3.pts.to_numpy()).max() < 1e-9
all13 = np.where(np.isin(g.seg, ["S1", "S2", "S3"]) & g.trad)[0]; pos = {d: k for k, d in enumerate(all13)}; day6 = e3.g.map(pos).to_numpy(); st6 = np.searchsorted(day6, np.arange(len(all13) + 1))      # 每個交易日的起迄筆
rows = []; stE = [0]
for i in D13:
    for m in (945, 975, 1005, 1035):
        for d in (1, -1):
            if np.isfinite(g.O[i, m]): rows.append((i, m, d, 1109))
    stE.append(len(rows))
ZE = build(rows); stE = np.array(stE)
P(f"每天都做：{len(ZE)} 筆 {len(D13)} 天，淨 {ZE[:,0].mean():+.2f}；六點淨 {Z6[:,0].mean():+.2f}（{len(Z6)} 筆 {len(set(day6))} 天有單／{len(all13)} 天）；倍數：平均 {mult[D13].mean():.2f}，>1 的 {(mult[D13]>1).mean()*100:.0f}%；甲不縮時平均口數（六點）{np.floor(4/Z6[:,8]+.5).mean():.2f}、（每天）{np.floor(4/ZE[:,8]+.5).mean():.2f}")
@nb.njit(cache=True)
def seqs(seed, R, st, nday, one, N=250, B=20):
    """每次模擬 250 筆的筆號與天號。one＝每天隨機挑一筆。"""
    np.random.seed(seed); T = np.empty((R, N), np.int32); Dn = np.empty((R, N), np.int32)
    for r in range(R):
        k = 0; dn = 0
        while k < N:
            b = np.random.randint(0, nday - B + 1)
            for j in range(b, b + B):
                a, z = st[j], st[j + 1]; dn += 1
                if z == a: continue
                if one: a = np.random.randint(a, z); z = a + 1
                for t in range(a, z):
                    if k < N: T[r, k] = t; Dn[r, k] = dn; k += 1
    return T, Dn
@nb.njit(parallel=True, cache=True)
def sim(T, Dn, x, f, a, first, m, base, div, order):
    """order：0 先浮虧後浮盈、1 先浮盈後浮虧、2 照實際先後。回傳 過關、真出局、實質出局、最後損益、平均口數、筆數。"""
    R, N = T.shape; out = np.zeros((R, 6))
    for r in nb.prange(R):
        eq = 0.0; pk = 0.0; day = 0.0; cur = -1; deep = 0; st = 0; qs = 0.0; nt = 0
        for k in range(N):
            t = T[r, k]
            if Dn[r, k] != cur: cur = Dn[r, k]; day = 0.0
            if day <= -3000: continue
            u = (pk - eq) / 6000; cut = .25 if u > 2 / 3 else (.5 if u > 1 / 3 else 1.0); q = max(1.0, np.floor(base / (m[t] if div else 1.0) * cut + .5)); v = 2 * q; qs += q; nt += 1
            lossfirst = order == 0 or (order == 2 and first[t] > 0)
            if not lossfirst: pk = max(pk, eq + f[t] * v)
            dd = pk - (eq - a[t] * v)
            if dd >= 5000: deep = 1
            if dd >= 6000: st = -1; eq = pk - 6000; break
            pk = max(pk, eq + f[t] * v); eq += x[t] * v; day += x[t] * v; dd = pk - eq
            if dd >= 5000: deep = 1
            if dd >= 6000: st = -1; eq = pk - 6000; break
            if eq >= 9000: st = 1; break
        out[r, 0] = 1.0 if st == 1 else 0.0; out[r, 1] = 1.0 if st == -1 else 0.0; out[r, 2] = deep; out[r, 3] = eq; out[r, 4] = qs / max(nt, 1); out[r, 5] = nt
    return out
RULE = [("甲 4÷倍數", 4, 1, 0), ("乙 4 口", 4, 0, 0), ("丙 3 口", 3, 0, 0), ("丁 2 口", 2, 0, 0), ("戊 4÷倍數、55／145×倍數", 4, 1, 1)]
def world(Z, big, mu, mode):
    x = Z[:, 4 * big].copy(); m = Z[:, 8]
    x += (mu - x.mean()) if not (mode and big) else m * ((mu - (x / m).mean()))      # mode=1：戊的優勢也跟著倍數放大（每筆 ÷ 倍數後的平均＝mu）
    return x, np.maximum(Z[:, 4 * big + 1], x), np.maximum(Z[:, 4 * big + 2], -x), Z[:, 4 * big + 3], m
def run(tag, Z, st, nday, one, order=2, mode=0, seed=5, R=RUN, quiet=False):
    T, Dn = seqs(seed, R, st, nday, one); res = {}
    for n, b, dv, big in RULE:
        for mu in (-2.4, 2., 4., 7.): res[n, mu] = sim(T, Dn, *world(Z, big, mu, mode), b, dv, order)
    if not quiet:
        P(f"\n{tag}（{R} 次；過關％／真出局％／實質出局％／平均最後損益；口數）"); P("| 規則 | −2.4 | +2 | +4 | +7 | 平均口數（+4） |")
        for n, *_ in RULE: P(f"| {n} | " + " | ".join("{:.1f}／{:.1f}／{:.1f}／{:+,.0f}".format(*(res[n, mu][:, :4].mean(0) * [100, 100, 100, 1])) for mu in (-2.4, 2., 4., 7.)) + f" | {res[n,4.][:,4].mean():.2f} |")
    J = {}
    for n, *_ in RULE[1:]:
        dl = lambda mu, k: (lambda z: (z.mean() * (100 if k < 3 else 1), z.std() / R**.5 * (100 if k < 3 else 1)))(res[n, mu][:, k] - res[RULE[0][0], mu][:, k])
        a, b, c, d, e = dl(4., 0), dl(7., 0), dl(-2.4, 1), dl(-2.4, 2), dl(-2.4, 3); t = [a[0] >= 3, b[0] >= -2, c[0] <= 3, d[0] <= 3, e[0] >= -100]; J[n] = all(t)
        if not quiet: P(f"  {n} − 甲：+4 過關 {a[0]:+.1f}±{a[1]:.1f}、+7 過關 {b[0]:+.1f}、−2.4 真出局 {c[0]:+.1f}、實質出局 {d[0]:+.1f}、最後損益 {e[0]:+.0f}±{e[1]:.0f} → " + "".join("○" if z else "✗" for z in t) + (" 全過" if all(t) else ""))
    return J, res
A = (Z6, st6, len(all13), False); B = (ZE, stE, len(D13), True); ja, ra = run("六點真實日順序", *A); jb, rb = run("每天隨機一筆", *B)
P("\n建議更換（兩組都要過）：" + ("、".join(n for n in ja if ja[n] and jb[n]) or "沒有"))
for nm, kw in (("先浮虧後浮盈", dict(order=0)), ("先浮盈後浮虧", dict(order=1)), ("戊的優勢也乘倍數", dict(mode=1)), ("換亂數", dict(seed=99))):
    x, r1 = run(nm + "｜六點", *A, quiet=True, **kw); y, r2 = run(nm + "｜每天", *B, quiet=True, **kw); k = RULE[0][0]
    P(f"[換做法] {nm}：六點過 {[n[:1] for n in x if x[n]]}、每天過 {[n[:1] for n in y if y[n]]}；+4 過關（六點）" + "、".join(f"{n[0]} {r1[n,4.][:,0].mean()*100:.1f}" for n, *_ in RULE) + "；（每天）" + "、".join(f"{n[0]} {r2[n,4.][:,0].mean()*100:.1f}" for n, *_ in RULE))
open(f"{CACHE}/z4.txt", "w").write("\n".join(L))
