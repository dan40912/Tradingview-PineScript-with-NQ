"""產生看盤考試用的 exam/days.json。

來源全部是 repo 裡的真實資料：
- paper_trading/days.json：120 個隨機交易日（含前日價值區等價位、v18 訊號）
- data/NQ_1m_*.csv.gz：NQ 1 分K（主檔 + Yahoo 補檔），用來補上前一晚 18:00 起的夜盤 K 棒
- data/NQ_ES_daily_quality.csv：交易日曆和當天合約

每根 K 棒：[m, o, h, l, c, v]，m＝相對交易日當天 00:00（美東）的分鐘數，
前一晚 18:00 是 -360；價格存成 (價-base)*4 的整數。
用法：python3 exam/build_exam_days.py（在 repo 根目錄）
"""
import json, glob
import pandas as pd

days = json.load(open("paper_trading/days.json"))
q = pd.read_csv("data/NQ_ES_daily_quality.csv", encoding="utf-8-sig")
q = q[q.symbol == "NQ"].sort_values("trade_date").reset_index(drop=True)
cal = list(q.trade_date)
contract = dict(zip(q.trade_date, q.contract))

frames = [pd.read_csv(f) for f in sorted(glob.glob("data/NQ_1m_*.csv.gz"))]
d = pd.concat(frames)
# 交易日曆：品質檔（到 2026-10-19）＋之後 Yahoo 補檔裡出現的交易日
cal = sorted(set(cal) | set(d.trade_date.unique()))
contract.update(d.groupby("trade_date").contract.last().to_dict())
d = d[d.trade_date.isin({x["td"] for x in days})].copy()
d["et"] = pd.to_datetime(d.timestamp_utc, utc=True).dt.tz_convert("America/New_York")
d = d.drop_duplicates("timestamp_utc").sort_values("timestamp_utc")

out, bad = [], 0
for x in days:
    td = x["td"]; base = x["base"]
    r = d[d.trade_date == td]
    tdd = pd.Timestamp(td).date()
    m = [(e.date() - tdd).days * 1440 + e.hour * 60 + e.minute for e in r.et]
    r = r.assign(m=m)
    r = r[(r.m >= -360) & (r.m < 960)]
    # 對照：07:00～15:59 要和原本 days.json 的 K 棒一致
    old = {b[0] + 420: b[4] for b in x["bars"]}
    chk = r[(r.m >= 420) & (r.m < 960)]
    diff = sum(1 for mm, c in zip(chk.m, chk.close) if mm in old and int(round((c - base) * 4)) != old[mm])
    if diff or len(chk) != len(x["bars"]):
        bad += 1
        print("mismatch", td, diff, len(chk), len(x["bars"]))
        continue
    bars = [[int(mm), *[int(round((v - base) * 4)) for v in (o, h, l, c)], int(vv)]
            for mm, o, h, l, c, vv in zip(r.m, r.open, r.high, r.low, r.close, r.volume)]
    i = cal.index(td)
    src = "Yahoo" if (r.source == "Y").any() else "期貨平台歷史資料"
    out.append(dict(td=td, prev=cal[i - 1], contract=contract.get(td, ""), src=src,
                    base=base, vm=x["vm"], adr=x["adr"], lv=x["lv"], bars=bars))

with open("exam/days.json", "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in out) + "\n]\n")
import os
print(len(out), "days,", bad, "skipped,", os.path.getsize("exam/days.json") // 1024, "KB")
