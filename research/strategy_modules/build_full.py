# 策略模組研究用：每個交易日 18:00（前一晚）～ 16:00 的 1 分 K，加上前日高低收與價值區
import json, math, sys
import pandas as pd

import os
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
files = ["NQ_1m_continuous_20240102-20261019.csv.gz", "NQ_1m_yahoo_20261020-20261110.csv.gz", "NQ_1m_yahoo_20261111-20261126.csv.gz"]
d = pd.concat([pd.read_csv(f"{REPO}/data/{f}") for f in files]).drop_duplicates("timestamp_utc").sort_values("timestamp_utc")
t = pd.to_datetime(d.timestamp_utc, utc=True).dt.tz_convert("America/New_York")
d["m"] = t.dt.hour * 60 + t.dt.minute
d.loc[t.dt.strftime("%Y-%m-%d") < d.trade_date, "m"] -= 1440   # 前一晚的夜盤用負的分鐘

def value_area(x, BIN=5.0, FR=0.7):   # 與 paper_trading/build_days.py 相同
    prof = {}
    for lo, hi, v in zip(x.low.values, x.high.values, x.volume.values):
        a = int(math.floor(lo / BIN)); bb = int(math.floor(hi / BIN)); nb = bb - a + 1
        for k in range(a, bb + 1): prof[k] = prof.get(k, 0.0) + v / nb
    keys = sorted(prof); kmin, kmax = keys[0], keys[-1]; tot = sum(prof.values()); poc, pv = kmin, -1
    for k in keys:
        if prof[k] > pv: poc, pv = k, prof[k]
    lo = hi = poc; acc = pv
    while acc < FR * tot and (lo > kmin or hi < kmax):
        lv = prof.get(lo - 1, -1.0); hv = prof.get(hi + 1, -1.0)
        if hv > lv: hi += 1; acc += max(0, hv)
        else: lo -= 1; acc += max(0, lv)
    return lo * BIN, poc * BIN, (hi + 1) * BIN

G = {td: x for td, x in d.groupby("trade_date", sort=True)}
tds = list(G)
days = []
for i, td in enumerate(tds):
    if i == 0: continue
    x, prev = G[td], G[tds[i - 1]]
    pr = prev[(prev.m >= 570) & (prev.m < 960)]
    r = x[(x.m >= -360) & (x.m < 960)]
    if len(pr) < 200 or len(r[r.m >= 420]) < 300 or not (r.m == 570).any(): continue
    val, poc, vah = value_area(pr)
    today_contract = r[r.m >= 570].contract.iloc[0]
    base = float(r.open.iloc[0])
    days.append(dict(td=td, prev=tds[i - 1], contract=today_contract, src=str(r.source.iloc[-1]), base=base,
        sameContract=bool(pr.contract.iloc[-1] == today_contract), volOk=bool(pr.volume.sum() > 0),
        lv=dict(VAH=vah, POC=poc, VAL=val, PDH=float(pr.high.max()), PDL=float(pr.low.min()), PDC=float(pr.close.iloc[-1])),
        bars=[[int(mm), *[int(round((v - base) * 4)) for v in (o, h, l, c)], int(vv)] for mm, o, h, l, c, vv in zip(r.m, r.open, r.high, r.low, r.close, r.volume)]))
json.dump(days, open(sys.argv[1], "w"), separators=(",", ":"))
print(len(days), "days", days[0]["td"], "→", days[-1]["td"], "| 換月日", sum(not q["sameContract"] for q in days), "| 前日沒有成交量", sum(not q["volOk"] for q in days))
