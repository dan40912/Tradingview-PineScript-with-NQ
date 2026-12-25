"""攻擊 6：Y4 的機率。(1) 對帳 (2) 加密三項算成三個獨立市場 → 改成同一個市場、用逐日資料算出的相關 (3) 拿掉 Y1C (4) 事前看法、市場差異 (5) 帳戶結果有沒有真的除以波動倍數。"""
import sys; sys.argv = ["b8", "none"]
from b7_y3 import *
from rt5 import load, D as D2, dif
from scipy.stats import norm
T = load(); E = [T[T.era == e] for e in ("R4", "Y1A", "Y1B")]; days = sorted(set(T.date)); Z = []
for q in E: m = q.x.mean(); Z.append((q.x - m).groupby(q.date).sum().reindex(days).fillna(0).to_numpy() / len(q))
Z = np.array(Z); V = Z @ Z.T; se = np.sqrt(np.diag(V)); cor = V / np.outer(se, se); o = [f"逐日資料算出的標準誤：第 4 輪 {se[0]:.1f}、Y1A {se[1]:.1f}、Y1B {se[2]:.1f}；第 4 輪和 Y1B 的相關 {cor[0,2]:.2f}；Y1A 和其他兩項不同日期，相關 0。所以「三項彼此相關、都乘 1.5」只對第 4 輪和 Y1B 有一點道理，Y1A 不需要乘", ""]
G = group(every(g), SEG); G6 = group(six(), SEG); nets = np.arange(-16, 25, 1.0); acc = {k: np.array([go(H, one, 4, uv, "fix", m, 10000) for m in nets]) for k, H, one, uv in (("甲", G, True, True), ("乙", G, True, False), ("甲6", G6, False, True))}
def joint(y, S, cls, nq, tau, tin, pm, ps):
    """μ~N(pm,ps²)；市場類別 c：δ_c＝μ＋N(0,τ²)；同類別的每一項再＋N(0,tin²)；NQ 是另一個類別。回傳 δ_NQ 後驗。"""
    n = len(y); C = np.full((n, n), ps * ps) + tau**2 * np.equal.outer(cls, cls) + tin**2 * np.eye(n) + S; Y = np.r_[y, nq[0]]; K = np.zeros((n + 1, n + 1)); K[:n, :n] = C; K[n, :n] = K[:n, n] = ps * ps; K[n, n] = ps * ps + tau**2 + nq[1]**2; k = np.r_[np.full(n, ps * ps), ps * ps + tau**2]; A = np.linalg.solve(K, Y - pm); return pm + k @ A, np.sqrt(ps * ps + tau**2 - k @ np.linalg.solve(K, k))
def row(lab, m, s): w = norm.pdf(nets, m - 2.4, s); w /= w.sum(); a, b, c = (w @ acc[k] for k in ("甲", "乙", "甲6")); o.append(f"| {lab} | {m:+.1f} ± {s:.1f} | {100*norm.sf(2.4,m,s):.0f}% | {100*norm.sf(5.4,m,s):.0f}% | {100*a[0]:.0f}%／{100*a[2]:.0f}% | {100*b[0]:.0f}%／{100*b[2]:.0f}% |")
o += ["| 情況 | δ_NQ | P(扣成本賺錢) | P(淨 > +3) | 現行公式（÷倍數）：過關／實質出局 | 固定 4 口不除：過關／實質出局 |", "|---|---:|---:|---:|---:|---:|"]
c15 = np.diag([(3.2*1.5)**2, (3.1/1.09*1.5)**2, (.8/.37*1.5)**2, (2.1/.57)**2]); y0 = np.array([6.6, 3.1, -.8, -2.1]); sepm = np.array(["a", "b", "c", "d"]); cr = np.array(["c", "c", "c", "s"]); S = np.zeros((4, 4)); S[:3, :3] = V; S[3, 3] = 3.68**2; ya = np.array([6.6, 2.6, -.5, -2.1])
row("對帳：主程式的寫法", *joint(y0, c15, sepm, (1.8, 5), 4, 0, 0, 5))
row("標準誤用實際值＋相關，仍當三個獨立市場", *joint(y0, S, sepm, (1.8, 5), 4, 0, 0, 5))
row("**加密算同一個市場（市場差異 4、幣種差異 3），標準誤用實際值**", *joint(y0, S, cr, (1.8, 5), 4, 3, 0, 5))
row("　同上，三項都用 36 種算法平均（+6.6、+2.6、−0.5）", *joint(ya, S, cr, (1.8, 5), 4, 3, 0, 5))
row("　同上，拿掉 Y1C（只當參考）", *joint(ya[:3], S[:3, :3], cr[:3], (1.8, 5), 4, 3, 0, 5))
row("　同上，只看 BTC、ETH 2017～2026（+5.1 ± 2.7）", *joint(np.array([5.1]), np.array([[2.7**2]]), np.array(["c"]), (1.8, 5), 4, 0, 0, 5))
row("　NQ 只扣一半運氣（+6.0）", *joint(ya, S, cr, (6.0, 5), 4, 3, 0, 5))
row("　NQ 不扣運氣（+10.3）", *joint(ya, S, cr, (10.3, 5), 4, 3, 0, 5))
row("　事前看法比較懷疑（±2）、市場差異 2", *joint(ya, S, cr, (1.8, 5), 2, 2, 0, 2))
row("　事前看法 ±5、市場差異 8", *joint(ya, S, cr, (1.8, 5), 8, 3, 0, 5))
row("　完全不看 NQ 以外的資料", *joint(np.zeros(1), np.array([[1e8]]), np.array(["c"]), (1.8, 5), 4, 0, 0, 5))
o += ["", "確定的世界（每天隨機一筆、20 天一塊、10,000 次）：過關／實質出局", "| 每筆淨點 | 現行（÷倍數） | 固定 4 口 | 六個點、現行 |", "|---:|---:|---:|---:|"] + [f"| {n:+.0f} | " + " | ".join(f"{100*acc[k][int(n+16)][0]:.0f}%／{100*acc[k][int(n+16)][2]:.0f}%" for k in ("甲", "乙", "甲6")) + " |" for n in (-2, 0, 3, 7)]
o += ["", "同樣的錯在第 4 輪 X8／STATE（「六個點用現行口數：過關約 14%、實質出局約 74%」，δ ＝ +2.1 ± 1.9），改成真的除以倍數：", "| 情況 | δ | P(扣成本賺錢) | P(淨 > +3) | 現行公式 | 固定 4 口 |", "|---|---:|---:|---:|---:|---:|"]; row("六個點（X8 中性）", 2.1, 1.9); w = norm.pdf(nets, -.3, 1.9); w /= w.sum(); z = w @ acc["甲6"]; o.append(f"（用六個點自己的日子順序：過關 {100*z[0]:.0f}%、實質出局 {100*z[2]:.0f}%）")
out("out_b8.md", o)
