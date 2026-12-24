# 下單方式：市價 vs 掛訊號價限價單（15 分鐘），AI 慢 0～3 分鐘
from port import *
M=Mkt();b=base(M);s=Sig(M);A=s.a14;q=A[b[0]]>=20;r=A[s.I]>=20;I,sd,t=merge(M,[(b[0][q],b[1][q]),(s.I[r],np.zeros(r.sum(),int))]);D=M.D;ms,o,h,l,c=[D[x].tolist() if 0 else D[x] for x in ("ms","o","h","l","c")];K=M.key[I]
@njit
def go(ms,o,h,l,c,ent,ddl,sd,k,W,d,fix,mkt):
    R=np.full(len(ent),np.nan)
    for n in range(len(ent)):
        i=ent[n];L=sd[n]==0;D=1. if L else -1.;ref=o[i];p=ref-D*d;j=i;f=-1;e=0.;op=False;t0=ms[i]
        while j<len(ms) and ms[j]<ddl[n]:
            if ms[j]>=t0+k*60000:
                if mkt: f=j;e=o[j];op=True;break
                if ms[j]>=t0+(k+W)*60000: break
                op=(o[j]<=p) if L else (o[j]>=p)
                if op: f=j;e=o[j];break
                if (l[j]<p) if L else (h[j]>p): f=j;e=p;break
            if not mkt and ((h[j]>=ref+55) if L else (l[j]<=ref-55)): break
            j+=1
        if f<0: continue
        bb=ref if fix else e;tp=bb+D*55;sl=bb-D*145;j=f
        while True:
            if ms[j]>ddl[n]: x=o[j];break
            if (l[j]<=sl) if L else (h[j]>=sl): x=o[j] if j>f and ((o[j]<sl) if L else (o[j]>sl)) else sl;break
            if (j>f or op) and ((h[j]>=tp) if L else (l[j]<=tp)): x=tp;break
            if ms[j]==ddl[n]: x=c[j];break
            j+=1
        R[n]=D*(x-e)*20-48
    return R
for k in (0,1,2,3):
    for nm,a in (("市價",(15,0,False,True)),("限價＝訊號價，TP/SL照訊號價",(15,0,True,False)),("限價＝訊號價，TP/SL照成交價",(15,0,False,False)),("限價再好10點",(15,10,True,False))):
        R=go(ms,o,h,l,c,M.ent[I],M.ddl[I],sd,k,a[0],float(a[1]),a[2],a[3]);g=~np.isnan(R);print(f"慢{k}分 {nm:<18}",fmt(R[g],K[g]),"合計",round(R[g].sum()),"回撤",round(stat(R[g])[4]))
