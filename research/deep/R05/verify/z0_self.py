"""自我檢查：同一個引擎不縮放餵 NQ，I2 要重現 R01 events.csv.gz 的 162＋8 筆；BTC、ETH 2017～2023 要重現第 4 輪 392～393 筆、+8.8～+9.0。"""
from z_core import *
sys.path.insert(0, os.path.join(DEEP, "lib")); import deep as D
g = D.load("NQ"); R = []
for i in range(len(g.dates)):
    j = g.prev[i]
    if not g.trad[i] or j < 0: continue
    val, vah = value_area(g.H[j], g.L[j], g.V[j], 930, 1320, 5.0)
    e, d, a, b = i2(g.O[i], g.H[i], g.L[i], g.C[i], 930, val, vah, 1.0, 1, True)
    if e >= 0: R.append((g.dates[i], g.seg[i], 930 + e, d, a, b))
t = pd.DataFrame(R, columns=["date", "seg", "slot", "dir", "pts", "rev"]); ev = pd.read_csv(os.path.join(DEEP, "R01", "events.csv.gz")); ev = ev[ev.kind == "I2"]
m = t.merge(ev, on=["date", "slot", "dir"], how="outer", suffixes=("", "_r"), indicator=True); print("NQ I2：我", len(t), "事件表", len(ev), m._merge.value_counts().to_dict(), "最大差", (m.pts - m.pts_r).abs().max(), (m.rev - m.rev_r).abs().max())
days = [d for d in spy_days() if d <= "2023-12-31"]
for strict in (True, False):
    for va in ("use", "prev"):
        T = pd.concat([Mkt(coin(s), days, va_adr=va).run(strict).assign(sym=s) for s in ("BTC", "ETH")]); show(f"BTC＋ETH 2017～2023 strict={strict} 格子用{va}天的 ADR", T)
