"""攻擊 5：順勢突破 IB30。逐年、多空、去掉最好幾筆、開在範圍內的同樣突破、假價位同日對調；X3b、X4 的規則搬到加密貨幣和 NQ，看是市場不同還是規則不同。"""
from rt4 import *
ok = okday(); G = {s: grid(s) for s in ("BTC", "ETH")}; OK = {s: np.isin(G[s].dates, list(ok[s])) for s in G}; out = ["| 切法 | 筆數 | 方向優勢（t） | 淨點（t） | BTC／ETH | 前半／後半 |", "|---|---:|---:|---:|---|---|"]
def tr(**k): return pd.concat([ib_trades(G[s], ok=OK[s], **k) for s in G], ignore_index=True)
def row(n, q): out.append(f"| {n} | {fm(q)} | {q.net.mean():+.1f}（{t(q.net, q.date):.2f}） | {q.x[q.sym == 'BTC'].mean():+.1f}／{q.x[q.sym == 'ETH'].mean():+.1f} | {q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f} |")
T = tr(); row("登記版", T); [row(str(y), T[T.yr == y]) for y in range(2017, 2024)]; row("做多", T[T.d == 1]); row("做空", T[T.d == -1]); s = T.sort_values("x", ascending=False); [row(f"拿掉最好 {k} 筆", s.iloc[k:]) for k in (5, 10, 20, 40)]
one = T.groupby("date").agg(x=("x", "mean"), n=("x", "size")).reset_index(); out.append(f"\n同一天只算一次（平均）{one.x.mean():+.1f}（t {t(one.x, one.date):.2f}、{len(one)} 天）；BTC 和 ETH 的差 {T.x[T.sym=='ETH'].mean()-T.x[T.sym=='BTC'].mean():+.1f}，以日期分組的 t " + (lambda a, b: f"{t(np.r_[a.x/len(a), -b.x/len(b)]*(len(a)+len(b)), np.r_[a.date, b.date]):.2f}")(T[T.sym == "ETH"], T[T.sym == "BTC"]))
U, Dn, A = tr(mode=1), tr(mode=-1), tr(mode=2); I = pd.concat([U, Dn]); out += ["", "## 不要求開在外面", "| 日子 | 筆數 | 方向優勢（t） | 淨點（t） | BTC／ETH | 前半／後半 |", "|---|---:|---:|---:|---|---|"]
row("開在前一天高低之內，往上突破", U); row("開在前一天高低之內，往下突破", Dn); row("開在之內，合併", I); row("所有日子，第一個突破方向", A);
b = I.groupby(["sym", "d"]).x.mean(); T["b"] = [b[s_, d_] for s_, d_ in zip(T.sym, T.d)]; q = T.assign(x=T.x - T.b); out.append(f"\n登記版減「同商品、同方向、開在之內」的平均：{q.x.mean():+.1f}（t {t(q.x, q.date):.2f}）；BTC {q.x[q.sym=='BTC'].mean():+.1f}、ETH {q.x[q.sym=='ETH'].mean():+.1f}")
# 直接差：以日期為群
al = pd.concat([T.assign(g=1), I.assign(g=0)]); na, nb = (al.g == 1).sum(), (al.g == 0).sum(); r = np.where(al.g == 1, (al.x - T.x.mean()) / na, -(al.x - I.x.mean()) / nb); h = pd.Series(r).groupby(al.date.to_numpy()).sum(); out.append(f"把對照的誤差也算進去：差 {T.x.mean()-I.x.mean():+.1f}，t {(T.x.mean()-I.x.mean())/np.sqrt((h**2).sum()):.2f}")
# 跳空大小
gp = {s: np.abs(G[s].gap) for s in G}; A["gap"] = [gp[s_][i] for s_, i in zip(A.sym, A.i)]; A["dirok"] = [np.sign(G[s_].gap[i]) == d_ for s_, i, d_ in zip(A.sym, A.i, A.d)]; Q = A.groupby("sym").gap.transform(lambda v: pd.qcut(v, 5, labels=False)); out += ["", "所有日子，照跳空大小五等分，突破方向和跳空相同："]; out += ["、".join(f"第 {k+1} 組 {(lambda q: f'{q.x.mean():+.1f}（{t(q.x, q.date):.1f}、{len(q)}）')(A[(Q == k) & A.dirok])}" for k in range(5)), "突破方向和跳空相反：" + "、".join(f"第 {k+1} 組 {(lambda q: f'{q.x.mean():+.1f}（{t(q.x, q.date):.1f}、{len(q)}）')(A[(Q == k) & ~A.dirok])}" for k in range(5))]
# X3b、X4 的規則
def hourly(g):                                           # 09:30 起每 60 分一根，共 6.5 根
    k = [range(930 + 60 * a, min(990 + 60 * a, 1320)) for a in range(7)]; import warnings; warnings.simplefilter("ignore"); fo = lambda a: np.array([(lambda v: v[np.isfinite(v)][0] if np.isfinite(v).any() else np.nan)(r) for r in a]); la = lambda a: np.array([(lambda v: v[np.isfinite(v)][-1] if np.isfinite(v).any() else np.nan)(r) for r in a])
    return tuple(np.column_stack(z) for z in ([fo(g.o[:, r]) for r in k], [np.nanmax(g.h[:, r], 1) for r in k], [np.nanmin(g.l[:, r], 1) for r in k], [la(g.c[:, r]) for r in k]))
