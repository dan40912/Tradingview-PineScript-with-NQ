"""紅隊之後自己再驗（事後）：合併數字；Y2c、Y2d 用假價位對照（10 個幣一起換日，同一年、平均跳空五等分）；只看當天最早進場。"""
from common5 import *
from concurrent.futures import ProcessPoolExecutor
C5 = f"{W}/cache/coins5"; N = int(os.environ.get("N", 400))
def hist(s): g = grid(s, "2017-08-17", "2023-12-29"); ok = np.isin(g.dates, np.load(f"{W}/cache/x2_{s}.npz")["dates"]) if s in ("BTC", "ETH") else enough(g); v = va(g); return i2_trades(g, v, ok=ok), ib_trades(g, v, ok=ok)
def new(s): cm = np.load(f"{C5}/res_BTC.npz")["dates"]; g = grid(s, "2022-06-01", "2026-12-23"); return ib_trades(g, ok=np.isin(g.dates, cm))
@njit(cache=True)
def many(O, H, L, C, op, ov, oh, P):
    R = np.zeros((*P.shape, 3)); f, ed = R4i2, R4edge
    for a in range(len(P)):
        for i in range(P.shape[1]):
            j = P[a, i]; e, d = f(C[i], op[i], op[i] + ov[j], op[i] + oh[j])
            if e < 0: continue
            e = D._next(O[i], e, e + 60)
            if e < 0 or D.shock(C[i], e) >= 250: continue
            R[a, i, 0] = e; R[a, i, 1] = d; R[a, i, 2] = ed(O[i], H[i], L[i], C[i], e, d)[0]
    return R
R4i2, R4edge = R4.i2, R4.edge
def perms():
    M = [np.load(f"{C5}/meta_{c}.npz") for c in COINS]; cm = np.load(f"{C5}/res_BTC.npz")["dates"]; x = np.mean([m["gap"][np.isin(m["dates"], cm)] for m in M], 0); y = np.array([d[:4] for d in cm]); rng = np.random.default_rng(77); P = np.tile(np.arange(len(cm)), (N + 1, 1))
    for u in set(y):
        w = np.where(y == u)[0]; q = pd.qcut(pd.Series(x[w]).rank(method="first"), 5, labels=False).to_numpy()
        for k in range(5):
            z = w[q == k]
            for r in range(1, N + 1): P[r, z] = rng.permutation(z)
    return cm, P
def plac(s): cm, P = perms(); g = grid(s, "2022-06-01", "2026-12-23"); val, vah = va(g); i = np.searchsorted(g.dates, cm); return many(g.o[i], g.h[i], g.l[i], g.c[i], g.op[i], val[i] - g.op[i], vah[i] - g.op[i], P)
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: h = dict(zip(COINS, ex.map(hist, COINS))); n = pd.concat(ex.map(new, COINS)); Z = np.stack(list(ex.map(plac, COINS)))
    I0 = pd.concat([h[s][0] for s in COINS]); I1 = pd.concat([pd.read_csv(f"{C5}/i2_{s}.csv") for s in COINS]); B = pd.concat([h[s][1] for s in COINS] + [n]); I = pd.concat([I0, I1]); two = I.sym.isin(["BTC", "ETH"]); out = ["## 合併（第 4、5 輪加密資料）"] + HD + [line("I2 全部 10 個幣 2017～2026", I), line("　只有 BTC、ETH", I[two]), line("　其他 8 個幣", I[~two]), line("　BTC、ETH 2024～2026", I1[I1.sym.isin(["BTC", "ETH"])]), line("IB30 全部 10 個幣 2017～2026", B)]
    e, d, x = Z[..., 0], Z[..., 1], Z[..., 2]; f = lambda k: (x * k).sum((0, 2)) / k.sum((0, 2)); sl = f(d == -1) - f(d == 1); br = np.zeros_like(e)
    for a in range(len(COINS)): br[a] = ((d == d[a]) & (e > 0) & (e <= e[a])).sum(0)
    on = e > 0; bd = f(on & (br >= 4)) - f(on & (br < 4)); al = f(on); assert int(on[:, 0].sum()) == len(I1); p = lambda v: (1 + (v[1:] >= v[0]).sum()) / len(v)
    out += ["", f"## 假價位對照（{N} 次，2024～2026，10 個幣）", "| 項目 | 真的 | 假價位平均（5%～95%） | p |", "|---|---:|---:|---:|"] + [f"| {k} | {v[0]:+.1f} | {v[1:].mean():+.1f}（{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f}） | {p(v):.3f} |" for k, v in (("方向優勢（全部）", al), ("空 − 多", sl), ("進場當下 ≥ 4 家 − < 4 家", bd))]
    save("out_post5.md", out)
