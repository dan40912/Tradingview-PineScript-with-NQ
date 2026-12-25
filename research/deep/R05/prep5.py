"""第 5 輪資料下載與轉檔。用法：W=... python prep5.py coin BTC｜stocks
幣：Binance 官方公開檔 → $W/coins/{幣}.npz（連續分鐘，美東牆上時間，索引 0＝2017-08-01 00:00，含週末）。
美股：Yahoo 5 分 K、小時線 → $W/stocks/*.csv.gz"""
import concurrent.futures as cf, io, json, os, re, subprocess, sys, time, zipfile
import numpy as np, pandas as pd
W = os.environ["W"]; B = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; D0, D1 = pd.Timestamp("2017-08-01"), pd.Timestamp("2026-12-25")
COINS = "BTC ETH BNB XRP LTC ADA SOL DOGE LINK TRX".split()
STOCKS = """AAPL MSFT NVDA AMZN GOOGL META TSLA AVGO JPM LLY V MA UNH XOM COST HD PG JNJ ABBV NFLX BAC CRM KO ORCL MRK CVX AMD PEP WMT ADBE CSCO TMO ACN MCD ABT LIN WFC QCOM IBM GE INTU TXN CAT AMGN DIS VZ
PFE NOW ISRG GS PM CMCSA UBER T AMAT SPGI NEE RTX HON LOW UNP BKNG AXP COP TJX MS LMT SYK ELV BLK VRTX ETN C BSX PLD MDT REGN ADI SCHW MU LRCX CB BMY ADP GILD DE PANW KLAC SBUX MMC UPS SO MO INTC NKE BA CI PYPL MMM TGT F GM""".split()[:100]
def get(u):
    for k in range(4):
        r = subprocess.run(["curl", "-sS", "-f", "-m", "90", "-A", "Mozilla/5.0", u], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(2**k)
    return None
def coin(s):
    x = get(f"{B}?delimiter=/&prefix=data/spot/monthly/klines/{s}USDT/1m/").decode(); K = sorted(re.findall(r"<Key>([^<]*\.zip)</Key>", x)); mk = {k[-11:-4] for k in K}
    x = get(f"{B}?delimiter=/&prefix=data/spot/daily/klines/{s}USDT/1m/{s}USDT-1m-2026-12").decode(); K += [k for k in sorted(re.findall(r"<Key>([^<]*\.zip)</Key>", x)) if k[-14:-7] not in mk]
    def one(k): z = zipfile.ZipFile(io.BytesIO(get(f"{B}/{k}"))); return pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=range(6), names=["t", "open", "high", "low", "close", "volume"])
    with cf.ThreadPoolExecutor(6) as ex: d = pd.concat(ex.map(one, K))
    d["t"] = np.where(d.t > 10**14, d.t // 1000, d.t); d = d.drop_duplicates("t"); d = d[d.volume > 0]            # 2025 年起官方檔改用微秒
    et = pd.to_datetime(d.t, unit="ms", utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None); i = ((et - D0).dt.total_seconds() // 60).astype(int).to_numpy(); n = (D1 - D0).days * 1440; q = (i >= 0) & (i < n); out = {}
    for c in ("open", "high", "low", "close", "volume"): a = np.full(n, np.nan); a[i[q]] = d[c].to_numpy(float)[q]; out[c] = a
    os.makedirs(f"{W}/coins", exist_ok=True); np.savez(f"{W}/coins/{s}.npz", **out); print(s, len(K), "檔", len(d), "根", et.min(), et.max(), flush=True)
def stocks():
    os.makedirs(f"{W}/stocks", exist_ok=True)
    def one(a):
        s, iv, rg = a; x = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval={iv}&range={rg}")
        if x is None: return s, iv, 0
        r = json.loads(x)["chart"]["result"][0]; q = r["indicators"]["quote"][0]; d = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}); t = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York"); d.insert(0, "date", t.strftime("%Y-%m-%d")); d.insert(1, "time", t.strftime("%H:%M")); d.insert(0, "sym", s); return s, iv, d.dropna()
    for iv, rg in (("5m", "60d"), ("1h", "730d")):
        with cf.ThreadPoolExecutor(6) as ex: R = list(ex.map(one, [(s, iv, rg) for s in STOCKS]))
        ok = [r[2] for r in R if not isinstance(r[2], int)]; pd.concat(ok).to_csv(f"{W}/stocks/{iv}.csv.gz", index=False); d = pd.concat(ok); print(iv, len(ok), "檔", len(d), "根", d.date.min(), d.date.max(), "抓不到：", [r[0] for r in R if isinstance(r[2], int)], flush=True)
if __name__ == "__main__": coin(sys.argv[2]) if sys.argv[1] == "coin" else stocks()
