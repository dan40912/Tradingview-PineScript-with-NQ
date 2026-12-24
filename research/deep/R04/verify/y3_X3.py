"""X3：13 個國外指數小時線。X3a 回到區間、X3b 順勢突破。用法：y3_X3.py [假價位次數]"""
from y_core import *
import glob
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
HD = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/hourly/'
REG = {'^GDAXI': '歐', '^FTSE': '歐', '^FCHI': '歐', '^STOXX50E': '歐', '^SSMI': '歐', '^N225': '亞', '^HSI': '亞', '^KS11': '亞', '^TWII': '亞', '^AXJO': '亞', '^NSEI': '亞', '^GSPTSE': '美', '^BVSP': '美'}
def load(sym, short='刪掉', end='2026-12-22', dropflat=False):
    """short：不到 5 根的日子『刪掉』（前一天、ADR 也跳過它）或『留著』（只是那天不做）"""
    d = pd.read_csv(HD + f'H_{sym}.csv.gz').sort_values(['date', 'time']); d = d[d.date <= end]
    if dropflat: d = d[d.high > d.low]
    n = d.groupby('date').time.transform('size')
    if short == '刪掉': d = d[n >= 5]
    dd, k = np.unique(d.date, return_inverse=True); j = d.groupby('date').cumcount().to_numpy(); M = j.max() + 1; A = np.full((4, len(dd), M), np.nan)
    for q, c in enumerate(('open', 'high', 'low', 'close')): A[q, k, j] = d[c]
    cnt = np.bincount(k); H, L = np.nanmax(A[1], 1), np.nanmin(A[2], 1); C = A[3][np.arange(len(dd)), cnt - 1]; s = lambda x: np.r_[np.nan, x[:-1]]
    adr = pd.Series(H - L).rolling(10).mean().shift(1).to_numpy()
    return dict(sym=sym, d=dd, o=A[0], h=A[1], l=A[2], c=A[3], n=cnt, ph=s(H), pl=s(L), pc=s(C), adr=adr, ok=~np.isnan(adr) & (cnt >= 5))
def x3a(X, ph, pl, hold=2, need=2):
    """每邊每天第一次。回傳 [天, 方向, 進場根, 走勢 %ADR]"""
    out = []
    for k in np.flatnonzero(X['ok'] & ~np.isnan(ph)):
        o, h, l, c, n = X['o'][k], X['h'][k], X['l'][k], X['c'][k], X['n'][k]
        hm, lm = np.maximum.accumulate(h[:n]), np.minimum.accumulate(l[:n])
        for d, w in ((-1, (hm > ph[k]) & (c[:n] < ph[k])), (1, (lm < pl[k]) & (c[:n] > pl[k]))):
            i = np.flatnonzero(w)
            if len(i) and i[0] + need < n: e = i[0] + 1; x = n - 1 if hold == 0 else e + hold - 1; out.append((k, d, e, d * (c[x] - o[e]) / X['adr'][k] * 100))
    return np.array(out, float).reshape(-1, 4)
def x3b(X, cancel=True, lastbar=4, lo=2):
    """回傳 訊號、對照（開在前日範圍內，同樣突破）：[天, 方向, 走勢 %ADR]"""
    S_, C_ = [], []
    for k in np.flatnonzero(X['ok']):
        o, h, l, c, n, ph, pl, a = X['o'][k], X['h'][k], X['l'][k], X['c'][k], X['n'][k], X['ph'][k], X['pl'][k], X['adr'][k]
        ins = pl <= o[0] <= ph
        for d in (1, -1):
            ev = o[0] > ph and c[0] > ph if d == 1 else o[0] < pl and c[0] < pl
            if not (ev or ins): continue
            for i in range(lo - 1, min(lastbar, n - 1)):
                if ev and cancel and d * (c[i] - (ph if d == 1 else pl)) < 0: break
                if (d == 1 and c[i] > h[0]) or (d == -1 and c[i] < l[0]): (S_ if ev else C_).append((k, d, d * (c[n - 1] - o[i + 1]) / a * 100)); break
    return np.array(S_, float).reshape(-1, 3), np.array(C_, float).reshape(-1, 3)
def out(nm, day, x):
    day = np.asarray(day); H = day < '2025-07-01'; a, b, c = tc(x, day), tc(x[H], day[H]), tc(x[~H], day[~H]); print(f'{nm}：{a[2]} 筆 {a[0]:+.2f}%（t {a[1]:.2f}）｜前半 {b[0]:+.2f}（{b[1]:.2f}，{b[2]}）｜後半 {c[0]:+.2f}（{c[1]:.2f}，{c[2]}）'); return a, b, c
