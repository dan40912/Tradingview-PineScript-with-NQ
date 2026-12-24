"""U3 每筆都能看的檢定 vs 40／80／160。
登記寫「平移平均」，但平移後會超出 [−150, +55]，財富可能變負；改成調整各筆被抽到的機率（指數傾斜）到同樣的平均，範圍不變。跑結果前就改。"""
from common import *
from scipy.optimize import brentq
sx = six(); x = sx[sx.seg.isin(["S1", "S2", "S3"])].pts.to_numpy() - 2.4; s4 = sx[sx.seg == "S4"].sort_values(["date", "slot"]).pts.to_numpy() - 2.4
def tilt(x, m):
    w = lambda a: (lambda z: z / z.sum())(np.exp(a * (x - x.mean()) / 100))
    a = brentq(lambda a: (w(a) * x).sum() - m, -20, 20); return w(a)
LU = np.arange(1, 21) / 21 / 150; LD = np.arange(1, 21) / 21 / 48
def wealth(X, up=True):
    r = 1 + LU[None, None] * X[..., None] if up else 1 + LD[None, None] * (7 - X[..., None])
    return np.exp(np.cumsum(np.log(r), 1)).mean(2)
def first(b): return np.where(b.any(1), b.argmax(1) + 1, 10**6)
rng = np.random.default_rng(3); n, N = 320, 5000
out = [f"母體：六點 S1～S3 的 {len(x)} 筆，調整抽樣機率讓平均等於指定值；每種 {N:,} 次。「支持」＝宣布有優勢。", "| 真實每筆淨點 | 方法 | 80 筆前支持 | 160 筆前支持 | 320 筆前支持 | 160 筆前判定不行 | 支持時的中位筆數 |", "|---:|---|---:|---:|---:|---:|---:|"]
R = {}
for m in (0, 3, 7, 15):
    p = tilt(x, m); X = rng.choice(x, (N, n), p=p)
    cs = np.cumsum(X, 1); c2 = np.cumsum(X**2, 1); k = np.arange(1, n + 1); mu = cs / k; sd = np.sqrt(np.maximum(c2 / k - mu**2, 1e-9) * k / np.maximum(k - 1, 1)); t = mu / (sd / np.sqrt(k))
    o = np.full(N, 10**6); kill = np.full(N, 10**6)
    for c, b in ((40, 4.0), (80, 2.9), (160, 2.0)):
        live = (o > c) & (kill > c); o[live & (t[:, c-1] >= b)] = c
        if c >= 80: kill[live & (o > c) & (mu[:, c-1] <= 0)] = c
    e = first(wealth(X) >= 40); f = first(wealth(X, False) >= 20); ew = np.where(e < f, e, 10**6); fk = np.where(f < e, f, 10**6)
    for nm, a, b in (("現行 40／80／160", o, kill), ("e-value（隨時看）", ew, fk)):
        g = lambda z, c: f"{(z<=c).mean()*100:.1f}%"; md = np.median(a[a < 10**6]) if (a < 10**6).any() else np.nan
        out.append(f"| {m:+d} | {nm} | {g(a,80)} | {g(a,160)} | {g(a,320) if nm[0]=='e' else '—'} | {g(b,160)} | {md:.0f} |"); R[m, nm[0]] = (a <= 160).mean(), (a <= 320).mean()
ok = R[0, "e"][1] <= .025 and R[15, "e"][0] >= R[15, "現"][0]
out += ["", f"判定：{'採用' if ok else '不採用（檢定力不如現行）'}", ""]
for nm, z in (("S4 的 25 筆", s4), ("S1～S3 的 620 筆（示範，挑出來的資料不能當證據）", sx[sx.seg != 'S4'].sort_values(['date', 'slot']).pts.to_numpy() - 2.4)):
    u, d = wealth(z[None])[0], wealth(z[None], False)[0]; out.append(f"- {nm}：支持的財富 {u[-1]:.3g}（門檻 40）；「平均不到 +7」的財富 {d[-1]:.3g}（門檻 20）；平均 {z.mean():+.1f} 點")
for m in (3, 7, 15):
    p = tilt(x, m); s = np.sqrt((p * (x - m)**2).sum()); out.append(f"- 真實 {m:+d} 點、標準差 {s:.0f}：單次檢定（單尾 2.5%、八成把握）要 {((1.96+.84)*s/m)**2:.0f} 筆；六點每月約 18 筆 → 約 {((1.96+.84)*s/m)**2/18:.0f} 個月")
save("u3", out)
