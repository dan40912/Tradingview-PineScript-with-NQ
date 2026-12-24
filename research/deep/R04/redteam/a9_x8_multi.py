"""次要攻擊：X8 的機率在不同合理假設下的範圍；多重檢定（這輪 9 題，正常運氣會有幾個）。"""
from rt4 import *
from scipy.stats import norm
from scipy.optimize import minimize
R1 = os.path.join(HERE, "..", "..", "R01"); o = np.load(os.path.join(R1, "t7_raw.npy")).sum(2); n = o[0, :, 0]; m = o[0, :, 2] / np.maximum(n, 1); f = o[1:, :, 2] / np.maximum(o[1:, :, 0], 1); src = open(os.path.join(R1, "t7.py")).read(); ns = {"LV": ["VAL", "VAH", "POC", "前日高", "前日低", "前日收", "夜盤高", "夜盤低"]}; exec(src[src.index("NAME = ["):src.index("@njit")], ns); NAME = ns["NAME"]
SD = 61.0; se = SD / np.sqrt(np.maximum(n, 1)); k = n >= 30; six = ["I2多", "I2空", "早盤前日高空+VWAP", "早盤前日低多+VWAP", "早盤夜盤低多+ES", "亞洲前日低多+ES", "亞洲VAL多+ES"]; ix = [NAME.index(s) for s in six]; out = ["## 六點：不扣運氣、改用「整個家族一起縮」", f"家族 {k.sum()} 個組合（≥30 筆）方向優勢平均 {np.average(m[k], weights=n[k]):+.1f}；這 7 個（六點拆多空）合併 {np.average(m[ix], weights=n[ix]):+.1f}（{int(n[ix].sum())} 筆）"]
def fit(x, s): r = minimize(lambda p: .5 * np.sum(np.log(np.exp(2 * p[1]) + s**2) + (x - p[0])**2 / (np.exp(2 * p[1]) + s**2)), [x.mean(), 0.5], method="Nelder-Mead"); return r.x[0], np.exp(r.x[1])
mu, tau = fit(m[k], se[k]); ft = np.array([fit(q[k], se[k])[1] for q in f[:200]]); out.append(f"真價位家族的離散程度 τ＝{tau:.1f}（平均 {mu:+.1f}）；假價位家族同樣算 τ 平均 {ft.mean():.1f}（5%～95% {np.quantile(ft, .05):.1f}～{np.quantile(ft, .95):.1f}），贏過 {(ft < tau).mean()*100:.0f}% 的假家族")
def pooled(t0): w = t0**2 / (t0**2 + se[ix]**2); pm = mu + w * (m[ix] - mu); pv = w * se[ix]**2; a = n[ix] / n[ix].sum(); return (a * pm).sum(), np.sqrt((a**2 * pv).sum() + 1.0)     # +1：家族平均本身的誤差
C = np.load(os.path.join(W, "cache", "x2_pool.npy")); ev = pd.read_csv(os.path.join(R1, "events.csv.gz")); s4 = ev[ev.seg == "S4"]; s4m, s4n = ((s4.pts - s4.rev) / 2).mean(), len(s4)
def post(m0, s0, l): w = 1 / s0**2 + sum(1 / s**2 for _, s in l); a = m0 / s0**2 + sum(x / s**2 for x, s in l); return a / w, w**-.5
P = lambda p, c=2.4: 100 * (1 - norm.cdf((c - p[0]) / p[1])); S4 = (s4m, SD / np.sqrt(s4n)); out += ["", "## 六點「真的賺錢」（方向優勢 > 2.4）的機率", "| 假設 | 只用 NQ | 加加密貨幣 1/4 份量 | 加加密貨幣全份量 |", "|---|---:|---:|---:|"]
def row(nm, m0, s0, l, c=C[0]): r = [post(m0, s0, l + x) for x in ([], [(c[0], 2 * c[1])], [(c[0], c[1])])]; out.append(f"| {nm} | " + " | ".join(f"{P(q):.0f}%（{q[0]:+.1f}±{q[1]:.1f}）" for q in r) + " |"); return [P(q) for q in r]
A = []
for t0 in (2, 5, 10): A += row(f"登記版，事前 ±{t0}", 0, t0, [(3.0, 2.5), S4])
A += row("登記版，事前 ±5，但運氣那 8.5 點本身也有誤差（標準誤 2.5 → 2.9）", 0, 5, [(3.0, 2.9), S4]); A += row("不扣運氣、只用事前 ±5 縮（扣運氣又縮等於罰兩次）", 0, 5, [(11.56, 2.5), S4]); A += row("不扣運氣、只用事前 ±2 縮", 0, 2, [(11.56, 2.5), S4])
q = pooled(tau); A += row(f"家族一起縮（τ＝{tau:.1f}）", *q, [S4]); q = pooled(max(tau / 2, .5)); A += row(f"家族一起縮，τ 減半", *q, [S4]); A += row("先挑後考（S1 挑、之後考：−0.65）當證據，事前 ±5", 0, 5, [(-0.65, 3.5), S4]); out.append(f"\n範圍 {min(A):.0f}%～{max(A):.0f}%；中間一半的假設落在 {np.quantile(A, .25):.0f}%～{np.quantile(A, .75):.0f}%，中位 {np.median(A):.0f}%")
out += ["", "## 順勢突破 IB30（X8 只放了加密貨幣那個好結果；X3b、X4 沒放）", "| 假設 | 只用 NQ | 加加密貨幣 1/4 份量 | 加加密貨幣全份量 |", "|---|---:|---:|---:|"]; b4 = (-51.06, 65 / np.sqrt(8)); B = []
for t0 in (2, 5, 10): B += row(f"登記版，事前 ±{t0}", 0, t0, [(9.6, 6), b4], C[2])
xb, x4 = (-0.63 * 2.552, 2 * .63 / .29 * 2.552 / 1), (0.5 / 110 * 255.2, 2 * (0.5 / .44) / 110 * 255.2); B += row("事前 ±5，把 X3b、X4（減對照）也各放 1/4 份量", 0, 5, [(9.6, 6), b4, xb, x4], C[2]); out.append(f"\n範圍 {min(B):.0f}%～{max(B):.0f}%，中位 {np.median(B):.0f}%")
out += ["", "## I2 v1", "| 假設 | 只用 NQ | 加加密貨幣 1/4 份量 | 加加密貨幣全份量 |", "|---|---:|---:|---:|"]; I = []
for t0 in (2, 5, 10): I += row(f"X8 事後版，事前 ±{t0}", 0, t0, [(1.8, 5)], C[1])
I += row("事前 ±5，加密貨幣改用 36 種定義的平均 +6.6", 0, 5, [(1.8, 5)], np.array([6.6, 3.2])); out.append(f"\n範圍 {min(I):.0f}%～{max(I):.0f}%，中位 {np.median(I):.0f}%")
# 多重檢定
Z = [np.load(os.path.join(W, "cache", f"x2_{s}.npz"))["tot"] for s in ("BTC", "ETH")]; X = np.load(os.path.join(W, "cache", "x1.npz")); rate = {}
def fp(v, se_): v = v[1:]; p = np.array([(v >= x).mean() for x in v]); return ((v / se_ >= 2) & (p <= .05)).mean()
for nm, ks, sx in (("X2 六點", range(6), C[0][1]), ("X2 I2 v1", [0], C[1][1]), ("X2 IB30", [6], C[2][1])): s = sum(z[:, list(ks)].sum(1) for z in Z); rate[nm] = fp(s[:, 2] / s[:, 0], sx)
S, N_ = X["S"][:, :, :, :, :, 0, 1].reshape(1001, -1).sum(1), X["CN"][:, :, :, :, :, 0, 1].reshape(1001, -1).sum(1); rate["X1"] = fp(S / N_, 1.73 / 1.90); rate["X3a"] = .02; r = np.random.default_rng(0)
def nwsize(L, rho, T=2400, K=4000):                        # 沒有優勢時 Newey-West t≥2 的比例
    c = 0
    for _ in range(K):
        u = r.normal(size=T); u -= u.mean(); F = np.abs(np.fft.rfft(u, 2 * T))**2; ac = np.fft.irfft(F)[:L + 1] / T; v = ac[0] + 2 * ((1 - np.arange(1, L + 1) / (L + 1)) * ac[1:]).sum(); c += r.normal() * 1 / np.sqrt(max(v, 1e-9)) >= 2
    return c / K
