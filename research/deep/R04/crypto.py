"""K 資料共用：BTC、ETH 1 分 K 放進和 NQ 一樣的網格，價值區格子跟著波動縮放。"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib")); import deep as D
CDIR = os.path.join(D.W, "cache", "crypto"); YR = list(range(2017, 2024))
def build(sym):
    p = os.path.join(CDIR, sym + ".npz")
    if os.path.exists(p): return
    os.makedirs(CDIR, exist_ok=True); d = pd.read_csv(os.path.join(D.W, "crypto", sym + ".csv.gz")); et = pd.to_datetime(d.timestamp_utc, format="%Y-%m-%d %H:%M:%S+00:00", utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None); s = et + pd.Timedelta(hours=6); day = s.dt.normalize(); slot = ((s - day).dt.total_seconds() // 60).astype(int).to_numpy()
    u, r = np.unique(day.to_numpy(), return_inverse=True); out = {}
    for c in ("open", "high", "low", "close", "volume"): a = np.full((len(u), 1440), np.nan); a[r, slot] = d[c].to_numpy(float); out[c] = a
    np.savez(p, dates=pd.to_datetime(u).strftime("%Y-%m-%d").to_numpy().astype("U10"), con=np.array([sym] * len(u), dtype="U8"), **out)
_lv = D.levels
def levels_s(q, bin_=5.0, frac=0.70, alloc=0):
    """先把每天價格乘 255.2 ÷ 前 10 天平均振幅，再用原本的 5 點格子算價值區，最後換回原價。"""
    f = 255.2 / q.adr; z = D.Grid(); z.__dict__.update(q.__dict__); k = f[:, None]; z.H, z.L, z.C = q.H * k, q.L * k, q.C * k; z.V = np.where(np.isfinite(z.C), q.V, np.nan)      # 前 10 天沒有平均振幅，不算
    o = _lv(z, bin_, frac, alloc); fp = np.where(q.prev >= 0, f[q.prev], np.nan)
    for c in (0, 1, 2, 3, 5, 6): o[:, c] /= fp
    o[:, 4] /= f; return o
def setup():
    for s in ("BTC", "ETH"): build(s)
    D.CACHE = CDIR; D.levels = levels_s; D.SEG = [(str(y), f"{y}-01-01", f"{y}-12-31") for y in YR]
if __name__ == "__main__":
    build(sys.argv[1]); setup(); g = D.load(sys.argv[1]); print(g.sym, len(g.dates), g.dates[0], g.dates[-1], "可交易", g.trad.sum(), "缺分鐘", round(100 * np.isnan(g.C).mean(), 2), "%  平均振幅占價格", round(100 * np.nanmedian(g.adr / g.O[:, 930]), 2), "%")