def x3(g, sel):
    O, H, L, C = hourly(g); a, b, c = [], [], []; w = np.where(g.trad & np.isfinite(g.ph) & sel & np.isfinite(C).all(1))[0]
    for i in w:
        op, ph, pl = O[i, 0], g.ph[i], g.pl[i]
        for sd, z in ((-1, ph), (1, pl)):
            e = -np.inf if sd == -1 else np.inf
            for k in range(5):
                e = max(e, H[i, k]) if sd == -1 else min(e, L[i, k])
                if (e > z and C[i, k] < z) if sd == -1 else (e < z and C[i, k] > z): a.append((g.dates[i], g.sym, sd * (C[i, k + 2] - O[i, k + 1]) / 2.552, sd * (C[i, k + 1] - O[i, k + 1]) / 2.552)); break
        v = 1 if op > ph else -1 if op < pl else 0
        for sd in ((v,) if v else (1, -1)):
            if v and (C[i, 0] - (ph if sd == 1 else pl)) * sd <= 0: continue
            for k in range(1, 4):
                if v and (C[i, k] - (ph if sd == 1 else pl)) * sd <= 0: break
                if (C[i, k] > H[i, 0]) if sd == 1 else (C[i, k] < L[i, 0]): b.append((g.dates[i], g.sym, abs(v), sd, sd * (C[i, 6] - O[i, k + 1]) / 2.552)); break
        ar = 255.2; hi, lo = np.nanmax(H[i]), np.nanmin(L[i]); u = O[i, 0] + .3 * ar; io = pl <= O[i, 0] <= ph
        if hi >= u and (O[i, 0] > ph or io): c.append((g.dates[i], g.sym, int(not io), 1, (C[i, 6] - u) / 2.552))
        u = O[i, 0] - .3 * ar
        if lo <= u and (O[i, 0] < pl or io): c.append((g.dates[i], g.sym, int(not io), -1, (u - C[i, 6]) / 2.552))
    return pd.DataFrame(a, columns="date sym x x1".split()), pd.DataFrame(b, columns="date sym out d x".split()), pd.DataFrame(c, columns="date sym out d x".split())
def diff(q): b = q[q.out == 0].groupby(["sym", "d"]).x.mean(); o = q[q.out == 1]; v = o.x - np.array([b[s, d] for s, d in zip(o.sym, o.d)]); return f"{len(o)} 筆，走勢 {o.x.mean():+.1f}（{t(o.x, o.date):.2f}），減對照 {v.mean():+.1f}（{t(v, o.date):.2f}）"
out += ["", "## X3a、X3b、X4 的規則搬過來（單位 % ADR；1%＝2.55 點）", "| 市場 | X3a 掃過收回，2 小時（t） | 1 小時（t） | X3b 小時線順勢突破 | X4 只做跳高多 | X4 多空 |", "|---|---|---|---|---|---|"]
def nq(s):
    g = D.load(s); g.f = 255.2 / g.adr; k = g.f[:, None]; g.o, g.h, g.l, g.c = g.O * k, g.H * k, g.L * k, g.C * k; import warnings; warnings.simplefilter("ignore"); lv = D.levels(g); g.ph, g.pl = lv[:, 2] * g.f, lv[:, 3] * g.f; g.op = g.o[:, 930]; g.va = (lv[:, 0] * g.f, lv[:, 1] * g.f); g.yr = np.array([int(d[:4]) for d in g.dates]); return g
