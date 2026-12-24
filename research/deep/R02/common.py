"""第 2 輪共用：載入資料、「每天都做」的對照、寫檔。"""
import os, sys
import numpy as np, pandas as pd
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import deep as D
SEGS = {"S1+S2": ["S1", "S2"], "S3": ["S3"], "S1～S3": ["S1", "S2", "S3"], "S4": ["S4"]}
SLOTS = [945, 975, 1005, 1035]          # 09:45、10:15、10:45、11:15
def six():
    p = os.path.join(HERE, "..", "R01", "events.csv.gz")
    return pd.read_csv(p)
def every(g):
    """每天都做：4 個時間 × 多空。"""
    r = [(i, g.dates[i], g.seg[i], d, s, g.O[i, s], g.adr[i]) for i in range(len(g.dates)) if g.trad[i] and g.seg[i] and np.isfinite(g.adr[i]) for s in SLOTS if np.isfinite(g.O[i, s]) for d in (1, -1)]
    return pd.DataFrame(r, columns=["i", "date", "seg", "dir", "slot", "entry", "adr"])
@njit(cache=True)
def path(H, L, C, O, e, d, tp, sl, end):
    """(點數, 原因, 最大浮盈, 最大浮虧)。"""
    p = O[e]; mfe = mae = 0.0; last = p
    for s in range(e, end + 1):
        if not np.isfinite(C[s]): continue
        good = H[s] - p if d == 1 else p - L[s]; bad = p - L[s] if d == 1 else H[s] - p
        if bad >= sl: return -sl, 2, mfe, sl
        mae = max(mae, bad)
        if good >= tp: return tp, 1, tp, mae
        mfe = max(mfe, good); last = C[s]
    return d * (last - p), 3, mfe, mae
def ends(ev): return np.where(ev.slot.to_numpy() < 930, 539, 1109)
def run(g, ev, tp=55.0, sl=145.0):
    e = ends(ev); a = [path(g.H[i], g.L[i], g.C[i], g.O[i], s, d, tp, sl, x) for i, s, d, x in zip(ev.i, ev.slot, ev.dir, e)]
    return np.array(a, float).reshape(-1, 4)
def save(name, lines):
    t = "\n".join(lines); open(os.path.join(HERE, f"out_{name}.md"), "w").write(t + "\n"); print(t)
