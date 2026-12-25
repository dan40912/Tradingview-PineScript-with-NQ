"""第 5 輪獨立核對：共用引擎。全部用「連續分鐘陣列＋起點位置」，09:30 的位置＝s0，前一段的起點＝p0。
不看 R05 主程式；價值區、訊號、出場、t 值都自己寫。"""
import os, sys
os.environ.setdefault("NUMBA_NUM_THREADS", "2")
import numpy as np, pandas as pd, numba as nb
W = os.environ["W"]; HERE = os.path.dirname(os.path.abspath(__file__)); DEEP = os.path.join(HERE, "..", "..")
CACHE = os.path.join(W, "cache", "v5"); os.makedirs(CACHE, exist_ok=True)
COINS = "BTC ETH BNB XRP LTC ADA SOL DOGE LINK TRX".split(); D0 = pd.Timestamp("2017-08-01"); REFV = 255.2; COST = 2.4

def spy_days():
    d = pd.read_csv(os.path.join(DEEP, "daily", "SPY_adj.csv.gz"))["date"].astype(str)
    return sorted(set(d[d >= "2017-08-01"]) | {"2026-12-23"})          # 檔案只到 12-22；12-23（週三）美股有開，自己補

def coin(s):
    z = np.load(f"{W}/coins/{s}.npz"); return tuple(z[k] for k in ("open", "high", "low", "close", "volume"))

def didx(days): return ((pd.to_datetime(list(days)) - D0).days.to_numpy()).astype(np.int64)

@nb.njit(cache=True)
def value_area(h, l, v, a, b, w, frac=0.70):
    """a..b-1 每根的量平均攤到它碰到的每一格（格寬 w），從最大格往外長，比上下各一格，大的先；一樣大往下。回傳 (VAL, VAH)。"""
    lo, hi = np.inf, -np.inf
    for i in range(a, b):
        if v[i] == v[i] and h[i] == h[i]:
            lo = min(lo, l[i]); hi = max(hi, h[i])
    if not (hi >= lo) or not (w > 0): return np.nan, np.nan
    k0 = int(np.floor(lo / w)); n = int(np.floor(hi / w)) - k0 + 1; p = np.zeros(n); tot = 0.0
    for i in range(a, b):
        if v[i] == v[i] and h[i] == h[i]:
            x = int(np.floor(l[i] / w)) - k0; y = int(np.floor(h[i] / w)) - k0; q = v[i] / (y - x + 1); tot += v[i]
            for k in range(x, y + 1): p[k] += q
    m = 0
    for k in range(n):
        if p[k] > p[m]: m = k
    d = u = m; acc = p[m]
    while acc < frac * tot:
        if d == 0 and u == n - 1: break
        up = p[u + 1] if u < n - 1 else -1.0; dn = p[d - 1] if d > 0 else -1.0
        if up > dn: u += 1; acc += up
        else: d -= 1; acc += dn
    return (k0 + d) * w, (k0 + u + 1) * w

@nb.njit(cache=True)
def day_range(h, l, a, b):
    hi, lo = -np.inf, np.inf
    for i in range(a, b):
        if h[i] == h[i]: hi = max(hi, h[i]); lo = min(lo, l[i])
    return hi - lo if hi >= lo else np.nan

@nb.njit(cache=True)
def last_in(c, a, b):
    for i in range(b - 1, a - 1, -1):
        if c[i] == c[i]: return i
    return -1

@nb.njit(cache=True)
def trade(o, h, l, c, e, end, d, tp, sl):
    """進場價 o[e]；同一根先算止損；end（含）那根收盤平倉。回傳 (點數, 出場位置)。"""
    p = o[e]; x = p; j = e
    for i in range(e, end + 1):
        if c[i] != c[i]: continue
        up = h[i] - p; dn = p - l[i]; adv = dn if d > 0 else up; fav = up if d > 0 else dn
        if adv >= sl: return -sl, i
        if fav >= tp: return tp, i
        x = c[i]; j = i
    return d * (x - p), j

@nb.njit(cache=True)
def jump(c, e, bar):
    """進場前 30 分鐘內，相隔 5 分鐘收盤的最大變動（bar＝一根幾分鐘）。"""
    n = 30 // bar; g = 5 // bar; k = np.empty(n); m = 0; r = 0.0
    for i in range(max(0, e - n), e):
        if c[i] == c[i]: k[m] = c[i]; m += 1
    for i in range(m - g): r = max(r, abs(k[i + g] - k[i]))
    return r

@nb.njit(cache=True)
def i2(o, h, l, c, s0, val, vah, f, bar, strict, usej=True):
    """I2 v1。s0＝09:30 那根的位置，f＝255.2÷ADR。strict＝5 分 K 收盤只認最後一分鐘有成交（exam.py 寫法）。
    回傳 (進場相對分鐘 or -1, 方向, 做的點數, 反做的點數)，點數已換成 ADR 255.2 的單位。"""
    op = o[s0]
    if not (op == op and val == val and f == f): return -1, 0, 0.0, 0.0
    d = -1 if op > vah else (1 if op < val else 0)
    if d == 0: return -1, 0, 0.0, 0.0
    n5 = 5 // bar; cnt = 0; e = -1
    for k in range(24):                                      # 09:30～11:29 共 24 根 5 分 K
        a = s0 + k * n5; b = a + n5; x = np.nan
        for i in range(b - 1, a - 1, -1):
            if c[i] == c[i]: x = c[i]; break
            if strict: break
        cnt = cnt + 1 if (x == x and val <= x <= vah) else 0
        if cnt >= 2:
            m = (k + 1) * 5
            if 28 <= m <= 32: return -1, 0, 0.0, 0.0
            e = b; break
    if e < 0: return -1, 0, 0.0, 0.0
    end = s0 + 180 // bar - 1
    lim = e + 60 // bar
    while e <= lim and o[e] != o[e]: e += 1
    if e > lim or e > end: return -1, 0, 0.0, 0.0
    if usej and jump(c, e, bar) * f >= 250: return -1, 0, 0.0, 0.0
    a, _ = trade(o, h, l, c, e, end, d, 55.0 / f, 145.0 / f); b, _ = trade(o, h, l, c, e, end, -d, 55.0 / f, 145.0 / f)
    return (e - s0) * bar, d, a * f, b * f

