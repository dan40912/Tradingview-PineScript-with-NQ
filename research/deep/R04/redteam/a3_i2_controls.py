"""攻擊 3：I2 v1 是不是只是一般的「開太遠會走回來」。對照組、共同對調的假價位、移動價值區邊界。"""
from rt4 import *
ok = okday(); G = {s: grid(s) for s in ("BTC", "ETH")}; ds = sorted(ok["BTC"] & ok["ETH"]); K = np.arange(4, 120, 5); rng = np.random.default_rng(7)
@njit(parallel=True, cache=True)
def pre(O, H, L, C):
    """每天、每個 5 分收盤之後進場做多的方向優勢（做空＝負的），以及進場 slot。"""
    n = len(O); X = np.full((n, 24), np.nan); E = np.full((n, 24), -1)
    for i in prange(n):
        for k in range(24):
            e = D._next(O[i], 935 + 5 * k, 995 + 5 * k)
            if e < 0 or D.shock(C[i], e) >= 250: continue
            X[i, k] = edge(O[i], H[i], L[i], C[i], e, 1)[0]; E[i, k] = e
    return X, E
@njit(cache=True)
def trig(c, op, lo, hi):
    """回傳 (第幾根, 方向)；lo／hi 是價值區上下緣。c＝24 根 5 分收盤。"""
    d = -1 if op > hi else (1 if op < lo else 0)
    if d == 0: return -1, 0
    k = 0
    for q in range(24):
        k = k + 1 if (np.isfinite(c[q]) and lo <= c[q] <= hi) else 0
        if k >= 2: return (-1, 0) if 28 <= 5 * q + 5 <= 32 else (q, d)
    return -1, 0
@njit(parallel=True, cache=True)
def plac(P, c, op, lo, hi, X):
    out = np.zeros((len(P), 2))
    for r in prange(len(P)):
        for i in range(len(op)):
            j = P[r, i]; q, d = trig(c[i], op[i], op[i] + lo[j], op[i] + hi[j])
            if q >= 0 and np.isfinite(X[i, q]): out[r, 0] += 1; out[r, 1] += d * X[i, q]
    return out
Z = {}
for s in G:
    g = G[s]; w = np.where(np.isin(g.dates, ds))[0]; X, E = pre(g.o, g.h, g.l, g.c); a, b = va(g); Z[s] = dict(g=g, w=w, X=X[w], E=E[w], c=g.c[w][:, 930 + K], op=g.op[w], lo=(a - g.op)[w], hi=(b - g.op)[w], gap=np.nan_to_num(g.gap[w]), yr=g.yr[w], date=g.dates[w], o=g.o[w])
    z = Z[s]; q = [trig(z["c"][i], z["op"][i], z["op"][i] + z["lo"][i], z["op"][i] + z["hi"][i]) for i in range(len(w))]; z["q"] = np.array([x[0] for x in q]); z["d"] = np.array([x[1] for x in q]); z["side"] = np.where(z["lo"] > 0, 1, np.where(z["hi"] < 0, -1, 0))
def T(sel):                                      # sel(z) → (第幾根, 方向) 每天；-1 表示不做
    r = []
    for s, z in Z.items(): q, d = sel(z); k = (q >= 0) & (d != 0); x = np.where(k, z["X"][np.arange(len(q)), np.maximum(q, 0)] * d, np.nan); k &= np.isfinite(x); r.append(pd.DataFrame({"date": z["date"][k], "x": x[k], "yr": z["yr"][k]}))
    return pd.concat(r)
