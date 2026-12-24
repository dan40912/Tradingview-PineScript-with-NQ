"""攻擊 4：U2 動態規劃有沒有算錯、比較公不公平。直接執行 u2.py 前半段的函式，再換掉有問題的地方。"""
from rt2 import *
src = open(os.path.join(HERE2, "..", "u2.py")).read(); head = src.split("pols = {")[0].split("from common import *", 1)[1]; exec(head.replace("cache=True", "cache=False"))
WTk = list(WT); w0, w3, w7, w15 = [WT[k] for k in WTk]
# 修正 1：對角線（最高點＝0）旁邊的格子在 u2 裡是空的（值＝0），內插時會把剛虧一筆的狀態低估
@njit(cache=False)
def look2(V, e, dd):
    x = (e + CUSH) / ST; y = dd / ST; a = int(np.floor(x)); b = int(np.floor(y)); fx, fy = x - a, y - b; a1, b1 = min(a + 1, NE), min(b + 1, ND)
    f = lambda i, j: V[i, max(j, ND - i)] if i < ND else V[i, j]
    return (1-fx)*((1-fy)*f(a, b) + fy*f(a, b1)) + fx*((1-fy)*f(a1, b) + fy*f(a1, b1))
@njit(cache=False)
def step2(V, e, dd, q, p, u, d, c):
    if d * 2 * q >= CUSH - dd: return -c
    ne = e + q * (2 * p - 4.8); pk = max(e + dd, e + 2 * q * u); nd = pk - ne
    if ne >= GOAL: return 1.0
    if nd >= CUSH: return -c
    return look2(V, ne, max(nd, 0.0))
@njit(parallel=True, cache=False)
def solve2(ap, au, ad, w, c):
    V = np.zeros((NE + 1, ND + 1)); V[:, ND] = -c; V[NE] = 1.0; best = np.zeros((T, NE + 1, ND + 1), np.int8)
    for t in range(T - 1, -1, -1):
        N = np.zeros((NE + 1, ND + 1)); N[:, ND] = -c; N[NE] = 1.0
        for a in prange(NE):
            for b in range(ND):
                e, dd = -CUSH + ST * a, ST * b
                if e + dd < 0: continue
                bv, bq = V[a, b], 0
                for q in range(1, QM + 1):
                    v = 0.0
                    for k in range(len(w)): v += w[k] * step2(V, e, dd, q, ap[k], au[k], ad[k], c)
                    if v > bv + 1e-9: bv, bq = v, q
                N[a, b] = bv; best[t, a, b] = bq
        V = N
    return V[int(CUSH / ST), 0], best
n = 40000
def ev4(p): return [mc(p, ap, au, ad, np.cumsum(w), n, 11 + i) for i, w in enumerate((w0, w3, w7, w15))]
CUR = cur(4); RC = ev4(CUR); L = ["# 攻擊 4 U2 動態規劃", "過關％／出局％（每格 40,000 次）；可用＝+7 世界過關比現行多 5 個百分點以上、沒有優勢時出局不多超過 5 個百分點", "| 口數規則 | 沒有優勢 −2.4 | +3 | +7 | +15 | +7 過關差 | 沒優勢出局差 | 可用？ |", "|---|---:|---:|---:|---:|---:|---:|---|"]; POL = {}
def add(nm, p):
    r = ev4(p); a, b = r[2][0] - RC[2][0], r[0][1] - RC[0][1]; POL[nm] = p; L.append(f"| {nm} | " + " | ".join(f"{100*x[0]:.0f}／{100*x[1]:.0f}" for x in r) + f" | {100*a:+.1f} | {100*b:+.1f} | {'可用' if a > .05 and b <= .05 else '不可用'} |"); return a, b