def ct(x, day):
    """每筆等重的平均，標準誤以日期為群。回傳 平均, 標準誤, t, 筆, 群數。"""
    x = np.asarray(x, float); _, g = np.unique(np.asarray(day), return_inverse=True); G = g.max() + 1; N = len(x); m = x.mean()
    r = np.bincount(g, x - m); se = np.sqrt((r**2).sum() * G / (G - 1)) / N
    return m, se, m / se, N, G

def cdiff(x, day, z):
    """兩組平均差（z=1 減 z=0），標準誤以日期為群（同一天可以同時有兩組）。"""
    x = np.asarray(x, float); z = np.asarray(z).astype(bool); _, g = np.unique(np.asarray(day), return_inverse=True); G = g.max() + 1
    a, b = x[z].mean(), x[~z].mean(); inf = np.where(z, (x - a) / z.sum(), -(x - b) / (~z).sum()); r = np.bincount(g, inf)
    se = np.sqrt((r**2).sum() * G / (G - 1)); return a - b, se, (a - b) / se

def verdict(m, se, net, p=None):
    """登記的門檻：成功 t≥2、p≤0.05、淨點>0；失敗 優勢≤0 或 95% 上限<4。"""
    if m <= 0 or m + 1.96 * se < 4: return "失敗"
    if m / se >= 2 and (p is None or p <= .05) and net > 0: return "成功"
    return "還不夠"

def adr10(r, ok):
    """每天前 10 個合格日的平均振幅（不含當天）。"""
    out = np.full(len(r), np.nan); h = []
    for i in range(len(r)):
        if len(h) >= 10: out[i] = np.mean(h[-10:])
        if ok[i] and np.isfinite(r[i]): h.append(r[i])
    return out

class Mkt:
    """一個幣、一串日子、一個「開盤時鐘」。日子要照時間排好，前一天＝這串日子裡的前一個。"""
    def __init__(self, arr, days, clock=570, binw=5.0, va_adr="use"):
        self.o, self.h, self.l, self.c, self.v = arr; self.days = np.array(days); self.s0 = didx(days) * 1440 + clock; n = len(days); N = len(self.c)
        self.s0 = np.where(self.s0 + 390 <= N, self.s0, N - 390); s = self.s0
        self.rng = np.array([day_range(self.h, self.l, a, a + 390) for a in s]); self.last = np.array([last_in(self.c, a, a + 390) - a for a in s])
        self.has = self.last >= 0; full = self.last > 209; self.adr = adr10(self.rng, full); self.full = full
        self.prev = np.full(n, -1); j = -1
        for i in range(n):
            self.prev[i] = j
            if self.has[i]: j = i
        self.val = np.full(n, np.nan); self.vah = np.full(n, np.nan); self.pc = np.full(n, np.nan)
        for i in range(n):
            j = self.prev[i]; a = self.adr[i] if va_adr == "use" else (self.adr[j] if j >= 0 else np.nan)
            if j >= 0 and np.isfinite(a):
                self.val[i], self.vah[i] = value_area(self.h, self.l, self.v, s[j], s[j] + 390, binw * a / REFV); self.pc[i] = self.c[s[j] + self.last[j]]
        self.f = REFV / self.adr; self.op = self.o[s]
    def run(self, strict=True, usej=True, sel=None):
        R = []
        for i in range(len(self.days)):
            if not self.full[i] or not np.isfinite(self.f[i]) or (sel is not None and not sel[i]): continue
            e, d, a, b = i2(self.o, self.h, self.l, self.c, self.s0[i], self.val[i], self.vah[i], self.f[i], 1, strict, usej)
            if e >= 0: R.append((i, self.days[i], e, d, a, b))
        t = pd.DataFrame(R, columns=["i", "date", "e", "d", "pts", "rev"]); t["net"] = t.pts - COST; t["edge"] = (t.pts - t.rev) / 2; return t

def show(name, t, p=None, extra=""):
    m, se, tt, n, G = ct(t.edge, t.date); nm, _, nt, _, _ = ct(t.net, t.date)
    s = f"{name}：{n} 筆 {G} 天，勝率 {(t.net>0).mean()*100:.1f}%，淨 {nm:+.2f}（t {nt:.2f}），優勢 {m:+.3f} ± {se:.3f}（t {tt:.2f}），上限 {m+1.96*se:+.2f}" + (f"，p {p:.4f}" if p is not None else "") + f" → {verdict(m, se, nm, p)} {extra}"
    print(s, flush=True); return s
