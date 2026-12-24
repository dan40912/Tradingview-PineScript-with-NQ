from w_core import *
N, E, ds, ok, seg = data(); s = V.signals(N, E, ok); print('六點筆數', len(s), np.bincount(seg[s.day]))
r = run(N, s.ei, s.dir, 55, 145, asia=s.asia.to_numpy()); print('自己的出場和 v_core 不同的筆數', int((np.abs(r[:, 0] - s.pts) > 1e-9).sum()), '原因', np.unique(r[:, 1], return_counts=True))
print('可交易日', [int((ok & (seg == i)).sum()) for i in range(4)], ds[0], ds[-1])
K, D, I, r = everyday(N, ok, seg, 55, 145); g = seg[K] < 3; print('每天都做', len(K), 'S1～S3', g.sum(), '每筆未扣成本', r[g, 0].mean())
r2 = np.load('/tmp/claude-0/s/680973199575/scratchpad/r01_verify_cache/NQ.npz'); print('和上一份快取一致', all(np.array_equal(r2[k], N[k], equal_nan=True) for k in r2.files if r2[k].dtype.kind in 'fi'))
s.to_pickle(S + 'sig.pkl')
