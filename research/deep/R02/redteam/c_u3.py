"""攻擊 3：40／80／160 的誤判率是真的嗎、為什麼；e-value 有沒有被冤枉。"""
from rt2 import *
from scipy.optimize import brentq
sx = six(); sx = sx[sx.seg.isin(["S1", "S2", "S3"])].sort_values(["i", "slot"]); x = sx.pts.to_numpy() - 2.4; g = D.load("NQ"); ev = every(g); ev = ev[ev.seg.isin(["S1", "S2", "S3"])].reset_index(drop=True); xe = run(g, ev)[:, 0] - 2.4
def tilt(x, m):
    w = lambda a: (lambda z: z / z.sum())(np.exp(a * (x - x.mean()) / 100)); a = brentq(lambda a: (w(a) * x).sum() - m, -20, 20); return w(a)
rng = np.random.default_rng(7); LOOK, B0 = np.array([40, 80, 160]), (4.0, 2.9, 2.0)
def tstats(X):
    c, c2 = np.cumsum(X, 1)[:, LOOK - 1], np.cumsum(X**2, 1)[:, LOOK - 1]; mu = c / LOOK; return mu / np.sqrt(np.maximum((c2 / LOOK - mu**2) * LOOK / (LOOK - 1), 1e-9) / LOOK), mu
def rule(t, mu, b=B0, kill=True):
    a = t[:, 0] >= b[0]; dead = np.zeros(len(t), bool); ok = a.copy(); w = [a.mean()]
    for j in (1, 2):
        s = ~ok & ~dead & (t[:, j] >= b[j]); w.append(s.mean()); ok |= s
        if kill and j == 1: dead |= ~ok & (mu[:, j] <= 0)
    return ok.mean(), w
def skew(x, p): m = (p * x).sum(); s = np.sqrt((p * (x - m)**2).sum()); return s, (p * (x - m)**3).sum() / s**3
N = 200000; L = ["# 攻擊 3 40／80／160 的誤判率（真實平均＝0；每種 200,000 次，誤差 ±0.05 個百分點）", "| 每筆損益的形狀 | 標準差 | 偏斜 | 誤判率 | 其中第 40／80／160 筆 | 第 160 筆單次看 t ≥ 2.0 |", "|---|---:|---:|---:|---|---:|"]
def line(nm, X, sd=np.nan, sk=np.nan):
    t, mu = tstats(X); r, w = rule(t, mu); L.append(f"| {nm} | {sd:.0f} | {sk:+.2f} | {r*100:.2f}% | " + "／".join(f"{q*100:.2f}" for q in w) + f" | {(t[:,2]>=2).mean()*100:.2f}% |"); return t, mu
line("常態分布（設計時假設的）", rng.normal(0, 70, (N, 160)).astype(np.float32), 70, 0)
p0 = tilt(x, 0); H0 = rng.choice(x, (N, 160), p=p0); t0, m0 = line("六點、調整抽樣機率（U3 的做法）", H0, *skew(x, p0))
line("六點、整體平移到 0", rng.choice(x - x.mean(), (N, 160)), *skew(x, np.ones(len(x)) / len(x)))
pe = tilt(xe, 0); line("「每天都做」、調整抽樣機率", rng.choice(xe, (N, 160), p=pe), *skew(xe, pe))
i2 = (sx.pts[sx.kind == "I2"] - 2.4).to_numpy(); pi = tilt(i2, 0); line("只有 I2（驗收流程真正管的規則）、調整抽樣機率", rng.choice(i2, (N, 160), p=pi), *skew(i2, pi)); z = -(x - (p0 * x).sum()); line("把六點左右翻轉（偏斜變正）", rng.choice(z, (N, 160), p=p0), *skew(z, p0))
# 同一天的單會一起輸贏：以天為單位抽
dd = [q.to_numpy() - 2.4 for _, q in sx.groupby("i").pts]; dw = np.array([len(q) for q in dd])
def daydraw(m, N):
    f = lambda a: (lambda z: z / z.sum())(np.array([np.exp(a * q.sum() / 100) for q in dd])); a = brentq(lambda a: sum(w * q.sum() for w, q in zip(f(a), dd)) / (f(a) * dw).sum() - m, -5, 5); pd_ = f(a); X = np.empty((N, 160))
    K = rng.choice(len(dd), (N, 160), p=pd_)
    for r in range(N): X[r] = np.concatenate([dd[k] for k in K[r, :160]])[:160]
    return X
Xd = daydraw(0, 40000); line("六點、整天一起抽（同一天的單一起輸贏）", Xd)
# 校正門檻
lab = lambda b: "／".join(f"{q:.2f}" for q in b); L += ["", "## 怎麼補到 2.5%"]
for c in np.arange(0, .61, .02):
    b = (4.0 + c, 2.9 + c, 2.0 + c)
    if rule(t0, m0, b)[0] <= .025: break
