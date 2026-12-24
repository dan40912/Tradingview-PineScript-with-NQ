"""攻擊 1：偷看未來。用原本的 crypto.py＋exam.py 程式，把進場之後的資料全部換成亂數，看訊號會不會變。
每次只打亂第 r、r+15、r+30… 天（前一天的「前 10 天平均振幅」才不會被影響；2018-02 Binance 停機那幾天會往前多看 2 天，所以用 15 不用 12），15 輪輪完全部日子。"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); os.environ["NUMBA_NUM_THREADS"] = "2"
from crypto import *
import warnings, gc; warnings.simplefilter("ignore"); ME = os.path.dirname(os.path.abspath(__file__)); setup(); RAW = {s: dict(np.load(os.path.join(CDIR, s + ".npz"))) for s in ("BTC", "ETH")}; MEM = {}
src = open(os.path.join(ME, "..", "..", "exam", "exam.py")).read(); a = src.index("def scale(q)"); b = src.index("@njit(cache=True)\ndef ibrk"); c = src.index("@njit(cache=True)\ndef bt"); calc = src[a:b]; YR = list(range(2017, 2024)); from numba import njit
ns = {"D": D, "np": np, "pd": pd, "njit": njit, "YR": YR}; exec(src[b:c].replace("cache=True", ""), ns); ibrk = ns["ibrk"]; real_load = np.load
def sig(A, B, m):
    """重算全部前處理，回傳每天 7 個規則的進場時間、方向。"""
    np.load = lambda p, *k, **q: MEM[os.path.basename(p)] if os.path.basename(p) in MEM else real_load(p, *k, **q); MEM.update({"BTC.npz": m["BTC"], "ETH.npz": m["ETH"]})
    q = {"D": D, "np": np, "pd": pd, "YR": YR, "g": D.load(A), "e": D.load(B)}; q["e"].dates; exec(calc.replace("cost = 2.4 * F", "cost = 0"), q); np.load = real_load; return q
def ev(q, vol):
    S = np.full((len(q["g"].dates), 7), -1); Q = np.zeros((len(S), 7)); a, b = q["REF"] + q["DD"], q["eREF"] + q["eDD"]
    for i in np.where(q["ok"])[0]:
        es, di = D.day_events(q["O"][i], q["H"][i], q["L"][i], q["C"][i], q["VW"][i], a[i], q["O"][i, 930], vol[i], q["eH"][i], q["eL"][i], q["eC"][i], b[i], True); s, d, _ = ibrk(q["O"][i], q["H"][i], q["L"][i], q["C"][i], *a[i, :4]); S[i, :6] = es; Q[i, :6] = np.where(es >= 0, di, 0); S[i, 6] = s; Q[i, 6] = d if s >= 0 else 0
    return S, Q
DIAG = []; out = ["| 商品 | 規則 | 有訊號的天數 | 打亂進場後資料，訊號改變 |", "|---|---|---:|---:|"]; rng = np.random.default_rng(0)
for A, B in ((sys.argv[1], sys.argv[2]),):
    q0 = sig(A, B, RAW); S0, Q0 = ev(q0, q0["vol"]); n = len(S0); z = real_load(os.path.join(D.W, "cache", f"x2_{A}.npz")); chk = (z["real"][..., 0].sum(0) == (S0 >= 0).sum(0)).all(); pick = np.array([rng.choice(np.where(S0[i, 1:6] >= 0)[0]) + 1 if (S0[i, 1:6] >= 0).any() else -1 for i in range(n)]); print(A, "和 x2 筆數一致", chk, flush=True)
    for nm, k in (("I2 v1", np.zeros(n, int)), ("順勢突破 IB30", np.full(n, 6)), ("其他五個點（每天隨機挑一個有訊號的）", pick)):
        e0 = np.where(k >= 0, S0[np.arange(n), k], -1); bad = tot = 0
        for r in range(15):
            w = np.arange(r, n, 15); w = w[e0[w] >= 0]; m = {s: {c: v.copy() if v.dtype == float else v for c, v in RAW[s].items()} for s in RAW}
            for s in m:
                for i in w:
                    t = e0[i]; j = np.where(m[s]["dates"] == q0["g"].dates[i])[0]
                    if len(j) == 0: continue
                    j = j[0]
                    for c in ("open", "high", "low", "close", "volume"):
                        a0 = t + 1 if c == "open" else t; m[s][c][j, a0:] *= rng.uniform(.5, 1.5, 1440 - a0)
            qq = sig(A, B, m); S, Q = ev(qq, q0["vol"]); bb = w[(S[w, k[w]] != e0[w]) | (Q[w, k[w]] != Q0[w, k[w]])]
            for i in bb: DIAG.append(f"{A} {q0['g'].dates[i]} 規則 {k[i]}：進場 {e0[i]}→{S[i, k[i]]}；當天縮放倍數 {q0['F'][i]:.4f}→{qq['F'][i]:.4f}；另一商品 ADR {q0['e'].adr[q0['J'][i]]:.4f}→{qq['e'].adr[qq['J'][i]]:.4f}"); print(DIAG[-1], flush=True)
            del qq, m; gc.collect(); tot += len(w); bad += ((S[w, k[w]] != e0[w]) | (Q[w, k[w]] != Q0[w, k[w]])).sum()
        out.append(f"| {A} | {nm} | {tot} | {bad} |"); print(out[-1], flush=True)
open(os.path.join(ME, f"out_a1_{sys.argv[1]}.md"), "w").write("\n".join(out + ["", "改變的個案："] + DIAG) + "\n")
