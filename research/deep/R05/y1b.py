"""Y1B：8 個幣 上市～2023-12-31。登記版（整天有同方向訊號就拿掉）有偷看，只照登；判定用 (a) 全部日子、(b) 只拿掉進場當下或之前 BTC／ETH 已出同方向訊號的單。"""
from common5 import *
from concurrent.futures import ProcessPoolExecutor
def one(s): g = grid(s, "2017-08-17", "2023-12-29"); return i2_trades(g, ok=enough(g)), ib_trades(g, ok=enough(g))
if __name__ == "__main__":
    with ProcessPoolExecutor(int(os.environ.get("J", 3))) as ex: R = dict(zip(COINS, ex.map(one, COINS)))
    ref = pd.concat([R["BTC"][0], R["ETH"][0]]); first = ref.groupby(["date", "d"]).e.min().to_dict(); T = pd.concat([R[s][0] for s in COINS[2:]]); f = np.array([first.get(k, 9999) for k in zip(T.date, T.d)]); T["dup"] = f < 9999; T["dup0"] = f <= T.e
    B0, B = T[~T.dup], T[~T.dup0]; J = [judge(*st(q.x, q.date)[:2], q.net.mean()) for q in (T, B)]
    out = ["8 個幣（BNB、XRP、LTC、ADA、SOL、DOGE、LINK、TRX），上市滿約 70 個交易日～2023-12-29"] + HD + [line("**(a) 全部日子**", T), line("　～2020", T[T.date < "2021"]), line("　2021～2023", T[T.date >= "2021"])] + [line(f"　{s}", T[T.sym == s]) for s in COINS[2:]] + [line("**(b) 只拿掉進場時 BTC／ETH 已有同方向訊號的單**", B), line("　進場時 BTC／ETH 已有同方向訊號", T[T.dup0]), line("登記版：整天沒有同方向訊號（有偷看，不判定）", B0), line("　整天有同方向訊號（有偷看）", T[T.dup]), line("　　其中 BTC／ETH 比較晚才出訊號（只有事後知道）", T[T.dup & ~T.dup0])]
    I = pd.concat([R[s][1] for s in COINS[2:]]); out += [line("（報告）順勢突破 IB30，8 個幣全部日子", I)]; save("out_y1b.md", out + ["", f"判定：(a) {J[0]}、(b) {J[1]} → Y1B {sorted(J, key=['失敗', '還不夠', '成功'].index)[0]}"])
