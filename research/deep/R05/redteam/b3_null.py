"""攻擊 2：偷看未來。假價位（所有幣同一天一起換日，同年、平均跳空五等分內）當「沒有優勢的世界」，量每一種切法天生的偏差。用法：b3_null.py run 幣｜sum"""
from rt5 import *
N = int(os.environ.get("N", 300)); P0 = f"{R5}/perm.npz"
def perm():
    Z = {s: np.load(f"{R5}/day_{s}.npz") for s in COINS}; ds = Z["BTC"]["dates"]; g = np.nanmean([np.where(z["era"] != "", z["op"] - z["pc"], np.nan) for z in Z.values()], 0); y = np.array([d[:4] for d in ds]); ok = np.isfinite(g); rng = np.random.default_rng(3); P = np.full((N + 1, len(ds)), -1); P[0] = np.arange(len(ds))
    for u in np.unique(y[ok]):
        w = np.where(ok & (y == u))[0]; q = pd.qcut(pd.Series(g[w]).rank(method="first"), min(5, max(1, len(w) // 20)), labels=False).to_numpy()
        for k in np.unique(q):
            v = w[q == k]
            for r in range(1, N + 1): P[r, v] = rng.permutation(v)
    np.savez(P0, P=P, dates=ds)
if sys.argv[1] == "run":
    s = sys.argv[2]; os.path.exists(P0) or perm(); P = np.load(P0)["P"]; g = grid(s, "2017-08-17", "2026-12-23"); z = np.load(f"{R5}/day_{s}.npz"); b = g.trad & (z["era"] != "") & np.isfinite(z["val"]); op = np.where(b, g.op, np.nan); E, d, X, Nn = plac(g.o, g.h, g.l, g.c, op, np.where(b, z["val"] - g.op, np.nan), z["vah"] - g.op, P.astype(np.int64)); np.savez(f"{R5}/null_{s}.npz", E=E, d=d, X=X, N=Nn, era=z["era"]); print(s, (E[0] >= 0).sum(), X[0][E[0] >= 0].mean()); sys.exit()
Z = {s: np.load(f"{R5}/null_{s}.npz") for s in COINS}; Z = {s: {k: z[k] for k in z.files} for s, z in Z.items()}; NN = len(Z["BTC"]["E"]); big = [0, 1]; K = len(COINS)
def tab(r):
    E = np.stack([Z[s]["E"][r] for s in COINS]).astype(int); d = np.stack([Z[s]["d"][r] for s in COINS]).astype(int); X = np.stack([Z[s]["X"][r] for s in COINS]).astype(float); return E, d, X
ERA = np.stack([Z[s]["era"] for s in COINS]); mean = lambda x: x.mean() if len(x) > 3 else np.nan
def stats(r):
    E, d, X = tab(r); h = E >= 0; S = {}; e9 = np.where(h, E, 9999)
    fs = {q: np.where((d == q) & h, e9, 9999) for q in (1, -1)}; bigf = {q: fs[q][big].min(0) for q in fs}; bf = np.where(d == 1, bigf[1], bigf[-1])
    m = h & (ERA == "Y1B"); S["Y1B 全部"] = mean(X[m]); S["Y1B 登記版：整天沒有 BTC／ETH 同方向"] = mean(X[m & (bf == 9999)]); S["Y1B (b)：進場時還沒有"] = mean(X[m & (bf > e9)]); S["Y1B 進場時已經有"] = mean(X[m & (bf <= e9)]); S["Y1B 比較晚才有（事後）"] = mean(X[m & (bf > e9) & (bf < 9999)])
    m = h & (ERA == "R4"); oth = np.full(E.shape, 9999); od = np.zeros(E.shape, int); oth[0], oth[1] = e9[1], e9[0]; od[0], od[1] = d[1], d[0]; both = m & (oth < 9999); S["R4 兩個幣同一天都有（整天，第 4 輪寫法）"] = mean(X[both]); S["R4 只有一個（整天）"] = mean(X[m & ~both]); S["R4 進場時另一個已有訊號（含同一分鐘）"] = mean(X[both & (oth <= e9)]); S["R4 進場時另一個還沒有"] = mean(X[m & (oth > e9)]); S["R4 較晚進場的那筆（不含同一分鐘）"] = mean(X[both & (oth < e9)])
    S["　差：整天 有−沒有"] = S["R4 兩個幣同一天都有（整天，第 4 輪寫法）"] - S["R4 只有一個（整天）"]; S["　差：進場當下 有−沒有"] = S["R4 進場時另一個已有訊號（含同一分鐘）"] - S["R4 進場時另一個還沒有"]
    for era in ("R4", "Y1B", "Y1A"):
        m = h & (ERA == era); cnt = m.sum(0); S[f"{era} 每筆平均"] = mean(X[m]); S[f"{era} 每天只算一次（各幣平均）"] = mean((np.where(m, X, 0).sum(0)[cnt > 0] / cnt[cnt > 0])); o1 = np.where(m, E, 99999); f = o1.min(0); S[f"{era} 每天只算一次（最早進場的那幾筆平均）"] = mean((np.where(o1 == f, X, 0).sum(0)[cnt > 0] / (o1 == f).sum(0)[cnt > 0])); S[f"{era} 空−多"] = mean(X[m & (d == -1)]) - mean(X[m & (d == 1)]); S[f"{era} 做空"] = mean(X[m & (d == -1)]); S[f"{era} 做多"] = mean(X[m & (d == 1)])
    for era, w in (("Y1A", ERA == "Y1A"), ("2017～2023", (ERA == "Y1B") | (ERA == "R4"))):
        m = h & w; n0 = np.zeros(E.shape, int); n1 = np.zeros(E.shape, int)
        for q in (1, -1): a = np.where(m & (d == q), E, 99999); srt = np.sort(a, 0); cu = (a[:, None, :] <= np.where(m, E, -1)[None]).sum(0); n0 = np.where(m & (d == q), cu, n0); n1 = np.where(m & (d == q), (a < 99999).sum(0), n1)
        S[f"{era} 廣度 進場當下 ≥4 減 <4"] = mean(X[m & (n0 >= 4)]) - mean(X[m & (n0 < 4)]); S[f"{era} 廣度 進場當下 ≥4"] = mean(X[m & (n0 >= 4)]); S[f"{era} 廣度 整天 ≥4 減 <4（偷看）"] = mean(X[m & (n1 >= 4)]) - mean(X[m & (n1 < 4)])
    b = h & np.isin(ERA, ["R4", "Y1A"]); b[2:] = False; S["BTC、ETH 2017～2026"] = mean(X[b]); S["全部幣 2017～2026"] = mean(X[h & (ERA != "")]); return S
R = pd.DataFrame([stats(r) for r in range(NN)]); a, n = R.iloc[0], R.iloc[1:]; o = [f"假價位 {NN-1} 次。假價位平均＝這種切法在「價位沒有意義」時天生會出現的數字；一般切法應該接近該資料的「每筆平均」", "| 切法 | 真的 | 假價位平均 | 假價位 5%～95% | 真的比假的高的 p | 真 − 假 |", "|---|---:|---:|---|---:|---:|"]
for c in R: v = n[c].dropna(); o.append(f"| {c} | {a[c]:+.1f} | {v.mean():+.1f} | {v.quantile(.05):+.1f}～{v.quantile(.95):+.1f} | {(1+(v>=a[c]).sum())/(len(v)+1):.3f} | {a[c]-v.mean():+.1f} |")
out("out_b3.md", o)
