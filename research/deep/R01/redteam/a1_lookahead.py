"""攻擊 1：把每筆訊號「進場那一刻以後」的 NQ、ES 全部換成亂數（含後面兩天），重跑原程式，訊號不能變。"""
import tempfile, time
from rt import *
g0, e0 = D.load("NQ"), D.load("ES")
ev = ev_load()
raw = {"NQ": np.load(f"{D.CACHE}/NQ.npz"), "ES": np.load(f"{D.CACHE}/ES.npz")}
raw = {k: {c: z[c] for c in z.files} for k, z in raw.items()}
tmp = tempfile.mkdtemp(dir=D.CACHE); real_cache = D.CACHE
rng = np.random.default_rng(3)
F = ["open", "high", "low", "close", "volume"]


def scramble(sym, lo, hi, i, s, keep_open):
    """取 lo..hi 天；第 i 天 slot >= s 以後（含後面的天）換成亂走的假資料。缺漏的分鐘維持缺漏。"""
    z = raw[sym]; o = {c: z[c][lo:hi].copy() for c in F}
    r = i - lo; op = o["open"][r, s]
    for d in range(r, hi - lo):
        a = s if d == r else 0
        n = D.NS - a; fin = np.isfinite(o["close"][d, a:])
        base = np.nanmedian(z["close"][i]) * (1 + rng.normal(0, .02))
        c = np.round((base + np.cumsum(rng.normal(0, 25, n))) * 4) / 4
        p = np.round((c + rng.normal(0, 15, n)) * 4) / 4
        w = np.abs(rng.normal(0, 20, (2, n)))
        new = [p, np.maximum(p, c) + np.round(w[0] * 4) / 4, np.minimum(p, c) - np.round(w[1] * 4) / 4, c, rng.integers(1, 9000, n).astype(float)]
        for k, v in zip(F, new):
            o[k][d, a:] = np.where(fin, v, np.nan)
    if keep_open:
        o["open"][r, s] = op
        o["high"][r, s] = max(o["high"][r, s], op); o["low"][r, s] = min(o["low"][r, s], op)
    np.savez(f"{tmp}/{sym}.npz", dates=z["dates"][lo:hi], con=z["con"][lo:hi], **o)


res = {}
t0 = time.time()
STEP = int(os.environ.get("STEP", 1))
for keep in (True, False, "early"):          # early＝陽性對照：故意從進場前一根就換掉，訊號應該大量消失
    bad, extra, n = [], 0, 0
    for r in ev.iloc[::STEP].itertuples():
        lo, hi = max(0, r.i - 25), min(len(g0.dates), r.i + 3)
        j = int(np.where(e0.dates == r.date)[0][0]); jl, jh = max(0, j - 25), min(len(e0.dates), j + 3)
        s0 = r.slot - (keep == "early")
        scramble("NQ", lo, hi, r.i, s0, keep is True); scramble("ES", jl, jh, j, s0, False)
        D.CACHE = tmp
        g, e = D.load("NQ"), D.load("ES")
        # 只留「前一天與當天」要用的日子，避免重跑 25 天事件：把更早的日子設成不可交易
        g.trad[: r.i - lo] = False; g.trad[r.i - lo + 1:] = False
        q = D.events(g, e); D.CACHE = real_cache
        n += 1
        was = {(x.kind, x.slot, x.dir) for x in ev[(ev.i == r.i) & (ev.slot <= r.slot)].itertuples()}
        if keep is not True: was = {x for x in was if x[1] < r.slot} | {(r.kind, r.slot, r.dir)}
        now = {(x.kind, x.slot, x.dir) for x in q[q.slot <= r.slot].itertuples()} if len(q) else set()
        if (r.kind, r.slot, r.dir) not in now: bad.append((r.date, r.kind, r.slot))
        if {x for x in now if x[1] < r.slot} != {x for x in was if x[1] < r.slot}: extra += 1
    res[keep] = (n, bad, extra)
    print(keep, n, len(bad), extra, round(time.time() - t0))
import shutil; shutil.rmtree(tmp)
k = pd.Series([b[1] for b in res[False][1]]).value_counts().to_dict()
# VWAP 改用「前一根收盤」判斷（不碰進場那根的開盤）
ch = 0; tot = 0
for r in ev[ev.kind.isin(["前高空", "前低多"])].itertuples():
    c = g0.C[r.i, :r.slot]; c = c[np.isfinite(c)][-1]; tot += 1
    ch += not (c < g0.vwap[r.i, r.slot] if r.dir == -1 else c > g0.vwap[r.i, r.slot])
# 時間對齊：直接讀原始檔，核對 is_rth 與 slot；NQ、ES 同分鐘相關 vs 差一分鐘；RTH 開盤量跳升
L = ["# 攻擊 1 偷看未來",
     f"- 保留進場價（進場那根的開盤），其餘進場後資料全換亂數：{res[True][0]} 筆，訊號消失 {len(res[True][1])} 筆，更早的訊號變動 {res[True][2]} 筆",
     f"- 連進場價也換掉：{res[False][0]} 筆，消失 {len(res[False][1])} 筆 {k}，更早的訊號變動 {res[False][2]} 筆",
     f"- 陽性對照（從進場前一根就換掉）：{res['early'][0]} 筆，消失 {len(res['early'][1])} 筆 → 這個測試抓得到偷看",
     f"- VWAP 過濾改用前一根收盤：{tot} 筆裡 {ch} 筆會被濾掉"]
df = pd.read_csv(f"{D.DATA}/NQ_1m_{D.FILES[0]}.csv.gz", usecols=["timestamp_utc", "trade_date", "is_rth"])
et = pd.to_datetime(df.timestamp_utc, utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
sl = ((et - (pd.to_datetime(df.trade_date) - pd.Timedelta(hours=6))).dt.total_seconds() // 60).astype(int)
L.append(f"- 原始檔 is_rth＝1 的 slot 範圍 {sl[df.is_rth == 1].min()}～{sl[df.is_rth == 1].max()}（應為 930～1319）；is_rth＝0 落在這範圍的有 {int(((sl >= 930) & (sl < 1320) & (df.is_rth == 0)).sum())} 根")
ei = {d: i for i, d in enumerate(e0.dates)}
for s in ("S1", "S2", "S3", "S4"):
    I = [i for i in np.where(g0.seg == s)[0] if g0.dates[i] in ei]; J = [ei[g0.dates[i]] for i in I]
    a = np.diff(g0.C[I][:, 930:1320], axis=1) / g0.C[I][:, 931:1320]; b = np.diff(e0.C[J][:, 930:1320], axis=1) / e0.C[J][:, 931:1320]
    def cc(x, y):
        m = np.isfinite(x) & np.isfinite(y); return np.corrcoef(x[m], y[m])[0, 1]
    v = np.nanmedian(g0.V[I], 0)
    L.append(f"- {s} NQ／ES 1 分鐘報酬相關：同分鐘 {cc(a, b):.2f}、ES 早一分 {cc(a[:, 1:], b[:, :-1]):.2f}、ES 晚一分 {cc(a[:, :-1], b[:, 1:]):.2f}；09:29／09:30 量中位數 {v[929]:.0f}／{v[930]:.0f}")
md("out_a1.md", L)