rate["X5"] = nwsize(126, 0); rate["X6"] = nwsize(5, 0, 1750); rate["X3b"] = rate["X4"] = 1 - norm.cdf(2); tot = sum(rate.values()); sim = (r.random((200000, 9)) < np.array(list(rate.values()))).sum(1)
out += ["", "## 多重檢定", "完全沒有優勢時，每一題判到「弱支持」以上的機率（還沒扣前後兩半同方向，實際略低）：" + "、".join(f"{k} {100*v:.1f}%" for k, v in rate.items()), f"9 題合計正常運氣平均 {tot:.2f} 個；≥1 個 {100*(sim >= 1).mean():.0f}%、≥2 個 {100*(sim >= 2).mean():.1f}%、≥3 個 {100*(sim >= 3).mean():.2f}%（當成互相獨立）", f"四輪約 29 個方向題，光看 t≥2，正常運氣約 {29*(1-norm.cdf(2)):.1f} 個", "I2 v1：t 2.80 單尾 p " + f"{1-norm.cdf(2.80):.4f}，乘 9 ＝ {9*(1-norm.cdf(2.80)):.3f}、乘 29 ＝ {29*(1-norm.cdf(2.80)):.3f}；假價位 p 0.022 乘 5 個有假價位的題目 ＝ 0.11；IB30：t 3.38 乘 29 ＝ {29*(1-norm.cdf(3.38)):.3f}，假價位 p 0.033 乘 5 ＝ 0.17；X6：t 4.44 乘 29 ＝ {29*(1-norm.cdf(4.44)):.5f}"]
g = grid("BTC"); out += ["", f"I2 v1 要多少筆才驗得出來（單尾 2.5%、檢定力 80%、每筆標準差 64）：真實優勢 +9 → {((1.96+.84)*64/9)**2:.0f} 筆；+6.6 → {((1.96+.84)*64/6.6)**2:.0f} 筆；NQ 每年約 58 筆，加密貨幣兩個商品每年約 {392/6.35:.0f} 筆"]
save("out_a9.md", out)