base = T(lambda z: (z["q"], z["d"])); QS = np.concatenate([z["q"][(z["q"] >= 0)] for z in Z.values()]); out = [f"兩個商品共同可考 {len(ds)} 天；登記版 {fm(base)}", "", "## 對照組（同一套 55／145）", "| 做法 | 筆數 | 方向優勢（t） | 前半／後半 |", "|---|---:|---:|---|"]
def row(n, q): out.append(f"| {n} | {fm(q)} | {q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f} |")
row("I2 v1", base); NR = 40
def rep(f): return pd.concat([T(f) for _ in range(NR)])
def rnd(z, m): return np.where(m, rng.choice(QS, len(m)), -1)
def rowr(n, f): q = rep(f); se = T(f); out.append(f"| {n} | {len(q)//NR} | {q.x.mean():+.1f}（{t(q.x, q.date):.2f}） | {q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f} |")
rowr("開在價值區外、隨機時間（I2 的時間分布）朝價值區做", lambda z: (rnd(z, z["side"] != 0), z["side"]))
row("開在價值區外，09:35 就朝價值區做", T(lambda z: (np.where(z["side"] != 0, 0, -1), z["side"])))
rowr("所有日子，和跳空反著做，隨機時間", lambda z: (rnd(z, np.ones(len(z["q"]), bool)), -np.sign(z["gap"]))); rowr("跳空最大的三分之一，反著做", lambda z: (rnd(z, np.abs(z["gap"]) > np.quantile(np.abs(z["gap"]), 2 / 3)), -np.sign(z["gap"])))
def pr(z): g = z["g"]; p = g.prev[z["w"]]; return np.where(p >= 0, np.sign(g.C[p, 930 + g.last[p]] - g.O[p, 930]), 0)
rowr("所有日子，和前一天日盤漲跌反著做", lambda z: (rnd(z, np.ones(len(z["q"]), bool)), -np.nan_to_num(pr(z)))); rowr("開在價值區外，和前一天日盤漲跌反著做", lambda z: (rnd(z, z["side"] != 0), -np.nan_to_num(pr(z))))
# 同一分鐘、同方向、同年隨機日
def samemin(cond=None):
    r = []
    for s, z in Z.items():
        for i in np.where(z["q"] >= 0)[0]:
            c = np.where((z["yr"] == z["yr"][i]) & (np.arange(len(z["q"])) != i) & np.isfinite(z["X"][:, z["q"][i]]))[0]
            if cond is not None: c = c[cond(z, i, c)]
            if len(c): r.append((z["date"][i], z["yr"][i], (z["d"][i] * z["X"][c, z["q"][i]]).mean(), len(c)))
    q = pd.DataFrame(r, columns="date yr x n".split()); return q
def mv(z, i, c): k = z["q"][i]; return (z["c"][c, k] - z["op"][c]) * z["d"][i], (z["c"][i, k] - z["op"][i]) * z["d"][i]
c1 = samemin(); c2 = samemin(lambda z, i, c: np.abs(mv(z, i, c)[0] - mv(z, i, c)[1]) <= 15); c3 = samemin(lambda z, i, c: (np.abs(mv(z, i, c)[0] - mv(z, i, c)[1]) <= 25) & (np.sign(z["gap"][c]) == -z["d"][i])); c4 = samemin(lambda z, i, c: (np.abs(mv(z, i, c)[0] - mv(z, i, c)[1]) <= 25) & (np.sign(z["gap"][c]) == -z["d"][i]) & ((z["q"][c] < 0) | (z["q"][c] > z["q"][i])))
for n, q in (("同一分鐘、同方向、同年其他日", c1), ("再加：開盤到現在已經往同方向走差不多遠（±15 點）", c2), ("再加：跳空方向相同（±25 點）", c3), ("同上，而且到那一分鐘為止 I2 還沒觸發", c4)): out.append(f"| {n}（每筆平均 {q.n.mean():.0f} 個對照日） | {len(q)} | {q.x.mean():+.1f} | {q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f} |")
b2 = pd.concat([pd.DataFrame({"date": z["date"][z["q"] >= 0], "s": s, "x": (z["X"][np.arange(len(z["q"])), z["q"]] * z["d"])[z["q"] >= 0]}) for s, z in Z.items()])
# 假價位：分組粗細、兩個商品共用同一個對調
out += ["", "## 假價位重做（2,000 次）", "| 對調方式 | 真 | 假價位平均（5%～95%） | p |", "|---|---:|---|---:|"]; N = 2000
def groups(z, m, v): g = np.zeros(len(v), int); [g.__setitem__(np.where(z["yr"] == y)[0], y * 100 + pd.qcut(pd.Series(v[z["yr"] == y]).rank(method="first"), m, labels=False).to_numpy()) for y in set(z["yr"])]; return g
def perm(gs, seed): r = np.random.default_rng(seed); P = np.tile(np.arange(len(gs)), (N + 1, 1)); W_ = [np.where(gs == u)[0] for u in np.unique(gs)]; [P[k].__setitem__(w, r.permutation(w)) for k in range(1, N + 1) for w in W_]; return P
B, Et = Z["BTC"], Z["ETH"]; avg = (B["gap"] + Et["gap"]) / 2; run = lambda PB, PE: sum(plac(P, z["c"], z["op"], z["lo"], z["hi"], z["X"]) for P, z in ((PB, B), (PE, Et)))
for n, PP in (("各自對調、跳空 5 組（登記版）", lambda: (perm(groups(B, 5, B["gap"]), 1), perm(groups(Et, 5, Et["gap"]), 2))), ("**兩個商品用同一天的假價位**、平均跳空 5 組", lambda: (lambda p: (p, p))(perm(groups(B, 5, avg), 3))), ("同一天的假價位、平均跳空 10 組", lambda: (lambda p: (p, p))(perm(groups(B, 10, avg), 4))), ("同一天的假價位、平均跳空 20 組", lambda: (lambda p: (p, p))(perm(groups(B, 20, avg), 5))), ("各自對調、跳空 10 組", lambda: (perm(groups(B, 10, B["gap"]), 6), perm(groups(Et, 10, Et["gap"]), 7))), ("各自對調、跳空 20 組", lambda: (perm(groups(B, 20, B["gap"]), 8), perm(groups(Et, 20, Et["gap"]), 9)))):
    o = run(*PP()); v = o[:, 1] / o[:, 0]; out.append(f"| {n} | {v[0]:+.1f} | {v[1:].mean():+.1f}（{np.quantile(v[1:], .05):+.1f}～{np.quantile(v[1:], .95):+.1f}） | {(1 + (v[1:] >= v[0]).sum()) / (N + 1):.3f} |")
