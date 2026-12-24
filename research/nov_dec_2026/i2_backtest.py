"""I2 v1／v2 逐分鐘回測（照 NQ_I2_價值區助手.pine 的凍結規則重寫）。
用法：python3 research/nov_dec_2026/i2_backtest.py   （在 repo 根目錄執行）
先和 backtest/i2_v1_trades.csv 的 162 筆逐筆核對，再輸出 2026-11-01 以後每一天的結果。"""
import glob, math, os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
BIN, SL, COST, USD = 5.0, 145.0, 48.0, 20.0


def load(sym="NQ"):
    fs = glob.glob(f"{ROOT}/data/{sym}_1m_continuous*.gz") + sorted(glob.glob(f"{ROOT}/data/{sym}_1m_yahoo*.gz"))
    d = pd.concat([pd.read_csv(f, encoding="utf-8-sig") for f in fs]).drop_duplicates("timestamp_utc")
    d = d.sort_values("timestamp_utc")
    d = d[d.is_rth == 1].copy()
    et = pd.to_datetime(d.timestamp_utc, utc=True).dt.tz_convert("America/New_York")
    d["idx"] = et.dt.hour * 60 + et.dt.minute - 570
    return d


def value_area(x):
    prof = {}
    for lo, hi, v in zip(x.low, x.high, x.volume):
        a, b = math.floor(lo / BIN), math.floor(hi / BIN)
        for k in range(a, b + 1):
            prof[k] = prof.get(k, 0.0) + v / (b - a + 1)
    total, poc = sum(prof.values()), None
    for k in sorted(prof):
        if poc is None or prof[k] > prof[poc]:
            poc = k
    lo = hi = poc
    acc, kmin, kmax = prof[poc], min(prof), max(prof)
    while acc < 0.70 * total and (lo > kmin or hi < kmax):
        lv, hv = prof.get(lo - 1, -1.0), prof.get(hi + 1, -1.0)
        if hv > lv:
            hi += 1; acc += max(0.0, hv)
        else:
            lo -= 1; acc += max(0.0, lv)
    return lo * BIN, poc * BIN, (hi + 1) * BIN


def exit_trade(bars, ei, side, tp):
    e = bars[ei][0]
    for j in range(ei, 180):
        if j not in bars:
            continue
        o, h, l, c = bars[j]
        if (l <= e - SL) if side == 1 else (h >= e + SL):      # 同一根都碰到算止損
            return "止損", j, -SL
        if (h >= e + tp) if side == 1 else (l <= e - tp):
            return "止盈", j, tp
        last = (j, c)
    return "時間到", last[0], side * (last[1] - e)


hm = lambda i: f"{(570 + i) // 60:02d}:{(570 + i) % 60:02d}"


def run(d):
    out, prev = [], None
    for td, x in d.groupby("trade_date", sort=True):
        ct = x.contract.iloc[0]
        va = value_area(prev) if prev is not None and prev.contract.iloc[0] == ct else None
        prev = x
        bars = {i: v for i, *v in zip(x.idx, x.open, x.high, x.low, x.close)}
        r = dict(date=td, contract=ct)
        out.append(r)
        if va is None:
            r["note"] = "換月日，不做"; continue
        if 0 not in bars:
            r["note"] = "沒有 09:30 開盤"; continue
        val, poc, vah = va
        op = bars[0][0]
        side = -1 if op > vah else 1 if op < val else 0
        r.update(open_0930=op, val=val, poc=poc, vah=vah, dir=side)
        if side == 0:
            r["note"] = "開在價值區內，不做"; continue
        r["h1"] = "做" if (op - vah if side == -1 else val - op) <= vah - val else "跳過"
        cnt, sig = 0, None
        for i in range(4, 120, 5):
            if i not in bars:
                continue
            cnt = cnt + 1 if val <= bars[i][3] <= vah else 0
            if cnt >= 2:
                sig = i; break
        if sig is None:
            r["note"] = "沒有回到價值區，無訊號"; continue
        ei = sig + 1
        if 28 <= ei <= 32:
            r["note"] = "訊號落在 09:58–10:02 禁止時段，取消"; continue
        if ei not in bars:
            r["note"] = "進場那分鐘缺資料"; continue
        r.update(entry_time=hm(ei), entry=bars[ei][0])
        why, j, pts = exit_trade(bars, ei, side, 55.0)
        r.update(note="交易", reason=why, exit_time=hm(j), pts=pts, net_usd=pts * USD - COST)
        r["opp_usd"] = exit_trade(bars, ei, -side, 55.0)[2] * USD - COST       # 同時間反方向，算隨機方向基準
        if ei <= 89:
            why2, j2, p2 = exit_trade(bars, ei, side, 80.0)
            r.update(v2_reason=why2, v2_exit_time=hm(j2), v2_net_usd=p2 * USD - COST)
    return pd.DataFrame(out)


if __name__ == "__main__":
    a = run(load())
    t = a[a.note == "交易"]
    ref = pd.read_csv(f"{ROOT}/backtest/i2_v1_trades.csv", encoding="utf-8-sig")
    old = t[t.date <= "2026-10-27"]
    m = ref.merge(old, on="date", how="outer", suffixes=("_ref", ""), indicator=True)
    ok = m[(m._merge == "both") & (m.entry == m.entry_ref) & (m.net_usd == m.net_usd_ref) & (m.reason == m.reason_ref)]
    print(f"核對：參考 {len(ref)} 筆，重跑 {len(old)} 筆，完全一致 {len(ok)} 筆")
    print(m.drop(ok.index)[["date", "_merge", "entry_ref", "entry", "reason_ref", "reason", "net_usd_ref", "net_usd"]].to_string())
    n = a[a.date >= "2026-11-01"]
    n.to_csv(f"{HERE}/i2_days.csv", index=False)
    pd.set_option("display.width", 250)
    print(n.drop(columns=["contract", "poc", "v2_exit_time"]).to_string())
