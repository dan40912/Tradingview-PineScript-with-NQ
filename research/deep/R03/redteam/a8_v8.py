"""次要攻擊：V8 的標準合不合理。同一套模擬加到 6 萬次（2 核約 3 分鐘）、逐條看卡在哪、放寬門檻、理論上限。"""
import os, sys
ME = HERE = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(HERE, "..", "v8.py")).read().replace("os.path.dirname(os.path.abspath(__file__))", repr(os.path.join(HERE, "..")))
src = src[:src.index("R = {(b, d, t)")].replace(", cache=True", "").replace("cache=True", ""); exec(src)                                       # 只借用函式和世界，不跑也不寫原本的輸出
n = int(os.environ.get("N2", 60000)); KS = [(b, d, t) for b in (2, 3, 4, 5, 6) for d in range(3) for t in range(3)]; cur = (4, 1, 0); nm = lambda k: f"{k[0]} 口、{DM[k[1]]}、{TM[k[2]]}"
R = {k: {w: mc(*k, p0, r[:, 2], r[:, 3], CP[w], n, 1000 * i).mean(0) for i, w in enumerate(W4)} for k in KS}; c = R[cur]
def chk(z): return dict(a=100 * (z["+7"][0] - c["+7"][0]), b=100 * (z["−2.4"][2] - c["−2.4"][2]), c=c["−2.4"][3] - z["−2.4"][3], d=100 * (z["+15"][0] - c["+15"][0]), o=100 * (z["−2.4"][1] - c["−2.4"][1]), p=100 * (z["+7"][2] - c["+7"][2]), q=100 * (z["+3"][0] - c["+3"][0]))
Q = {k: chk(R[k]) for k in KS if k != cur}; use = lambda A, B=5, C=100, D_=-2: [k for k in Q if Q[k]["a"] > A and Q[k]["b"] <= B and Q[k]["c"] <= C and Q[k]["d"] >= D_]
out = [f"{n:,} 次模擬（登記版 20,000 次）；模擬誤差約 ±{100*2*(.25/n*2)**.5:.1f} 個百分點", "", f"照登記標準可用：{len(use(5))} 種。逐條單獨看符合幾種（共 44 種）：①+7 過關多 5 點以上 {sum(q['a'] > 5 for q in Q.values())}；②沒優勢時實質出局不多超過 5 點 {sum(q['b'] <= 5 for q in Q.values())}；③沒優勢時不多賠超過 $100 {sum(q['c'] <= 100 for q in Q.values())}；④+15 過關不少於 −2 點 {sum(q['d'] >= -2 for q in Q.values())}", f"①放寬成 4 點：{'、'.join(map(nm, use(4))) or '無'}；3 點：{'、'.join(map(nm, use(3))) or '無'}；2 點：{'、'.join(map(nm, use(2))) or '無'}", "", "| 規則（和現行 4 口的差；過關率、出局率都是百分點） | +7 過關 | +3 過關 | +15 過關 | 沒優勢：實質出局 | 沒優勢：真出局 | 沒優勢：多賠 | +7：實質出局 |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
for k in sorted(Q, key=lambda k: -Q[k]["a"])[:14]: q = Q[k]; out.append(f"| {nm(k)} | {q['a']:+.1f} | {q['q']:+.1f} | {q['d']:+.1f} | {q['b']:+.1f} | {q['o']:+.1f} | ${q['c']:+,.0f} | {q['p']:+.1f} |")
out += ["", "現行 4 口：" + "；".join(f"{w} 過關 {100*v[0]:.1f}%、真出局 {100*v[1]:.1f}%、實質出局 {100*v[2]:.1f}%、平均 {v[3]:+,.0f}、{v[4]:.0f} 筆" for w, v in c.items())]
# 種子：登記版的 20,000 次換 10 組種子，「可用」的數目會不會變
S = []
for s in range(1, 9):
    f = {k: {w: mc(*k, p0, r[:, 2], r[:, 3], CP[w], 20000, 10**6 * s + 1000 * i).mean(0) for i, w in enumerate(W4)} for k in [cur] + sorted(Q, key=lambda k: -Q[k]["a"])[:10]}; z0 = f[cur]; S.append([nm(k) for k in f if k != cur and f[k]["+7"][0] - z0["+7"][0] > .05 and f[k]["−2.4"][2] - z0["−2.4"][2] <= .05 and z0["−2.4"][3] - f[k]["−2.4"][3] <= 100 and f[k]["+15"][0] >= z0["+15"][0] - .02])
out += ["", f"用登記的 20,000 次、換 8 組種子：可用的種數 {[len(x) for x in S]}；出現過的 {sorted({y for x in S for y in x}) or '無'}"]
open(os.path.join(ME, "out_a8.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
