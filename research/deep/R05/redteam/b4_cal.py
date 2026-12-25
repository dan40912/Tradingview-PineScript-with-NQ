"""攻擊 3a：美股有開減沒開。10 個幣 2017～2026、每天都做（前一天＝前一個日曆日），24 個整點＋09:30 當假開盤；09:30 另做假價位（同年、同「有開／沒開」、平均跳空三等分內換日）。用法：b4_cal.py run 幣｜sum"""
from rt5 import *
N = 200; CL = [570] + list(range(0, 1440, 60)); A0, A1 = "2017-08-17", "2026-12-23"
if sys.argv[1] == "run":
    s = sys.argv[2]; F = flat(s); R = []
    for c in CL:
        g = grid(s, A0, A1, c, F, cal=True); v = va(g); ok = enough(g); t = i2_trades(g, v, ok=ok); t["clock"] = c; R.append(t)
        if c == 570: b = ok & g.trad & np.isfinite(v[0]); np.savez(f"{R5}/cal570_{s}.npz", o=g.o.astype("f4"), h=g.h.astype("f4"), l=g.l.astype("f4"), c=g.c.astype("f4"), op=np.where(b, g.op, np.nan), pc=g.pc, val=v[0], vah=v[1], dates=g.dates)
        if c in (570, 600, 540, 780): i = ib_trades(g, v, ok=ok); i["clock"] = -c; R.append(i)
    pd.concat(R).to_csv(f"{R5}/calall_{s}.csv", index=False); print(s, sum(map(len, R)), flush=True); sys.exit()
if sys.argv[1] == "null":
    Z = {s: {k: np.load(f"{R5}/cal570_{s}.npz")[k] for k in ("op", "pc", "val", "vah", "dates")} for s in COINS}; ds = Z["BTC"]["dates"]
    import warnings; warnings.simplefilter("ignore"); gp = np.nanmean([z["op"] - z["pc"] for z in Z.values()], 0); us = np.isin(ds, US); y = np.array([int(d[:4]) for d in ds]); rng = np.random.default_rng(9); P = np.full((N + 1, len(ds)), -1); P[0] = np.arange(len(ds))
    for u in np.unique(y):
        for k in (0, 1):
            w = np.where(np.isfinite(gp) & (y == u) & (us == k))[0]
            if len(w) < 9: continue
            q = pd.qcut(pd.Series(gp[w]).rank(method="first"), 3, labels=False).to_numpy()
            for j in range(3):
                for r in range(1, N + 1): P[r, w[q == j]] = rng.permutation(w[q == j])
    S = {}
    for s in COINS:
        z = np.load(f"{R5}/cal570_{s}.npz"); E, d, X, _ = plac(*[z[k].astype(float) for k in "ohlc"], z["op"], z["val"] - z["op"], z["vah"] - z["op"], P); new = ds >= "2024"; big = s in ("BTC", "ETH")
        for nm, m in (("第 4 輪 BTC、ETH ～2023", big and ~new), ("Y2a 10 幣 2024～", new), ("小幣 ～2023", (not big) and ~new), ("全部", np.ones(len(ds), bool))):
            if m is False: continue
            for k in (0, 1): w = (E >= 0) & m & (us == k); a = S.setdefault((nm, k), np.zeros((N + 1, 2))); a[:, 0] += (X * w).sum(1); a[:, 1] += w.sum(1)
    import pickle; pickle.dump(S, open(f"{R5}/calnull.pkl", "wb")); sys.exit()
