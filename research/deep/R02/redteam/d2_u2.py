"""攻擊 4b：「過關 − 出局罰分」的動態規劃為什麼看起來 0% 出局？看錢，不只看出局率。"""
from rt2 import *
src = open(os.path.join(HERE2, "d_u2.py")).read().split("n = 40000")[0].split("from rt2 import *", 1)[1]; exec(src)
@njit(cache=False)
def mc2(pol, P, U, Dd, cp, n, seed):
    np.random.seed(seed); R = np.zeros((n, 6))            # 結果、最後損益、最後離最高點、平均口數、最大口數、用到的筆數
    for r in range(n):
        e = pk = 0.0; st = 2; sq = 0.0; nq = 0; mq = 0; lt = 0
        for t in range(T):
            a = int((e + CUSH) / ST + .5); b = int((pk - e) / ST + .5); q = pol[t, min(max(a, 0), NE - 1), min(b, ND - 1)]
            if q == 0: continue
            k = min(np.searchsorted(cp, np.random.random()), len(cp) - 1); sq += q; nq += 1; mq = max(mq, q); lt = t + 1
            if e - Dd[k] * 2 * q <= pk - CUSH: st = 1; e = pk - CUSH; break
            pk = max(pk, e + 2 * q * U[k]); e += q * (2 * P[k] - 4.8); pk = max(pk, e)
            if e >= GOAL: st = 0; break
            if e <= pk - CUSH: st = 1; break
        R[r, 0], R[r, 1], R[r, 2], R[r, 3], R[r, 4], R[r, 5] = st, e, pk - e, sq / max(nq, 1), mq, lt
    return R
WT["−10（比沒優勢更糟）"] = tilt(-10.0); L = ["# 攻擊 4b 動態規劃的 0% 出局是真的安全嗎（每格 40,000 次）", "實質出局＝真的出局，或離最高點回落 ≥ $5,000（只剩不到 $1,000 空間）", "| 口數規則 | 世界 | 過關 | 出局 | 實質出局 | 沒過關者最後損益平均 | 全部平均最後損益 | 平均口數 | 最大口數中位 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
PO = {"現行（4 口、隨回撤縮）": cur(4), "同公式 5 口": cur(5)}
for nm, w, c in (("最大化過關率（修正內插）", w7, 0.), ("過關 − 0.5×出局（+7）", w7, .5), ("過關 − 1×出局（混合）", (w0 + w7) / 2, 1.)): PO[nm] = solve2(ap, au, ad, w, c)[1].astype(np.int64)
# 把罰分改成「錢」：沒過關時每虧 $1,000 罰 1/9，出局＝−6000 → 目標＝期望損益（過關算 +9000）
@njit(parallel=True, cache=False)
def solve_money(ap, au, ad, w):
    V = np.zeros((NE + 1, ND + 1))
    for a in range(NE + 1):
        for b in range(ND + 1): V[a, b] = (-CUSH + ST * a) / GOAL if a < NE else 1.0
    best = np.zeros((T, NE + 1, ND + 1), np.int8)
    for t in range(T - 1, -1, -1):
        N = V.copy()
        for a in prange(NE):
            for b in range(ND):
                e, dd = -CUSH + ST * a, ST * b
                if e + dd < 0: continue
                bv, bq = V[a, b], 0
                for q in range(1, QM + 1):
                    v = 0.0
                    for k in range(len(w)):
                        if ad[k] * 2 * q >= CUSH - dd: v += w[k] * (e + dd - CUSH) / GOAL; continue
                        ne = e + q * (2 * ap[k] - 4.8); pk = max(e + dd, e + 2 * q * au[k]); nd = pk - ne
                        v += w[k] * (1.0 if ne >= GOAL else (pk - CUSH) / GOAL if nd >= CUSH else look2(V, ne, max(nd, 0.0)))
                    if v > bv + 1e-9: bv, bq = v, q
                N[a, b] = bv; best[t, a, b] = bq
        V = N
    return best
PO["最大化期望損益（過關就停；+7 設計）"] = solve_money(ap, au, ad, w7).astype(np.int64)
for nm, p in PO.items():
    for i, (k, w) in enumerate(WT.items()):
        if k == "+3": continue
        R = mc2(p, ap, au, ad, np.cumsum(w), 40000, 20 + i); st = R[:, 0]; L.append(f"| {nm} | {k} | {(st==0).mean()*100:.0f}% | {(st==1).mean()*100:.0f}% | {((st==1)|((st==2)&(R[:,2]>=5000))).mean()*100:.0f}% | ${R[st!=0,1].mean():,.0f} | ${R[:,1].mean():,.0f} | {R[:,3].mean():.1f} | {np.median(R[:,4]):.0f} |")
B = PO["過關 − 0.5×出局（+7）"]; hd = (0, 1000, 2000, 3000, 4000, 5000, 5500); L += ["", "「過關 − 0.5×出局」的口數（剩 200 筆；列＝損益、欄＝離最高點）", "| 損益＼回撤 | " + " | ".join(f"${d:,}" for d in hd) + " |", "|---|" + "---:|" * len(hd)]
for e in (0, 1500, 3000, 4500, 6000, 7500, 8500): L.append(f"| +${e:,} | " + " | ".join(str(B[50, int((e + CUSH) / ST), int(d / ST)]) for d in hd) + " |")
L += ["", "剩 50 筆：", "| 損益＼回撤 | " + " | ".join(f"${d:,}" for d in hd) + " |", "|---|" + "---:|" * len(hd)]
for e in (0, 3000, 6000): L.append(f"| +${e:,} | " + " | ".join(str(B[200, int((e + CUSH) / ST), int(d / ST)]) for d in hd) + " |")
md("out_d2.md", L)
