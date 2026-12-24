"""A 級考試：把凍結的規則原封不動放到沒看過的 1 分 K（例如 2019～2023）跑一次。規則見 README.md。
用法：W=工作資料夾 python exam.py 資料夾      資料夾裡要有 NQ*.csv(.gz)、ES*.csv(.gz)
欄位：timestamp_utc, open, high, low, close, volume, contract（開棒時間、未調整價格）
"""
import glob, os, sys, tempfile
import numpy as np, pandas as pd
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import deep as D
src, N = sys.argv[1], int(os.environ.get("N", 1000)); tmp = tempfile.mkdtemp()
def norm(sym):
    df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(src, sym + "*.csv*")))]).drop_duplicates("timestamp_utc")
    et = pd.to_datetime(df.timestamp_utc, utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    df["trade_date"] = (et + pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d")
    df[["timestamp_utc", "open", "high", "low", "close", "volume", "contract", "trade_date"]].to_csv(f"{tmp}/{sym}_1m_all.csv.gz", index=False, compression={"method": "gzip", "compresslevel": 1})
    return df.trade_date.min(), df.trade_date.max()
a, b = norm("NQ"); norm("ES"); D.DATA, D.CACHE, D.FILES = tmp, tmp, ["all"]
YR = list(range(int(a[:4]), int(b[:4]) + 1)); D.SEG = [(str(y), f"{y}-01-01", f"{y}-12-31") for y in YR]
g, e = D.load("NQ"), D.load("ES")
# 點數門檻隨波動縮放：把整天的價格乘上 255.2 ÷ 前 10 天平均振幅，規則裡的 55／145／250 點就自動變成同樣的 ADR 倍數
def scale(q):
    lv = D.levels(q); f = 255.2 / q.adr; k = f[:, None]
    fst = np.array([r[np.isfinite(r)][0] if np.isfinite(r).any() else np.nan for r in q.O[:, :60]])
    return q.O * k, q.H * k, q.L * k, q.C * k, q.vwap * k, lv * k, np.column_stack([np.repeat(q.O[:, [930]], 5, 1), fst, fst]) * k, f
O, H, L, C, VW, LV, REF, F = scale(g); ei = {d: i for i, d in enumerate(e.dates)}; J = np.array([ei.get(d, -1) for d in g.dates]); eO, eH, eL, eC, _, eLV, eREF, _ = [x[J] for x in scale(e)]
vol = g.adr / pd.Series(g.adr).rolling(250, min_periods=60).median().shift(1).to_numpy()      # 原規則「波動 ≥1.2 倍」改成和過去一年比
DD, eDD = LV - REF, eLV - eREF; cost = 2.4 * F
ok = g.trad & (J >= 0) & np.isfinite(DD).all(1) & np.isfinite(eDD).all(1) & np.isfinite(vol); days = np.where(ok)[0]; yr = np.array([YR.index(int(d[:4])) for d in g.dates])
pc = np.array([C[g.prev[i], 930 + g.last[g.prev[i]]] * F[i] / F[g.prev[i]] if g.prev[i] >= 0 and np.isfinite(F[g.prev[i]]) else np.nan for i in range(len(g.dates))]); gap = np.nan_to_num(O[:, 930] - pc); gapA = np.nan_to_num(REF[:, 5] - pc)      # gapA：亞洲盤進場前就知道的 18:00 跳空
@njit(cache=True)
def ibrk(O, H, L, C, val, vah, ph, pl):
    """順勢突破 IB30（combo docs/11 規則 2）：回傳 (進場, 方向, 停損距離)。"""
    op = O[930]; d = 1 if (op > vah and op > ph) else (-1 if (op < val and op < pl) else 0)
    if d == 0: return -1, 0, 0.0
    ih, il = -np.inf, np.inf
    for s in range(930, 960):
        if np.isfinite(H[s]): ih = max(ih, H[s]); il = min(il, L[s])
    for i in range(4, 150, 5):
        c = C[930 + i]
        if not np.isfinite(c): continue
        if (c <= vah if d == 1 else c >= val): return -1, 0, 0.0
        if i >= 34 and (c > ih if d == 1 else c < il):
            e = D._next(O, 931 + i, 935 + i)
            return (e, d, min(max(abs(O[e] - (ih + il) / 2), 30.0), 80.0)) if e >= 0 else (-1, 0, 0.0)
    return -1, 0, 0.0
@njit(cache=True)
def bt(O, H, L, C, e, d, sl):
    p = O[e]; stop = p - d * sl; last = p; mv = False
    for s in range(e, 1110):
        if not np.isfinite(C[s]): continue
        if (L[s] <= stop if d == 1 else H[s] >= stop): return d * ((stop if not mv else (min(O[s], stop) if d == 1 else max(O[s], stop))) - p)
        if (H[s] >= p + 2 * sl if d == 1 else L[s] <= p - 2 * sl): return 2 * sl
        if not mv and (H[s] >= p + sl if d == 1 else L[s] <= p - sl): stop = p; mv = True
        last = C[s]
    return d * (last - p)
@njit(parallel=True, cache=True)
def run(P, PA, days, O, H, L, C, VW, eH, eL, eC, REF, DD, eREF, eDD, vol):
    out = np.zeros((P.shape[0], len(days), 7, 3))
    for r in prange(P.shape[0]):
        for x in range(len(days)):
            i, j, ja = days[x], P[r, x], PA[r, x]; a, b = REF[i] + DD[j], eREF[i] + eDD[j]; a[5:] = REF[i, 5:] + DD[ja, 5:]; b[5:] = eREF[i, 5:] + eDD[ja, 5:]
            es, di = D.day_events(O[i], H[i], L[i], C[i], VW[i], a, O[i, 930], vol[i], eH[i], eL[i], eC[i], b, True)
            for k in range(6):
                if es[k] < 0: continue
                end = 539 if k >= 4 else 1109
                p = D.sim(O[i], H[i], L[i], C[i], es[k], di[k], 55.0, 145.0, end)[0]; q = D.sim(O[i], H[i], L[i], C[i], es[k], -di[k], 55.0, 145.0, end)[0]
                out[r, x, k, 0] = 1; out[r, x, k, 1] = p; out[r, x, k, 2] = (p - q) / 2
            s, d, sl = ibrk(O[i], H[i], L[i], C[i], a[0], a[1], a[2], a[3])
            if s >= 0: p, q = bt(O[i], H[i], L[i], C[i], s, d, sl), bt(O[i], H[i], L[i], C[i], s, -d, sl); out[r, x, 6, 0] = 1; out[r, x, 6, 1] = p; out[r, x, 6, 2] = (p - q) / 2
    return out
# 假價位：同一年、跳空大小相近（五組）的日子之間對調
# 亞洲盤的兩個價位用 18:00 的跳空分組（2026-12-24 第 4 輪修正：原本用隔天 09:30 的跳空，進場時還不知道）
rng = np.random.default_rng(1); grp = np.zeros(len(days), int); gA = np.zeros(len(days), int)
for y in set(yr[days]):
    w = np.where(yr[days] == y)[0]; grp[w] = y * 10 + pd.qcut(pd.Series(gap[days][w]).rank(method="first"), 5, labels=False).to_numpy(); gA[w] = y * 10 + pd.qcut(pd.Series(gapA[days][w]).rank(method="first"), 5, labels=False).to_numpy()
tot = np.zeros((N + 1, 7, 3)); real = None
for c in range(0, N + 1, 50):
    P = np.tile(days, (min(50, N + 1 - c), 1)); PA = P.copy()
    for r in range(len(P)):
        if c + r:
            for q in np.unique(grp): w = np.where(grp == q)[0]; P[r, w] = rng.permutation(days[w])
            for q in np.unique(gA): w = np.where(gA == q)[0]; PA[r, w] = rng.permutation(days[w])
    o = run(P, PA, days, O, H, L, C, VW, eH, eL, eC, REF, DD, eREF, eDD, vol); real = o[0] if c == 0 else real; tot[c:c+len(P)] = o.sum(1)
fc = cost[days]; T = [f"資料 {a}～{b}，可考 {len(days)} 天，假價位 {N} 次。單位：點（已換算成 ADR 255 點的大小；1 點＝0.39% ADR）", "| 項目 | 筆數 | 勝率 | 每筆淨點（t） | 方向優勢（t） | 假價位方向優勢 | p | " + " | ".join(map(str, YR)) + " | 判定 |", "|---|---:|---:|---:|---:|---:|---:|" + "---:|" * len(YR) + "---|"]
for nm, ks in [("**主考：六點合併**", range(6)), ("**主考：I2 v1**", [0]), ("**主考：順勢突破 IB30**", [6])] + [(k, [n + 1]) for n, k in enumerate(D.KINDS[1:])]:
    z = real[:, list(ks)]; m = z[..., 0] > 0; dd = np.repeat(np.arange(len(days))[:, None], len(list(ks)), 1)[m]; net = (z[..., 1] - fc[:, None])[m]; ed = z[..., 2][m]; y = yr[days][dd]
    s = tot[:, list(ks)].sum(1); v = s[:, 2] / np.maximum(s[:, 0], 1); p = (1 + (v[1:] >= v[0]).sum()) / (N + 1); by = [net[y == u].mean() if (y == u).any() else np.nan for u in range(len(YR))]
    good = net.mean() > 0 and D.tday(net, dd) >= 2.13 and D.tday(ed, dd) >= 2.13 and p < .0167 and sum(np.nan_to_num(by) > 0) >= np.ceil(.6 * len(YR)); bad = ed.mean() <= 0 or net.mean() <= -2.4
    T.append(f"| {nm} | {len(net)} | {(net>0).mean()*100:.0f}% | {net.mean():+.1f}（{D.tday(net, dd):.2f}） | {ed.mean():+.1f}（{D.tday(ed, dd):.2f}） | {v[1:].mean():+.1f} | {p:.3f} | " + " | ".join(f"{q:+.0f}" for q in by) + f" | {'通過' if good else '淘汰' if bad else '證據不足'} |")
print("\n".join(T)); open(os.path.join(os.environ.get("OUT", tmp), "exam_result.md"), "w").write("\n".join(T))
