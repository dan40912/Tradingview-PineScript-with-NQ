# 偷看未來檢查：把資料截斷在某一刻，重算後最後一根的所有訊號／條件／特徵要和完整資料一樣
import sys,feats,core
from core import *
full=Mkt();F=feats.all_feats(full);r=np.random.default_rng(int(sys.argv[1]));bad={};N=0
o=core.load
for cut in r.choice(np.flatnonzero(full.ent>30000),12,replace=False):
    t=full.B["end"][cut]
    def ld(sym,t=t):
        D=o(sym);k=D["ms"]<t;return {a:b[k] for a,b in D.items()}
    core.load=ld;feats.load=ld;M2=Mkt();G=feats.all_feats(M2);core.load=o;feats.load=o
    assert M2.B["b"][-1]==full.B["b"][cut]
    for s in (0,1):
        for g in (0,1,2):
            for k in F[s][g]:
                N+=1;x,y=float(F[s][g][k][cut]),float(G[s][g][k][-1])
                if not (x==y or (np.isnan(x) and np.isnan(y)) or abs(x-y)<1e-3*max(1,abs(x))): bad[(s,k)]=bad.get((s,k),0)+1
print(N,"次檢查，不一致",sum(bad.values()),bad)
