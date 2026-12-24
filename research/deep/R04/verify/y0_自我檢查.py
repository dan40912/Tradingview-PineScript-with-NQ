"""自我檢查：把這裡的引擎（y_core、y2_X2）改成不縮放，餵 NQ、ES 1 分 K，看能不能重現 R01、R02 核對過的 645 筆六點與 119＋8 筆 IB30。"""
import y_core as Y; from y2_X2 import *
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/R01/verify'); import v_core as V
def mk(sym):
    f = S + sym + '_g.npz'
    if not os.path.exists(f):
        d = V.load(sym); days = np.unique(d.td); G = np.full((5, len(days), 1440), np.nan); k = np.searchsorted(days, d.td); j = ((d.m - 1080) % 1440).to_numpy()
        for q, c in enumerate(('open', 'high', 'low', 'close', 'volume')): G[q, k, j] = d[c].to_numpy(float)
        np.savez(f, days=days, G=G)
    X = prep(load(sym, vabin='不縮放', exact=True)); a = X['adr'].copy(); ds = dates(X['days']).strftime('%Y-%m-%d').to_numpy()
    X['okd'] = np.array([x not in V.HOL and x not in V.ROLL and x != '2025-11-28' for x in ds]); X['vr'] = np.nan_to_num(a / 255.2); X['adr'] = np.full(len(a), 255.2); return X, ds
N, ds = mk('NQ'); E, _ = mk('ES'); r = both(N, E, N['lev'], E['lev']); s4 = ds[r[:, 0].astype(int)] >= '2026-11-12'
for nm, f in SET.items():
    for z, m in (('S1～S3', ~s4), ('S4', s4)): w = r[f(r) & m]; print(nm, z, len(w), '筆 未扣成本', round(w[:, 4].mean(), 2), '優勢', round(w[:, 5].mean(), 2))
