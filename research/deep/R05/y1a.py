"""Y1A：10 個幣 2024～2026，三個主考（I2、IB30、六點），假價位 10 個幣一起換日。用法：y1a.py prep 幣｜run 幣｜sum"""
from common5 import *
from crypto import levels_s
C5 = f"{W}/cache/coins5"; N = int(os.environ.get("N", 1000)); os.makedirs(C5, exist_ok=True)
def full(s):
    """用 deep.load 的後半段（VWAP、prev、ADR…）處理這個幣。"""
    p = f"{C5}/{s}.npz"
    if not os.path.exists(p): ds = US[(US >= "2022-06-01")]; X = arr(flat(s), ds); np.savez(p, dates=ds.astype("U10"), con=np.array([s] * len(ds), dtype="U8"), **dict(zip(("open", "high", "low", "close", "volume"), X)))
    D.CACHE = C5; D.SEG = [("A", "2024-01-01", "2026-12-23")]; g = D.load(s); lv = levels_s(g); k = (255.2 / g.adr)[:, None]; fst = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in g.O[:, :60]])
    ref = np.column_stack([np.repeat(g.O[:, [930]], 5, 1), fst, fst]) * k; vol = g.adr / pd.Series(g.adr).rolling(250, min_periods=60).median().shift(1).to_numpy(); f = k[:, 0]
    pc = np.array([g.C[g.prev[i], 930 + g.last[g.prev[i]]] * f[i] if g.prev[i] >= 0 else np.nan for i in range(len(f))]); return g, g.O * k, g.H * k, g.L * k, g.C * k, g.vwap * k, lv * k, ref, vol, ref[:, 0] - pc, fst * f - pc
if sys.argv[1] == "prep":
    s = sys.argv[2]; g, O, H, L, C, VW, LV, REF, vol, gap, gA = full(s); ok = g.trad & np.isfinite(LV - REF).all(1) & np.isfinite(vol) & (g.dates >= "2024-01-01"); np.savez(f"{C5}/meta_{s}.npz", dates=g.dates[ok], gap=gap[ok], gA=gA[ok]); print(s, ok.sum())
elif sys.argv[1] == "run":
    M = [np.load(f"{C5}/meta_{c}.npz") for c in COINS]; cm = sorted(set.intersection(*[set(m["dates"]) for m in M])); G = [np.mean([m[k][np.isin(m["dates"], cm)] for m in M], 0) for k in ("gap", "gA")]; y = np.array([d[:4] for d in cm]); rng = np.random.default_rng(11); Q = []
    for x in G:
        g_ = np.zeros(len(cm), int)
        for u in set(y): w = np.where(y == u)[0]; g_[w] = int(u) * 10 + pd.qcut(pd.Series(x[w]).rank(method="first"), 5, labels=False).to_numpy()
        ws = [np.where(g_ == q)[0] for q in np.unique(g_)]; P = np.tile(np.arange(len(cm)), (N + 1, 1))
        for r in range(1, N + 1):
            for w in ws: P[r, w] = rng.permutation(w)
        Q.append(P)
    src = open(os.path.join(HERE, "..", "exam", "exam.py")).read(); a = src.index("@njit(cache=True)\ndef ibrk"); b = src.index("# 假價位：同一年"); p = f"{C5}/engine.py"
    if not os.path.exists(p): open(p, "w").write("import numpy as np\nfrom numba import njit, prange\nimport deep as D\n" + src[a:b])
    sys.path.insert(0, C5); from engine import run
    s = sys.argv[2]; g, O, H, L, C, VW, LV, REF, vol, *_ = full(s); e, _, eH, eL, eC, _, eLV, eREF, *_ = full("ETH" if s == "BTC" else "BTC"); assert (g.dates == e.dates).all(); days = np.searchsorted(g.dates, cm); tot = np.zeros((N + 1, 7, 3)); DD, eDD = LV - REF, eLV - eREF
    for c in range(0, N + 1, 50):
        o = run(days[Q[0][c:c+50]], days[Q[1][c:c+50]], days, O, H, L, C, VW, eH, eL, eC, REF, DD, eREF, eDD, vol); real = o[0] if c == 0 else real; tot[c:c+len(o)] = o.sum(1)
    # 進場 slot 與方向：I2、IB30 用 rt4 重算，順便逐筆核對
    g2 = grid(s, "2022-06-01", "2026-12-23"); ok = np.isin(g2.dates, cm); T = i2_trades(g2, ok=ok); assert len(T) == int(real[:, 0, 0].sum()) and abs(T.x.sum() - real[:, 0, 2].sum()) < 1e-6; T.to_csv(f"{C5}/i2_{s}.csv", index=False); np.savez(f"{C5}/res_{s}.npz", real=real, tot=tot, dates=np.array(cm)); print(s, "ok", len(T))
else:
    Z = {s: np.load(f"{C5}/res_{s}.npz") for s in COINS}; out = [f"10 個幣、{len(Z['BTC']['dates'])} 個共同交易日（2024-01～2026-12-23），假價位 {len(Z['BTC']['tot'])-1} 次（10 個幣一起換日）"] + HD; J = {}
    for nm, ks in (("**I2 v1（主考 Y1A）**", [0]), ("順勢突破 IB30", [6]), ("六個點合併", list(range(6)))):
        F = []
        for s, z in Z.items(): r = z["real"][:, ks]; m = r[..., 0] > 0; F.append(pd.DataFrame({"sym": s, "date": np.repeat(z["dates"][:, None], len(ks), 1)[m], "x": r[..., 2][m], "net": r[..., 1][m] - 2.4}))
        T = pd.concat(F); t = sum(z["tot"][:, ks].sum(1) for z in Z.values()); v = t[:, 2] / t[:, 0]; p = (1 + (v[1:] >= v[0]).sum()) / len(v); m, tt, *_ = st(T.x, T.date); out.append(line(nm, T, f"{v[1:].mean():+.1f}（{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f}）、{p:.3f}")); J[nm] = judge(m, tt, T.net.mean(), p) if len(ks) == 1 and ks[0] == 0 else f"t {tt:.2f}"
        out += [line(f"　{u}", T[T.date.str[:4] == u]) for u in ("2024", "2025", "2026")] + ([line(f"　{s}", T[T.sym == s]) for s in COINS] if ks in ([0], [6]) else []) + [line("　每天只算一次（各幣平均；會偷看，不可引用）", T.groupby("date")[["x", "net"]].mean().reset_index())]
    save("out_y1a.md", out + ["", "判定：" + "、".join(f"{k} {v}" for k, v in J.items())])
