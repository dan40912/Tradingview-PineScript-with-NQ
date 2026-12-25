"""Y2：I2 的道理（10 個幣 2024～2026）。用法：y2.py run 幣｜sum"""
from common5 import *
C5 = f"{W}/cache/coins5"
if sys.argv[1] == "run":
    s = sys.argv[2]; F = flat(s); A = []
    for c in range(0, 1440, 30):
        g = grid(s, "2023-06-01", "2026-12-23", c, F); q = i2_trades(g, ok=enough(g) & (g.dates >= "2024-01-01")); A.append(q.assign(clock=c))
    pd.concat(A).to_csv(f"{C5}/clock_{s}.csv", index=False)
    g = grid(s, "2023-06-01", "2026-12-23", 570, F, cal=True); ok = enough(g) & (g.dates >= "2024-01-01"); v = va(g); pd.concat([i2_trades(g, v, ok=ok).assign(rule="I2"), ib_trades(g, v, ok=ok).assign(rule="IB30")]).to_csv(f"{C5}/cal_{s}.csv", index=False); sys.exit()
def dif(u, w):
    r = np.r_[(u.x - u.x.mean()) / len(u), -(w.x - w.x.mean()) / len(w)]; h = pd.Series(r).groupby(np.r_[u.date, w.date]).sum(); d = u.x.mean() - w.x.mean(); return d, d / np.sqrt((h**2).sum() * len(h) / (len(h) - 1))
K = pd.concat([pd.read_csv(f"{C5}/clock_{s}.csv") for s in COINS]); Z = pd.concat([pd.read_csv(f"{C5}/cal_{s}.csv") for s in COINS]); Z["us"] = Z.date.isin(USS); I = Z[Z.rule == "I2"]; B = Z[Z.rule == "IB30"]; out = ["## Y2a 美股有開 vs 沒開（前一天＝前一個日曆日）"] + HD + [line("I2 有開", I[I.us]), line("I2 沒開", I[~I.us]), line("（報告）IB30 有開", B[B.us]), line("（報告）IB30 沒開", B[~B.us])]
d, t = dif(I[I.us], I[~I.us]); d2, t2 = dif(B[B.us], B[~B.us]); out += ["", f"有開 − 沒開：I2 {d:+.1f}（t {t:.2f}）→ **{'成功' if d > 0 and t >= 2 else '失敗'}**；（報告）IB30 {d2:+.1f}（t {t2:.2f}）", "", "## Y2b 48 個假開盤"]
M = K.groupby("clock").apply(lambda q: pd.Series({"x": q.x.mean(), "t": D.tday(q.x.to_numpy(), q.date.to_numpy()), "n": len(q)}), include_groups=False); o = M.drop(index=570); me = M.loc[570]; rk = int((M.x >= me.x).sum()); z = (me.x - o.x.mean()) / o.x.std(); hm = lambda c: f"{c//60:02d}:{c%60:02d}"
out += [f"09:30：{me.x:+.1f}（t {me.t:.2f}、{int(me.n)} 筆），排第 {rk}；其他 47 個平均 {o.x.mean():+.1f}、標準差 {o.x.std():.1f}；高出 {z:.1f} 個標準差 → **{'成功' if rk <= 3 and z >= 2 else '失敗'}**", "最好的 5 個：" + "、".join(f"{hm(c)} {r.x:+.1f}" for c, r in M.sort_values('x', ascending=False).head(5).iterrows()) + "；最差的 5 個：" + "、".join(f"{hm(c)} {r.x:+.1f}" for c, r in M.sort_values('x').head(5).iterrows())]
T = pd.concat([pd.read_csv(f"{C5}/i2_{s}.csv") for s in COINS]); d, t = dif(T[T.d == -1], T[T.d == 1]); out += ["", "## Y2c 多空（Y1A 的交易）"] + HD + [line("做空", T[T.d == -1]), line("做多", T[T.d == 1]), "", f"空 − 多 {d:+.1f}（t {t:.2f}）→ {'有差' if abs(t) >= 2 else '沒有差別（符合登記預測）'}"]
T["b0"] = [((T.date == a) & (T.d == q) & (T.e <= e)).sum() for a, q, e in zip(T.date, T.d, T.e)]; T["b1"] = T.groupby(["date", "d"]).sym.transform("size"); out += ["", "## Y2d 廣度"] + HD
for c, n in (("b0", "進場當下"), ("b1", "整天（有偷看，不判定）")):
    u, w = T[T[c] >= 4], T[T[c] < 4]; out += [line(f"{n}同方向 ≥ 4 家", u), line(f"{n}同方向 < 4 家", w)]; d, t = dif(u, w); L = f"{n}：≥4 − <4 ＝ {d:+.1f}（t {t:.2f}）"; out += [L + (f" → **{'成功（只當線索）' if d > 0 and t >= 2 else '不成立'}**" if c == "b0" else "")] if False else [f"| {L} | | | | | | |"]; V = (d, t) if c == "b0" else V
save("out_y2.md", out + ["", f"Y2d 判定（進場當下）：{'成功，只當線索' if V[0] > 0 and V[1] >= 2 else '不成立'}"])
