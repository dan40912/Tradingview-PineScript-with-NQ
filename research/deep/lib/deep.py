"""深度研究共用程式：1 分K 網格、前日價位、六個進場點、出場模擬。

網格：每個交易日 1440 格，slot 0 = 前一天 18:00（美東），09:30 = slot 930。
資料位置用環境變數 W 指定（見 ai_prompt/04_深度研究PROMPT.md 第 3 節），快取放 $W/cache。
規則逐條照 tradovate/NQ_順勢多點_Tradovate.js（v18.1），核對見 lib/test_parity.py。
"""
import os
import numpy as np
import pandas as pd
from numba import njit

W = os.environ.get("W", os.path.expanduser("~/nqlab"))
DATA = os.path.join(W, "base", "data")
CACHE = os.path.join(W, "cache")
FILES = ["continuous_20240102-20261019", "yahoo_20261020-20261110", "yahoo_20261111-20261126", "yahoo_20261126-20261223"]
RTH, NS = 930, 1440
TP, SL, PT, COST = 55.0, 145.0, 20.0, 48.0
SEG = [("S1", "2024-01-01", "2025-06-30"), ("S2", "2025-07-01", "2025-12-31"), ("S3", "2026-01-01", "2026-11-11"), ("S4", "2026-11-12", "2026-12-23")]
KINDS = ["I2", "前高空", "前低多", "早盤夜低多", "亞洲前低多", "亞洲VAL多"]


def seg_of(d):
    for k, a, b in SEG:
        if a <= d <= b:
            return k
    return ""


class Grid:
    pass


