from rt2 import *
for s in ("NQ","ES"):
    g=setup(s); T=real(g); 
    for nm,ss in SEGS.items():
        q=T[T.seg.isin(ss)]; print(s,nm,len(q),round(q.p.mean()-g.cost,2),round(tt(q.p-g.cost),2))
    for k in ("S1","S2"): q=T[T.seg==k]; print(k,len(q),q.p.mean()-g.cost,tt(q.p-g.cost))