def A_(XX, **kw): r = [(X, x3a(X, X['ph'], X['pl'], **kw)) for X in XX]; return np.concatenate([X['d'][t[:, 0].astype(int)] for X, t in r]), np.concatenate([t for _, t in r]), np.concatenate([[X['sym']] * len(t) for X, t in r])
def B_(XX, half=False, **kw):
    D, R, E, Y = [], [], [], []
    for X in XX:
        s, c = x3b(X, **kw); ds, dc = X['d'][s[:, 0].astype(int)], X['d'][c[:, 0].astype(int)]
        for d in (1, -1):
            for m, mc in ([(ds < '2025-07-01', dc < '2025-07-01'), (ds >= '2025-07-01', dc >= '2025-07-01')] if half else [(ds > '', dc > '')]):
                w = (s[:, 1] == d) & m; D.append(ds[w]); R.append(s[w, 2]); E.append(s[w, 2] - c[(c[:, 1] == d) & mc, 2].mean()); Y.append(np.array([(X['sym'], d)] * w.sum(), object).reshape(-1, 2))
    return map(np.concatenate, (D, R, E, Y))
if __name__ == '__main__':
    XX = [load(s) for s in REG]; print('天數', {X['sym']: int(X['ok'].sum()) for X in XX})
    day, t, sy = A_(XX); M, a, b = out('X3a 主統計（2 根）', day, t[:, 3]); rg = np.array([REG[s] for s in sy])
    for r in '歐亞美': out('   ' + r, day[rg == r], t[rg == r, 3])
    out('   做空（前日高）', day[t[:, 1] < 0], t[t[:, 1] < 0, 3]); out('   做多（前日低）', day[t[:, 1] > 0], t[t[:, 1] > 0, 3])
    for n, h in (('1 根', 1), ('抱到收盤', 0)): q = A_(XX, hold=h); out('   ' + n, q[0], q[1][:, 3])
    print('--- 換選擇'); q = A_([load(s, '留著') for s in REG]); out('   不到 5 根的日子仍當前一天', q[0], q[1][:, 3]); q = A_([load(s, dropflat=True) for s in REG]); out('   拿掉最高＝最低的收盤競價根', q[0], q[1][:, 3])
    q = A_([load(s, end='2026-12-31') for s in REG]); out('   含 12-23、24', q[0], q[1][:, 3]); w = t[:, 2] > 1; out('   不算第一根就收回', day[w], t[w, 3])
    rng = np.random.default_rng(3); F = []
    for X in XX: X['g'] = (X['o'][:, 0] - X['pc']) / X['adr']; X['b'] = quint(np.where(X['ok'], X['g'], np.nan), np.zeros(len(X['d']), int)); X['r'] = [(X[z] - X['o'][:, 0]) / X['adr'] for z in ('ph', 'pl')]
    for _ in range(NP):
        z = []
        for X in XX: pm = shuffle(rng, X['b'], X['ok']); z.append(x3a(X, *[X['o'][:, 0] + r[pm] * X['adr'] for r in X['r']])[:, 3])
        z = np.concatenate(z); F.append((z.mean(), len(z)))
    F = np.array(F); p = (1 + (F[:, 0] >= M[0]).sum()) / (NP + 1); print(f'X3a 假價位 {NP} 次：平均 {F[:,0].mean():+.2f} 標準差 {F[:,0].std():.2f}（{F[:,1].mean():.0f} 筆）p={p:.3f}'); print('判定 X3a', judge(M[0], M[1], a[0], b[0], 3, p), '95% 區間', np.round(ci(M[0], M[1]), 2))
    D, R, E, Y = B_(XX); M, a, b = out('X3b 主統計（減對照）', D, E); r = out('X3b 未減', D, R); rg = np.array([REG[s] for s in Y[:, 0]])
    for z in '歐亞美': out('   減對照 ' + z, D[rg == z], E[rg == z])
    for n, d in (('做多', 1), ('做空', -1)): out('   減對照 ' + n, D[Y[:, 1] == d], E[Y[:, 1] == d]); out('   未減 ' + n, D[Y[:, 1] == d], R[Y[:, 1] == d])
    print('--- 換選擇'); 
    for n, kw in (('對照分前後半各自平均', dict(half=True)), ('收回不取消', dict(cancel=False))): D2, R2, E2, _ = B_(XX, **kw); out('   ' + n, D2, E2)
    D2, R2, E2, _ = B_([load(s, '留著') for s in REG]); out('   不到 5 根的日子仍當前一天', D2, E2); D2, R2, E2, _ = B_([load(s, dropflat=True) for s in REG]); out('   拿掉收盤競價根', D2, E2)
    print('判定 X3b', judge(M[0], M[1], a[0], b[0], 3, None, r[0][0] >= 1), '95% 區間', np.round(ci(M[0], M[1]), 2))
