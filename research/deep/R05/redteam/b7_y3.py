"""攻擊 5：Y3 口數。自己重寫模擬（可調塊長、環狀抽、資料段、平移方式、基準口數），先對帳，再看結論會不會翻。用法：b7_y3.py a|b|c"""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "2"); HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "..", "R02")); from common import D, every, six, path, ends, np, pd, njit, prange
g = D.load("NQ"); T = 250
@njit(parallel=True, cache=True)
def sim(base, uv, one, blk, circ, P, U, A, v, dayv, st, en, n, seed):
    """P 已含平移、未扣成本（點）。回傳 過關、真出局、實質出局、損益、平均口數、碰過日損上限。"""
    out = np.zeros((n, 6)); nd = len(st)
    for r in prange(n):
        np.random.seed(seed + r); e = pk = deep = 0.0; t = 0; s = 0; q = 0.0; hit = 0
        while t < T and s == 0:
            j = np.random.randint(0, nd if circ else nd - blk + 1)
            for a0 in range(j, j + blk):
                a = a0 % nd; d0 = e; k0, k1 = st[a], en[a]
                if one and k1 > k0: k0 = np.random.randint(k0, k1); k1 = k0 + 1
                for k in range(k0, k1):
                    if t >= T: break
                    if e - d0 <= -3000: hit = 1; break
                    u = (pk - e) / 6000; c = .25 if u > 2 / 3 else .5 if u > 1 / 3 else 1.; m = max(1., np.floor(base * c / (v[k] if uv else 1.) + .5)); t += 1; q += m
                    lo = e - 2 * m * A[k]; deep = max(deep, pk - lo)
                    if lo <= pk - 6000: s = 2; e = pk - 6000; break
                    pk = max(pk, e + 2 * m * U[k]); e += max(m * (2 * P[k] - 4.8), -3000 - (e - d0)); pk = max(pk, e); deep = max(deep, pk - e)
                    if e >= 9000: s = 1; break
                    if e <= pk - 6000: s = 2; break
                if s or t >= T: break
        out[r] = np.array([s == 1, s == 2, deep >= 5000, e, q / t, hit], np.float64)
    return out
def group(ev, segs):
    ev = ev[ev.seg.isin(segs) & np.isfinite(ev.adr)].sort_values(["i", "slot"]).reset_index(drop=True); v = np.clip(ev.adr.to_numpy() / 255.2, 1, 3); x = ends(ev); X = {nm: np.array([path(g.H[i], g.L[i], g.C[i], g.O[i], s, d, 55 * k, 145 * k, q) for i, s, d, k, q in zip(ev.i, ev.slot, ev.dir, w, x)]) for nm, w in (("fix", np.ones(len(ev))), ("adr", v))}
    days = [i for i in range(len(g.dates)) if g.trad[i] and g.seg[i] in segs and np.isfinite(g.adr[i])]; ii = ev.i.to_numpy(); return X, v, np.searchsorted(ii, days, "left"), np.searchsorted(ii, days, "right"), g.adr[days] / 255.2
WD = (-2.4, 2., 4., 7.); GP = (("六個點", six(), False), ("每天隨機一筆", every(g), True)); S5 = [("甲 4÷倍數", 4, True, "fix"), ("乙 4", 4, False, "fix"), ("丙 3", 3, False, "fix"), ("丁 2", 2, False, "fix"), ("戊 4÷倍數＋停損乘倍數", 4, True, "adr")]
def go(G, one, base, uv, kd, w, n=20000, blk=20, circ=False, mode="add", seed=10**6):
    X, v, st, en, dv = G; x = X[kd]; b = x[:, 0].mean(); sh = (w + 2.4 - b) if mode == "add" else (w + 2.4) * v - b if mode == "gross∝v" else (w + 2.4 - b) * v / v.mean(); return sim(float(base), uv, one, blk, circ, x[:, 0] + sh, x[:, 2], x[:, 3], v, v, st, en, n, seed).mean(0)
FM = lambda z: f"{100*z[0]:.1f}／{100*z[1]:.1f}／{100*z[2]:.1f}／{z[3]:+,.0f}"
def crit(z, c): return [z[2][0] - c[2][0] > .03, z[3][0] - c[3][0] > -.02, z[0][1] - c[0][1] <= .03, z[0][2] - c[0][2] <= .03, z[0][3] - c[0][3] >= -100]
def out(n, o): open(os.path.join(HERE, n), "w").write("\n".join(o) + "\n"); print("\n".join(o))
SEG = ["S1", "S2", "S3"]; NM = ["+4 過關", "+7 過關", "真出局", "實質出局", "平均損益"]
if len(sys.argv) < 2: sys.exit()
if sys.argv[1] == "a":
    o = ["## 對帳與模擬誤差：200,000 次（原本 20,000 次），登記版設定；過關／真出局／實質出局／平均損益", "| 交易 | 做法 | 平均口數 | " + " | ".join(f"{w:+g} 點" for w in WD) + " | 對甲：+4 過關差、+7 過關差、−2.4 真出局差、實質出局差、平均差 | 沒過的條件 |", "|---|---|---:|" + "---:|" * 4 + "---|---|"]
    for nm, ev, one in GP:
        G = group(ev, SEG); Q = [[go(G, one, b, u, k, w, 200000) for w in WD] for _, b, u, k in S5]; c = Q[0]
        for (l, *_), z in zip(S5, Q): o.append(f"| {nm} | {l} | {z[2][4]:.2f} | " + " | ".join(map(FM, z)) + f" | {100*(z[2][0]-c[2][0]):+.1f}、{100*(z[3][0]-c[3][0]):+.1f}、{100*(z[0][1]-c[0][1]):+.1f}、{100*(z[0][2]-c[0][2]):+.1f}、{z[0][3]-c[0][3]:+,.0f} | " + ("、".join(n for n, y in zip(NM, crit(z, c)) if not y) or "都過") + " |")
        if one: s = [[go(G, one, b, u, k, w, 20000, seed=7 * 10**7 + 10**6 * i) for w in WD] for i in range(20) for _, b, u, k in (S5[0], S5[2])]; r = [crit(s[2*i+1], s[2*i]) for i in range(20)]; tail = f"丙 3 口用登記的 20,000 次、換 20 組亂數（每天隨機一筆）：五個條件都過 {sum(map(all, r))}／20 次；+4 過關那條過 {sum(x[0] for x in r)}、真出局那條過 {sum(x[2] for x in r)}"
        o.append(f"| {nm} | 碰過日損 −$3,000 停手的比例（−2.4 點） | | 甲 {100*Q[0][0][5]:.1f}%、乙 {100*Q[1][0][5]:.1f}%、戊 {100*Q[4][0][5]:.1f}% | | | | | |")
    out("out_b7a.md", o + ["", tail])