for h, nm in ((B["yr"] <= 2020, "2017～2020"), (B["yr"] > 2020, "2021～2023")):
    p = perm(groups(B, 5, avg), 3)[:, h]; pos = np.where(h)[0]; mp = -np.ones(len(h), int); mp[pos] = np.arange(len(pos)); p = mp[p]; o = sum(plac(p, z["c"][h], z["op"][h], z["lo"][h], z["hi"][h], z["X"][h]) for z in (B, Et)); v = o[:, 1] / o[:, 0]; out.append(f"| 同一天的假價位、5 組，只看 {nm} | {v[0]:+.1f} | {v[1:].mean():+.1f}（{np.quantile(v[1:], .05):+.1f}～{np.quantile(v[1:], .95):+.1f}） | {(1 + (v[1:] >= v[0]).sum()) / (N + 1):.3f} |")
# 移動邊界
out += ["", "## 把價值區邊界整條往外（＋）或往內（−）移，其他不變", "| 移動（點，ADR＝255） | 筆數 | 方向優勢（t） | 前半／後半 |", "|---:|---:|---:|---|"]
def sh(z, u, mode):
    lo, hi = (z["lo"] - u, z["hi"] + u) if mode == 0 else (z["lo"] + u, z["hi"] + u); q = [trig(z["c"][i], z["op"][i], z["op"][i] + lo[i], z["op"][i] + hi[i]) if hi[i] > lo[i] else (-1, 0) for i in range(len(lo))]; return np.array([x[0] for x in q]), np.array([x[1] for x in q])
for u in (-60, -40, -20, -10, 0, 10, 20, 40, 60, 80): row(f"{u:+d}", T(lambda z: sh(z, u, 0)))
out += ["", "整個價值區往上（＋）或往下（−）平移："]; out += ["、".join(f"{u:+d} 點 → {(lambda q: f'{q.x.mean():+.1f}（{t(q.x, q.date):.1f}）')(T(lambda z: sh(z, u, 1)))}" for u in (-80, -40, -20, 20, 40, 80))]
# 把價值區換成一個中心：只要「開盤離前一天收盤 X 以上，回到一半」
out += ["", "## 不用價值區：開盤離前一天收盤超過 X 點，收回跳空的一部分（連兩根）就朝昨收做", "| X | 收回比例 | 筆數 | 方向優勢（t） | 前半／後半 |", "|---:|---:|---:|---:|---|"]
def nova(z, X0, fr):
    q = np.full(len(z["gap"]), -1); d = -np.sign(z["gap"])
    for i in range(len(q)):
        if abs(z["gap"][i]) < X0: continue
        k = 0
        for j in range(24):
            r = (z["c"][i, j] - z["op"][i]) * d[i]; k = k + 1 if np.isfinite(r) and r >= fr * abs(z["gap"][i]) else 0
            if k >= 2: q[i] = -1 if 28 <= 5 * j + 5 <= 32 else j; break
    return q, d
for X0 in (50, 100, 150):
    for fr in (.1, .25, .5): q = T(lambda z: nova(z, X0, fr)); out.append(f"| {X0} | {fr:.0%} | {fm(q)} | {q.x[q.yr <= 2020].mean():+.1f}／{q.x[q.yr > 2020].mean():+.1f} |")
for s, z in Z.items(): r = np.log(z["g"].C[:, 1:] / z["g"].C[:, :-1]); mo = np.array([int(d[5:7]) for d in z["g"].dates]); v = [np.nanmean(np.abs(r[m][:, 899:959]), 0) for m in (np.isin(mo, (6, 7, 8)), np.isin(mo, (12, 1, 2)))]; out.append(f"\n時鐘檢查 {s}：09:00～09:59 平均每分鐘波動最大的分鐘，夏天 09:{np.argmax(v[0]):02d}、冬天 09:{np.argmax(v[1]):02d}；09:30 那分鐘是前一分鐘的 {v[0][30]/v[0][29]:.2f}／{v[1][30]/v[1][29]:.2f} 倍")
save("out_a3.md", out)