T = pd.concat([pd.read_csv(f"{R5}/calall_{s}.csv") for s in COINS]); T["us"] = T.date.isin(USS); T["wd"] = pd.to_datetime(T.date).dt.dayofweek; T["big"] = T.sym.isin(["BTC", "ETH"]); T["new"] = T.date >= "2024"; o = []; import pickle; S = pickle.load(open(f"{R5}/calnull.pkl", "rb"))
GR = [("第 4 輪 BTC、ETH ～2023", lambda q: q.big & ~q.new), ("Y2a 10 幣 2024～", lambda q: q.new), ("小幣 ～2023", lambda q: ~q.big & ~q.new), ("全部", lambda q: q.big | True)]
o += ["## 09:30：有開減沒開", "| 資料 | 有開 | 沒開 | 差（t） | 假價位的差：平均、5%～95% | p | 在 25 個時鐘裡排第幾 | 其他 24 個時鐘的差：平均、標準差、t ≥ 2 的個數 |", "|---|---:|---:|---:|---|---:|---:|---|"]
for nm, f in GR:
    q = T[(T.clock == 570) & f(T)]; d, t = dif(q[q.us], q[~q.us]); a, b = S[nm, 1], S[nm, 0]; v = a[:, 0] / a[:, 1] - b[:, 0] / b[:, 1]; C = [dif(u[u.us], u[~u.us]) for c in CL[1:] for u in [T[(T.clock == c) & f(T)]]]; cd = np.array(C)
    o.append(f"| {nm} | {fm(q[q.us]).split('| ')[1]}| {fm(q[~q.us]).split('| ')[1]}| {d:+.1f}（{t:.2f}） | {v[1:].mean():+.1f}、{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f} | {(1+(v[1:]>=v[0]).sum())/len(v):.3f} | {1+(cd[:,0]>=d).sum()} | {cd[:,0].mean():+.1f}、{cd[:,0].std(ddof=1):.1f}、{(cd[:,1]>=2).sum()}（≤ −2 有 {(cd[:,1]<=-2).sum()}） |".replace("| |", "|"))
o += ["", "## Y2a（10 幣 2024～）換切法", "| 切法 | 有開 | 沒開 | 差（t） |", "|---|---:|---:|---:|"]; q = T[(T.clock == 570) & T.new]; hol = ~q.us & (q.wd < 5)
for lab, a, b in (("登記版", q.us, ~q.us), ("只算週二～週五有開 對 週末", q.us & (q.wd > 0), q.wd >= 5), ("平日休市（假日） 對 有開", q.us, hol), ("週六", q.us, q.wd == 5), ("週日", q.us, q.wd == 6), ("2024", q.us & (q.yr == 2024), ~q.us & (q.yr == 2024)), ("2025", q.us & (q.yr == 2025), ~q.us & (q.yr == 2025)), ("2026", q.us & (q.yr == 2026), ~q.us & (q.yr == 2026)), ("BTC、ETH", q.us & q.big, ~q.us & q.big), ("8 個小幣", q.us & ~q.big, ~q.us & ~q.big), ("做空", q.us & (q.d == -1), ~q.us & (q.d == -1)), ("做多", q.us & (q.d == 1), ~q.us & (q.d == 1))):
    d, t = dif(q[a], q[b]); o.append(f"| {lab} | {q[a].x.mean():+.1f}（{a.sum()} 筆） | {q[b].x.mean():+.1f}（{b.sum()} 筆） | {d:+.1f}（{t:.2f}） |")
d, t = dif(q[q.us], q[~q.us], "hold"); o.append(f"| 不設止盈止損抱到 12:29 | {q[q.us].hold.mean():+.1f} | {q[~q.us].hold.mean():+.1f} | {d:+.1f}（{t:.2f}） |")
o += ["", "## 各時鐘：有開減沒開（全部資料）", "| 時鐘 | 有開（t） | 沒開（t） | 差（t） | 2024～ 差（t） |", "|---|---:|---:|---:|---:|"]
for c in sorted(CL): u = T[T.clock == c]; w = u[u.new]; a, b = dif(u[u.us], u[~u.us]), dif(w[w.us], w[~w.us]); g = lambda z: f"{z.x.mean():+.1f}（{D.tday(z.x.to_numpy(), z.date.to_numpy()):.2f}）"; o.append(f"| {c//60:02d}:{c%60:02d} | {g(u[u.us])} | {g(u[~u.us])} | {a[0]:+.1f}（{a[1]:.2f}） | {b[0]:+.1f}（{b[1]:.2f}） |")
out("out_b4.md", o)