add("現行（4 口、隨回撤縮）", CUR); FREE = -np.ones((T, NE + 1, ND + 1), np.int64); v_old, b_old = solve(ap, au, ad, w7, FREE); add("U2 的最佳表（+7 設計）", b_old.astype(np.int64))
v_new, b_new = solve2(ap, au, ad, w7, 0.0); add("修正內插後的最佳表（+7）", b_new.astype(np.int64))
for c in (.25, .5, 1., 1.5, 2., 3., 5.): v, b = solve2(ap, au, ad, w7, c); add(f"目標改成 過關 − {c}×出局（+7）", b.astype(np.int64))
for c in (.5, 1., 2.): v, b = solve2(ap, au, ad, w3, c); add(f"目標改成 過關 − {c}×出局（+3）", b.astype(np.int64))
mix = (w0 + w7) / 2
for c in (0.5, 1., 1.5, 2.): v, b = solve2(ap, au, ad, mix, c); add(f"過關 − {c}×出局（一半沒優勢、一半 +7 的混合分布）", b.astype(np.int64))
for k in (3, 5): add(f"同公式 {k} 口", cur(k))
L += ["", f"理論過關率（+7）：u2 {100*v_old:.1f}% → 修正內插 {100*v_new:.1f}%；同一張表用模擬 {100*ev4(POL['U2 的最佳表（+7 設計）'])[2][0]:.1f}%。兩張表不同的格子 {np.mean((b_old!=b_new)[:, 1:NE, :ND][:, :, :])*100:.1f}%", f"u2 開頭（剩 250 筆）第一筆 {b_old[0,60,0]} 口；修正後 {b_new[0,60,0]} 口；虧 $1,000 後 u2 {b_old[1,50,10]} 口、修正後 {b_new[1,50,10]} 口"]
# 浮盈／浮虧先後：同一筆裡先浮盈再浮虧，會不會漏掉出局
L.append(f"浮盈→浮虧順序：單筆內從最高浮盈回落最多 {55+145} 點 × $2 × 10 口＝${200*2*10:,} < $6,000，所以「先檢查浮虧、再更新最高點」不會漏掉出局。")
# 真實日順序重抽（numba 版），公平地讓每一種都除以／不除以波動倍數
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].sort_values(["i", "slot"]).reset_index(drop=True); q = run(g, sx); vol = np.clip(np.nan_to_num(sx.adr.to_numpy() / 255.2, nan=1), 1, 3); allday = np.array([i for i in range(len(g.dates)) if g.trad[i] and g.seg[i] in ("S1", "S2", "S3") and np.isfinite(g.adr[i])])
st0 = np.searchsorted(sx.i.to_numpy(), allday, "left"); st1 = np.searchsorted(sx.i.to_numpy(), allday, "right")
@njit(cache=False)
def bt(pol, P, U, Dd, vol, st0, st1, shift, uv, reps, seed):
    np.random.seed(seed); s = np.zeros(3); nd = len(st0)
    for _ in range(reps):
        e = pk = 0.0; t = 0; st = 2
        for blk in range(60):
            j = np.random.randint(0, nd - 20)
            for x in range(j, j + 20):
                d0 = e
                for k in range(st0[x], st1[x]):
                    if t >= T or e - d0 <= -3000: break
                    a = min(max(int((e + CUSH) / ST + .5), 0), NE - 1); m = pol[t, a, min(int((pk - e) / ST + .5), ND - 1)]; t += 1
                    if uv and m > 0: m = max(1, int(np.round(m / vol[k])))
                    if m == 0: continue
                    if e - Dd[k] * 2 * m <= pk - CUSH: st = 1; break
                    pk = max(pk, e + 2 * m * U[k]); e += max(m * (2 * (P[k] + shift) - 4.8), -3000 - (e - d0)); pk = max(pk, e)
                    if e >= GOAL: st = 0; break
                    if e <= pk - CUSH: st = 1; break
                if st < 2 or t >= T: break
            if st < 2 or t >= T: break
        s[st] += 1
    return s / reps
mean = q[:, 0].mean() - 2.4; L += ["", f"## 六點真實日順序重抽（20 天一塊、最多 250 筆、10,000 次；六點平均 {mean:+.1f} 點）", "u2 只抽 13 塊＝260 天，平均只有 224 筆（見 out_d3.md）；這裡抽到滿 250 筆", "| 口數規則 | 沒有優勢 | 剩一半 | 歷史 |", "|---|---:|---:|---:|"]
for nm in ["現行（4 口、隨回撤縮）", "同公式 5 口", "U2 的最佳表（+7 設計）", "修正內插後的最佳表（+7）", "目標改成 過關 − 0.5×出局（+7）", "目標改成 過關 − 1.0×出局（+7）", "目標改成 過關 − 2.0×出局（+7）", "過關 − 1.0×出局（一半沒優勢、一半 +7 的混合分布）"]:
    for uv in (False, True): L.append(f"| {nm}{'，再除以波動倍數' if uv else ''} | " + " | ".join((lambda s: f"{100*s[0]:.0f}／{100*s[1]:.0f}")(bt(POL[nm], q[:, 0], q[:, 2], q[:, 3], vol, st0, st1, m - mean, uv, 10000, 1)) for m in (-2.4, mean / 2, mean)) + " |")
md("out_d.md", L)