if sys.argv[1] == "b":
    o = ["## 換資料段、塊長、環狀抽、平移方式（每格 40,000 次）：對甲的差（+4 過關、+7 過關、−2.4 真出局、−2.4 實質出局，百分點；−2.4 平均損益）→ 沒過幾條", "| 設定 | 交易 | 倍數平均 | 甲：+4 過關／−2.4 真出局 | 乙 4 | 丙 3 | 丁 2 | 戊 |", "|---|---|---:|---|---|---|---|---|"]; V = [("登記版", SEG, 20, False, "add")] + [(f"塊長 {b}", SEG, b, False, "add") for b in (1, 5, 10, 40, 60)] + [("環狀抽（頭尾不吃虧）", SEG, 20, True, "add")] + [(f"只用 {s}", [s], 20, True, "add") for s in ("S1", "S2", "S3")] + [("平移和倍數成正比", SEG, 20, False, "prop"), ("方向優勢和倍數成正比（ADR 點）", SEG, 20, False, "gross∝v")]
    for lab, sg, blk, ci, md in V:
        for nm, ev, one in GP:
            G = group(ev, sg); Q = [[go(G, one, b, u, k, w, 40000, blk, ci, md) for w in WD] for _, b, u, k in S5]; c = Q[0]; o.append(f"| {lab} | {nm} | {G[1].mean():.2f} | {100*c[2][0]:.0f}／{100*c[0][1]:.0f} | " + " | ".join(f"{100*(z[2][0]-c[2][0]):+.1f}、{100*(z[3][0]-c[3][0]):+.1f}、{100*(z[0][1]-c[0][1]):+.1f}、{100*(z[0][2]-c[0][2]):+.1f}；{z[0][3]-c[0][3]:+,.0f} → {'**都過**' if all(crit(z, c)) else str(5 - sum(crit(z, c))) + ' 條沒過'}" for z in Q[1:]) + " |")
    out("out_b7b.md", o)
if sys.argv[1] == "c":
    o = ["## 同樣風險下比（事後）：各種基準口數，找「−2.4 點世界真出局率」和甲一樣的那一點，比 +4、+7 過關率（40,000 次；口數照樣四捨五入、最少 1 口）", ""]; B = {"÷倍數（固定 55／145）": (True, "fix", np.arange(2, 7.01, .5)), "不除（固定 55／145）": (False, "fix", np.arange(1.5, 5.01, .25)), "÷倍數＋停損停利乘倍數": (True, "adr", np.arange(1.5, 5.01, .25))}
    for sg, sl in ((SEG, "S1～S3"), (["S2"], "只用 S2"), (["S3"], "只用 S3")):
        for nm, ev, one in GP:
            G = group(ev, sg); ci = len(sg) == 1; R = {k: np.array([np.r_[[go(G, one, b, u, kd, w, 40000, 20, ci) for w in WD]].ravel() for b in bs]) for k, (u, kd, bs) in B.items()}; ref = np.r_[[go(G, one, 4, True, "fix", w, 40000, 20, ci) for w in WD]].ravel(); o += [f"### {sl}、{nm}（甲：−2.4 真出局 {100*ref[1]:.1f}%、實質 {100*ref[2]:.1f}%；+4 過關 {100*ref[12]:.1f}%；+7 過關 {100*ref[18]:.1f}%）", "| 做法 | 對齊真出局：約幾口 | +4 過關 | +7 過關 | +4 平均損益 | 對齊實質出局：+4 過關 | +7 過關 |", "|---|---:|---:|---:|---:|---:|---:|"]
            for k, (u, kd, bs) in B.items():
                z = R[k]; f = lambda c, key: np.interp(ref[key], np.maximum.accumulate(z[:, key]), z[:, c]); o.append(f"| {k} | {np.interp(ref[1], np.maximum.accumulate(z[:,1]), bs):.2f} | {100*f(12,1):.1f}% | {100*f(18,1):.1f}% | {f(15,1):+,.0f} | {100*f(12,2):.1f}% | {100*f(18,2):.1f}% |")
            o.append("")
    out("out_b7c.md", o)