L.append(f"- 三個門檻各加 {c:.2f}（{lab(b)}）→ 誤判率 {rule(t0, m0, b)[0]*100:.2f}%"); td, md_ = tstats(Xd); BC = b
for c in np.arange(0, .81, .02):
    bd = (4.0 + c, 2.9 + c, 2.0 + c)
    if rule(td, md_, bd)[0] <= .025: break
L.append(f"- 若連「同一天一起輸贏」也算進去，要加 {c:.2f}（{lab(bd)}）")
# e-value：λ 選法、最佳可能
M = 20000
def ew(X, lam, wt=None):       # 混合財富
    lw = np.stack([np.cumsum(np.log1p(l * X), 1) for l in lam], 2); wt = np.ones(len(lam)) / len(lam) if wt is None else wt; return (np.exp(lw) * wt).sum(2)
hit = lambda W, c, n: (np.maximum.accumulate(W[:, :n], 1)[:, -1] >= c).mean()
XX = {m: rng.choice(x, (M, 320), p=tilt(x, m)) for m in (0, 7, 15)}; LU = np.arange(1, 21) / 21 / 150; p15, p7 = tilt(x, 15), tilt(x, 7)
def lr(X, p): r = np.log(p / p0); o = np.argsort(x); v = pd.Series(r, x).groupby(level=0).first(); return np.exp(np.cumsum(v.reindex(X.ravel()).to_numpy().reshape(X.shape), 1))
opt = lambda p: brentq(lambda l: (p * x / (1 + l * x)).sum(), 1e-6, 1 / 150 - 1e-6)
R = {}
R["現行 4.0／2.9／2.0"] = [rule(*tstats(XX[m][:, :160]))[0] for m in (0, 7, 15)] + [np.nan] * 2; R[f"現行、門檻補正 {lab(BC)}"] = [rule(*tstats(XX[m][:, :160]), BC)[0] for m in (0, 7, 15)] + [np.nan] * 2
E = {"U3 的做法（λ 20 個平均）": lambda X: ew(X, LU), f"λ 固定在 +15 的最佳值 {opt(p15)*150:.2f}/150": lambda X: ew(X, [opt(p15)]), f"λ 固定在 +7 的最佳值 {opt(p7)*150:.2f}/150": lambda X: ew(X, [opt(p7)]), "λ 只用低的一半平均": lambda X: ew(X, LU[:10]), "理論上限：已知真實是 +15 的概似比": lambda X: lr(X, p15), "已知真實是 +7 的概似比": lambda X: lr(X, p7)}
for nm, f in E.items():
    WW = {m: f(XX[m]) for m in XX}; R[nm] = [hit(WW[0], 40, 160), hit(WW[7], 40, 160), hit(WW[15], 40, 160), hit(WW[0], 40, 320), hit(WW[15], 40, 320)]
    q = np.sort(np.maximum.accumulate(WW[0][:, :160], 1)[:, -1]); c = q[int(.975 * M)]; R[nm + f"，門檻用模擬校正成 {c:.0f}（只看到 160 筆）"] = [hit(WW[0], c, 160), hit(WW[7], c, 160), hit(WW[15], c, 160), np.nan, np.nan]
L += ["", "## e-value 換 λ、和誤判率一樣時比（六點的形狀；每種 20,000 次；160 筆前宣布支持的比例）", "| 方法 | 沒有優勢（誤判） | 真實 +7 | 真實 +15 | 320 筆：誤判 | 320 筆：+15 |", "|---|---:|---:|---:|---:|---:|"] + [f"| {k} | " + " | ".join("—" if np.isnan(q) else f"{q*100:.1f}%" for q in v) + " |" for k, v in R.items()]
md("out_c.md", L)
# 補：真正的規則還要求「配對差 > 0」；沒有優勢的世界其實是扣成本後 −2.4，不是 0
ed = ((sx.pts - sx.rev) / 2).to_numpy(); k = rng.choice(len(x), (N, 160), p=p0); X, Ed = x[k], ed[k]; t, mu = tstats(X); em = np.cumsum(Ed, 1)[:, LOOK - 1]; r0 = rule(t, mu)[0]; r1 = rule(np.where(em > 0, t, -9), mu)[0]
p_ = tilt(x, -2.4); r2 = rule(*tstats(rng.choice(x, (N, 160), p=p_)))[0]; L += ["", f"- 補上「配對差 > 0」這個條件（U3 漏了）：誤判率 {r0*100:.2f}% → {r1*100:.2f}%", f"- 真正「完全沒有優勢」是扣成本後 −2.4 點：誤判率 {r2*100:.2f}%（0 點是最壞的邊界）"]
md("out_c.md", L)