def load(sym):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{sym}.npz")
    if not os.path.exists(p):
        use = ["timestamp_utc", "open", "high", "low", "close", "volume", "contract", "trade_date"]
        df = pd.concat([pd.read_csv(os.path.join(DATA, f"{sym}_1m_{f}.csv.gz"), usecols=use) for f in FILES])
        df = df.drop_duplicates("timestamp_utc").sort_values("timestamp_utc")
        et = pd.to_datetime(df.timestamp_utc, utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
        td = pd.to_datetime(df.trade_date)
        slot = ((et - (td - pd.Timedelta(hours=6))).dt.total_seconds() // 60).astype(int).to_numpy()
        ok = (slot >= 0) & (slot < NS)
        df, slot = df[ok], slot[ok]
        dates = np.sort(df.trade_date.unique().astype(str))
        r = np.searchsorted(dates, df.trade_date.to_numpy().astype(str))
        out = {}
        for c in ["open", "high", "low", "close", "volume"]:
            a = np.full((len(dates), NS), np.nan)
            a[r, slot] = df[c].to_numpy(float)
            out[c] = a
        con = df.groupby("trade_date").contract.last().loc[dates].to_numpy().astype(str)
        np.savez(p, dates=np.array(list(dates), dtype="U10"), con=np.array(list(con), dtype="U8"), **out)
    z = np.load(p)
    g = Grid()
    g.sym, g.dates, g.con = sym, z["dates"], z["con"]
    g.O, g.H, g.L, g.C, g.V = (z[c] for c in ["open", "high", "low", "close", "volume"])
    fin = np.isfinite(g.C[:, RTH:RTH + 390])
    g.last = np.where(fin.any(1), 389 - np.argmax(fin[:, ::-1], 1), -1)
    g.has = g.last >= 0
    g.trad = (g.last > 209) & (g.dates != "2025-11-28")          # 美股休市日只到 12:59 → 不交易
    g.seg = np.array([seg_of(d) for d in g.dates])
    n = len(g.dates)
    g.prev = np.full(n, -1)
    j = -1
    for i in range(n):
        g.prev[i] = j if j >= 0 and g.con[j] == g.con[i] else -1   # 換月日沒有前日價位
        if g.has[i]:
            j = i
    rng = np.nanmax(np.where(np.isfinite(g.H[:, RTH:RTH + 390]), g.H[:, RTH:RTH + 390], -np.inf), 1) - np.nanmin(np.where(np.isfinite(g.L[:, RTH:RTH + 390]), g.L[:, RTH:RTH + 390], np.inf), 1)
    g.adr = np.full(n, np.nan)
    hist = []
    for i in range(n):
        if len(hist) >= 10:
            g.adr[i] = np.mean(hist[-10:])
        if g.last[i] > 209:
            hist.append(rng[i])
    tp = (g.H + g.L + g.C) / 3
    pv = np.nancumsum((tp * g.V)[:, RTH:RTH + 390], 1)
    vv = np.nancumsum(g.V[:, RTH:RTH + 390], 1)
    g.vwap = np.full((n, NS), np.nan)                               # vwap[s] = 用到 s-1 為止
    with np.errstate(all="ignore"):
        g.vwap[:, RTH + 1:RTH + 390] = (pv / vv)[:, :-1]
    return g


@njit(cache=True)
def _va(h, l, c, v, bin_, frac, alloc):
    kmin, kmax = 10**9, -10**9
    for x in range(len(v)):
        if np.isfinite(v[x]):
            kmin = min(kmin, int(np.floor(l[x] / bin_)))
            kmax = max(kmax, int(np.floor(h[x] / bin_)))
    if kmax < kmin:
        return np.nan, np.nan, np.nan
    p = np.zeros(kmax - kmin + 1)
    for x in range(len(v)):
        if not np.isfinite(v[x]):
            continue
        if alloc == 0:
            a, b = int(np.floor(l[x] / bin_)), int(np.floor(h[x] / bin_))
        else:
            q = c[x] if alloc == 1 else (h[x] + l[x] + c[x]) / 3
            a = b = int(np.floor(q / bin_))
        for k in range(a, b + 1):
            p[k - kmin] += v[x] / (b - a + 1)
    poc = int(np.argmax(p))
    lo = hi = poc
    acc, tot = p[poc], p.sum()
    while acc < frac * tot and (lo > 0 or hi < len(p) - 1):
        lv = p[lo - 1] if lo > 0 else -1.0
        hv = p[hi + 1] if hi < len(p) - 1 else -1.0
        if hv > lv:
            hi += 1
            acc += max(0.0, hv)
        else:
            lo -= 1
            acc += max(0.0, lv)
    return (lo + kmin) * bin_, (poc + kmin) * bin_, (hi + kmin + 1) * bin_


def levels(g, bin_=5.0, frac=0.70, alloc=0):
    """每天可用的前日價位：欄位 0 VAL、1 VAH、2 前日高、3 前日低、4 夜盤低、5 前日低（亞洲用）、6 VAL（亞洲用）。"""
    n = len(g.dates)
    s = slice(RTH, RTH + 390)
    va = np.array([_va(g.H[i, s], g.L[i, s], g.C[i, s], g.V[i, s], bin_, frac, alloc) if g.has[i] else (np.nan,) * 3 for i in range(n)])
    out = np.full((n, 7), np.nan)
    for i in range(n):
        j = g.prev[i]
        if j < 0:
            continue
        out[i, 0], out[i, 1] = va[j, 0], va[j, 2]
        out[i, 2], out[i, 3] = np.nanmax(g.H[j, s]), np.nanmin(g.L[j, s])
        out[i, 5], out[i, 6] = out[i, 3], out[i, 0]
        on = g.L[i, :RTH]
        if np.isfinite(on).any():
            out[i, 4] = np.nanmin(on)
    return out


@njit(cache=True)
def _next(O, s, end):
    while s <= end and not np.isfinite(O[s]):
        s += 1
    return s if s <= end else -1


@njit(cache=True)
def sig_i2(C, op, val, vah):
    """回傳 (進場 slot, 方向)；沒有訊號回傳 (-1, 0)。"""
    d = -1 if op > vah else (1 if op < val else 0)
    if d == 0 or not np.isfinite(val):
        return -1, 0
    cnt = 0
    for i1 in range(4, 120, 5):
        c = C[930 + i1]
        cnt = cnt + 1 if (np.isfinite(c) and val <= c <= vah) else 0
        if cnt >= 2:
            e = i1 + 1
            return (-1, 0) if 28 <= e <= 32 else (930 + e, d)
    return -1, 0


@njit(cache=True)
def sig_sweep(H, L, C, lev, side, asia):
    """side=-1：突破 lev 後收回之下；side=1：跌破後收回之上。回傳進場 slot 或 -1。"""
    if not np.isfinite(lev):
        return -1
    a, b = (0, 480) if asia else (930, 1050)
    ext = -np.inf if side == -1 else np.inf
    for s in range(a, b):
        if side == -1 and H[s] > ext:
            ext = H[s]
        if side == 1 and L[s] < ext:
            ext = L[s]
        if s % 5 != 4 or not np.isfinite(C[s]):
            continue
        if not asia and 28 <= s + 1 - 930 <= 32:
            continue
        if (side == -1 and ext > lev and C[s] < lev) or (side == 1 and ext < lev and C[s] > lev):
            return s + 1
    return -1


@njit(cache=True)
def shock(C, s):
    m = 0.0
    k = [C[x] for x in range(max(0, s - 30), s) if np.isfinite(C[x])]
    for j in range(len(k) - 5):
        m = max(m, abs(k[j + 5] - k[j]))
    return m


@njit(cache=True)
def sim(O, H, L, C, e, d, tp, sl, end):
    """回傳 (點數, 原因 1 止盈 2 止損 3 時間, 出場 slot, 同一根是否兩邊都碰到)。同一根先算止損。"""
    p = O[e]
    lastc, lasts = p, e
    for s in range(e, end + 1):
        if not np.isfinite(C[s]):
            continue
        hs = L[s] <= p - sl if d == 1 else H[s] >= p + sl
        ht = H[s] >= p + tp if d == 1 else L[s] <= p - tp
        if hs:
            return -sl, 2, s, ht
        if ht:
            return tp, 1, s, False
        lastc, lasts = C[s], s
    return d * (lastc - p), 3, lasts, False


@njit(cache=True)
def day_events(O, H, L, C, vw, lev, op, vol, eH, eL, eC, elev, eok):
    """一天的六個進場點 → 每點 (進場 slot 或 -1, 方向)。含 VWAP 順勢、暴衝、ES 同步、波動 ≥1.2 的條件，不含每日風險與亞洲每晚一筆。"""
    es = np.full(6, -1)
    di = np.zeros(6)
    s, d = sig_i2(C, op, lev[0], lev[1])
    es[0], di[0] = s, d
    s = sig_sweep(H, L, C, lev[2], -1, False)
    es[1], di[1] = s, -1
    s = sig_sweep(H, L, C, lev[3], 1, False)
    es[2], di[2] = s, 1
    for k, col, asia in ((3, 4, False), (4, 5, True), (5, 6, True)):
        s = sig_sweep(H, L, C, lev[col], 1, asia)
        if s >= 0:
            q = sig_sweep(eH, eL, eC, elev[col], 1, asia) if eok else -1
            if q < 0 or q > s or (k == 3 and not vol >= 1.2):
                s = -1
        es[k], di[k] = s, 1
    for k in range(6):
        if es[k] < 0:
            continue
        s = _next(O, es[k], es[k] + 60)
        if s >= 0 and k in (1, 2) and not (O[s] < vw[s] if k == 1 else O[s] > vw[s]):
            s = -1
        if s >= 0 and shock(C, s) >= 250:
            s = -1
        es[k] = s
    return es, di


def events(g, e, lv=None, elv=None):
    """全部日子的六個進場點，含 55／145 模擬與反方向模擬。"""
    lv = levels(g) if lv is None else lv
    elv = levels(e) if elv is None else elv
    ei = {d: i for i, d in enumerate(e.dates)}
    rows = []
    for i in range(len(g.dates)):
        if not g.trad[i] or g.prev[i] < 0:
            continue
        j = ei.get(g.dates[i], -1)
        ok = j >= 0
        es, di = day_events(g.O[i], g.H[i], g.L[i], g.C[i], g.vwap[i], lv[i], g.O[i, RTH], g.adr[i] / 255.2, e.H[j], e.L[j], e.C[j], elv[j], ok)
        for k in range(6):
            if es[k] < 0:
                continue
            end = 539 if k >= 4 else 1109
            a = sim(g.O[i], g.H[i], g.L[i], g.C[i], es[k], di[k], TP, SL, end)
            b = sim(g.O[i], g.H[i], g.L[i], g.C[i], es[k], -di[k], TP, SL, end)
            rows.append((i, g.dates[i], g.seg[i], KINDS[k], int(di[k]), int(es[k]), g.O[i, es[k]], a[0], a[1], a[2], a[3], b[0], b[3], g.adr[i]))
    return pd.DataFrame(rows, columns=["i", "date", "seg", "kind", "dir", "slot", "entry", "pts", "why", "xslot", "amb", "rev", "ramb", "adr"])


def tstat(x):
    x = np.asarray(x, float)
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else np.nan


def tday(x, day):
    """同一天的多筆先加總，再算 t（避免同日重複計算）。"""
    s = pd.Series(np.asarray(x, float)).groupby(np.asarray(day)).agg(["sum", "size"])
    m = s["sum"].sum() / s["size"].sum()
    r = s["sum"] - m * s["size"]
    n = len(s)
    return m / (np.sqrt((r**2).sum() * n / (n - 1)) / s["size"].sum()) if n > 2 else np.nan
