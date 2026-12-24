"""V8 差一點過的幾種：20 萬次模擬，加上「線性縮」的別種寫法與別種造世界法。"""
from x5_V8 import *
import x5_V8 as M
from scipy.optimize import brentq
def tilt(mu):                                              # 用機率傾斜造世界：抽樣用重複筆數近似，不改單筆點數
    y = pts - 2.4; f = lambda t: (lambda w: (w * y).sum() / w.sum())(np.exp(t * pts)) - mu
    w = np.exp(brentq(f, -.1, .1) * pts); n = np.random.default_rng(1).choice(len(pts), 200000, p=w / w.sum()); return y[n], mf[n], ma[n]
R = int(os.environ.get("RUNS", 100000))          # 結果.md 的數字用 RUNS=200000（約 2 分鐘）
C = [(4, 1, 0), (3, 0, 0), (4, 2, 0), (5, 2, 0), (5, 2, 2), (6, 1, 1), (6, 2, 2), (5, 1, 0)]
def show(nm, WW, rnd=0, runs=R):
    b = None; print('\n' + nm)
    for z in C:
        a, g, h = (acct(21, runs, *WW[m], *z, rnd, 0, 1) for m in (-2.4, 7., 15.))
        if b is None: b = (a, g, h)
        k = [g[0] >= b[1][0] + 5, a[2] <= b[0][2] + 5, a[3] >= b[0][3] - 100, h[0] >= b[2][0] - 2]
        print(f'  {z[0]} 口 {DN[z[1]]}／{TN[z[2]]}：+7 過關 {g[0]:.2f}（比現行 {g[0]-b[1][0]:+.2f}） 無優勢實質出局 {a[2]:.1f} 損益 {a[3]:.0f}（{a[3]-b[0][3]:+.0f}） +15 {h[0]:.1f}  {"可用" if all(k) else "不可用"}')
import sys
if len(sys.argv) < 2:
    show('平移世界、四捨五入', Wd, 0, R); show('平移世界、小數口數', Wd, 2, R)
elif sys.argv[1] == 'B':
    C = [(4, 1, 0), (4, 3, 0), (5, 3, 0), (6, 3, 0), (5, 3, 2), (6, 3, 2)]; DN = DN + ('線性（按剩餘空間）',); show('線性縮的別種寫法', Wd, 0, R)
elif sys.argv[1] == 'T2': show('傾斜世界、四捨五入', {m: tilt(m) for m in (-2.4, 7., 15.)}, 0, R)
else:                                                      # 傾斜世界掃 45 種
    M.Wd.update({m: tilt(m) for m in (-2.4, 7., 15.)}); o, c = scan(40000); u = o[o.可用]; print('傾斜世界 45 種可用', len(u), u[['基準', '回撤', '目標', '7過關', '無實質', '無損益']].round(1).values.tolist(), '現行 +7', round(c['7過關'], 1))