NQ = {s: nq(s) for s in ("NQ", "ES")}
for nm, gs in (("BTC＋ETH 2017～2023", [(G[s], OK[s]) for s in G]), ("BTC", [(G["BTC"], OK["BTC"])]), ("ETH", [(G["ETH"], OK["ETH"])]), ("NQ 2024～2026-11（六點過去賺錢的那段）", [(NQ["NQ"], NQ["NQ"].dates < "2026-11-12")]), ("ES 同段", [(NQ["ES"], NQ["ES"].dates < "2026-11-12")])):
    a, b, c = (pd.concat(z) for z in zip(*[x3(g, sel) for g, sel in gs])); out.append(f"| {nm} | {a.x.mean():+.1f}（{t(a.x, a.date):.2f}、{len(a)} 筆） | {a.x1.mean():+.1f}（{t(a.x1, a.date):.2f}） | {diff(b)} | {diff(c[c.d == 1])} | {diff(c)} |")
z = T; out += ["", f"IB30 登記版如果改成抱到 15:59、不設停損：{z.close.mean()/2.552:+.1f}% ADR（t {t(z.close, z.date):.2f}）；抱到 12:29：{z.hold.mean()/2.552:+.1f}%（{t(z.hold, z.date):.2f}）；BTC {z.close[z.sym=='BTC'].mean()/2.552:+.1f}%、ETH {z.close[z.sym=='ETH'].mean()/2.552:+.1f}%"]
for s in NQ: g = NQ[s]; q = ib_trades(g, g.va, ok=g.dates < "2026-11-12"); out.append(f"{s} 的 IB30（2024～2026-11，縮放版）：{fm(q)}；抱到 15:59 {q.close.mean()/2.552:+.1f}% ADR（{t(q.close, q.date):.2f}）；開在之內 {(lambda u: fm(u))(pd.concat([ib_trades(g, g.va, 1, g.dates < '2026-11-12'), ib_trades(g, g.va, -1, g.dates < '2026-11-12')]))}")
# 假價位：兩個商品用同一天的
@njit(parallel=True, cache=True)
def plac(P, O, H, L, C, op, D4):
    out = np.zeros((len(P), 2)); n = len(op); memo = np.full((n, 2, 24), np.nan)
    for r in prange(len(P)):
        for i in range(n):
            j = P[r, i]; e, d, sl = ib_ev(O[i], H[i], L[i], C[i], op[i], op[i] + D4[j, 0], op[i] + D4[j, 1], op[i] + D4[j, 2], op[i] + D4[j, 3], 0)
            if e >= 0: out[r, 0] += 1; out[r, 1] += (ib_bt(O[i], H[i], L[i], C[i], e, d, sl) - ib_bt(O[i], H[i], L[i], C[i], e, -d, sl)) / 2
    return out
ds = sorted(ok["BTC"] & ok["ETH"]); N = 1000; Z = {}
for s in G: g = G[s]; w = np.isin(g.dates, ds); a, b = va(g); Z[s] = (g.o[w], g.h[w], g.l[w], g.c[w], g.op[w], np.column_stack([a - g.op, b - g.op, g.ph - g.op, g.pl - g.op])[w], np.nan_to_num(g.gap[w]), g.yr[w])
def perm(v, y, m, seed):
    r = np.random.default_rng(seed); gs = np.zeros(len(v), int)
    for u in set(y): k = y == u; gs[k] = u * 100 + pd.qcut(pd.Series(v[k]).rank(method="first"), m, labels=False).to_numpy()
    P = np.tile(np.arange(len(v)), (N + 1, 1)); ws = [np.where(gs == u)[0] for u in np.unique(gs)]
    for k in range(1, N + 1):
        for q in ws: P[k, q] = r.permutation(q)
    return P
av = (Z["BTC"][6] + Z["ETH"][6]) / 2; y = Z["BTC"][7]; out += ["", "## 假價位（1,000 次，兩個商品用同一天的假價位）", "| 跳空分組 | 真 | 假價位平均（5%～95%） | p | BTC p | ETH p |", "|---:|---:|---|---:|---:|---:|"]
for m in (5, 10, 20): P = perm(av, y, m, m); o = [plac(P, *Z[s][:6]) for s in ("BTC", "ETH")]; pv = lambda q: (lambda v: (v, (1 + (v[1:] >= v[0]).sum()) / (N + 1)))(q[:, 1] / q[:, 0]); v, p = pv(o[0] + o[1]); out.append(f"| {m} | {v[0]:+.1f} | {v[1:].mean():+.1f}（{np.quantile(v[1:], .05):+.1f}～{np.quantile(v[1:], .95):+.1f}） | {p:.3f} | {pv(o[0])[1]:.3f} | {pv(o[1])[1]:.3f} |")
save("out_a5.md", out)
