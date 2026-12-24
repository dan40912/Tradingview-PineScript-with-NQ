import numpy as np, json, sys
from numba import njit
import os
S=os.environ.get("MI_DIR",os.getcwd()).rstrip("/")+"/"   # 放 nqv.bin 等中間檔的資料夾
ROLLS=set(json.load(open(S+"roll.json")))
GAP={"NQ":[(20240312,253.75),(20240618,278.25),(20240917,235.5),(20241217,300.5)],"ES":[]}
def gaps(sym):
    out=[]
    for ln in open(S+"eng/data/NQ_ES_rollover.csv",encoding="utf-8-sig").read().split("\n")[1:]:
        f=ln.strip().split(",")
        if f[0]==sym: out.append((int(f[1].replace("-","")),float(f[8])))
    out.append((20261215,277.5 if sym=="NQ" else 64.5)); return out
def load(sym):
    a=np.fromfile(S+("nqv.bin" if sym=="NQ" else "esv.bin")).reshape(-1,8)
    ms=a[:,0].astype(np.int64);key=a[:,6].astype(np.int64);m=a[:,7].astype(np.int64)
    off=np.zeros(len(ms))
    for d,g in gaps(sym): off[key<d]+=g          # 換月價差往回補，指標才不會被跳空弄亂
    return dict(ms=ms,key=key,m=m,off=off,o=a[:,1]+off,h=a[:,2]+off,l=a[:,3]+off,c=a[:,4]+off,v=a[:,5])
def bars(D,mins):
    b=D["ms"]//(mins*60000);st=np.r_[0,np.flatnonzero(np.diff(b))+1];en=np.r_[st[1:],len(b)]-1
    return dict(b=b[st],st=st,en=en,o=D["o"][st],h=np.maximum.reduceat(D["h"],st),l=np.minimum.reduceat(D["l"],st),c=D["c"][en],v=np.add.reduceat(D["v"],st),key=D["key"][st],m=D["m"][st],end=(b[st]+1)*mins*60000,off=D["off"][st])
def sess(m):   # 進場分鐘 → 時段：0 亞洲 1 倫敦 2 早盤 3 午盤 -1 不做
    s=np.full(len(m),-1);s[(m>=1085)|(m<=120)]=0;s[(m>=180)&(m<=480)]=1;s[(m>=575)&(m<=690)&~((m>=598)&(m<=602))]=2;s[(m>=750)&(m<=870)]=3;return s
DDL=np.array([179,509,749,949])
@njit(cache=True)
def outcomes(ms,o,h,l,c,ent,ddl,tp,sl,ptv,cost):
    n=len(ent);P=np.full((2,n),np.nan);X=np.full((2,n),-1,np.int64);W=np.zeros((2,n),np.int8)
    for s in range(2):
        d=1.0 if s==0 else -1.0
        for k in range(n):
            i=ent[k]
            if i<0: continue
            e=o[i];t=e+d*tp;x=e-d*sl;j=i
            while j<len(ms):
                if ms[j]>ddl[k]: P[s,k]=d*(o[j]-e)*ptv-cost;X[s,k]=j;break
                if (l[j]<=x) if s==0 else (h[j]>=x):
                    q=x
                    if j>i and ((o[j]<x) if s==0 else (o[j]>x)): q=o[j]
                    P[s,k]=d*(q-e)*ptv-cost;X[s,k]=j;W[s,k]=-1;break
                if (h[j]>=t) if s==0 else (l[j]<=t): P[s,k]=tp*ptv-cost;X[s,k]=j;W[s,k]=1;break
                if ms[j]==ddl[k]: P[s,k]=d*(c[j]-e)*ptv-cost;X[s,k]=j;break
                j+=1
    return P,X,W
@njit(cache=True)
def pick(idx,side,P,X,ent,key):   # 同時一筆；當天已實現-2948<-3000 就不做；同一根兩邊都有訊號取第一個
    out=np.zeros(len(idx),np.bool_);last=-1;day=-1;r=0.0
    for q in range(len(idx)):
        k=idx[q];s=side[q]
        if ent[k]<=last or np.isnan(P[s,k]): continue
        if key[k]!=day: day=key[k];r=0.0
        if r-2948<-3000: continue
        out[q]=True;last=X[s,k];r+=P[s,k]
    return out
@njit(cache=True)
def shock30(ms,d5,ent):
    out=np.zeros(len(ent))
    for k in range(len(ent)):
        i=ent[k];j=i-1;t0=ms[i]-1800000;mx=0.0
        while j-5>=0 and ms[j-5]>=t0:
            if d5[j]>mx: mx=d5[j]
            j-=1
        out[k]=mx
    return out
class Mkt:
    def __init__(s,sym="NQ",tp=55.,sl=145.,ptv=20.,cost=48.,delay=0):
        D=s.D=load(sym);B=s.B=bars(D,5);n=len(B["b"])
        e=B["en"]+1+delay;ok=e<len(D["ms"]);e=np.where(ok,e,0);ok&=(D["ms"][e]-B["end"]<=(1+delay)*60000)
        em=D["m"][e];s.se=np.where(ok,sess(np.where(ok,(em-delay)%1440,0)),-1)
        ekey=D["key"][e];ok&=(s.se>=0)&~np.isin(ekey,list(ROLLS))
        # 暴衝：和引擎同定義，進場前 30 分鐘的 1 分K 收盤，任 5 根相差 >= 250 點
        c=D["c"];ms=D["ms"];d5=np.zeros(len(c));d5[5:]=np.abs(c[5:]-c[:-5])
        s.shock=shock30(ms,d5,e);ok&=s.shock<250*(tp/55)
        # 午盤：半天假日不做
        rth={};
        r=(D["m"]>=570)&(D["m"]<=959);kk,ct=np.unique(D["key"][r],return_counts=True);full=kk[ct>=370];ok&=~((s.se==3)&~np.isin(ekey,full))
        s.ent=np.where(ok,e,-1);dd=np.where(s.se>=0,DDL[np.maximum(s.se,0)],0);s.ddl=D["ms"][e]+((dd-em)%1440)*60000
        s.key=ekey;s.P,s.X,s.W=outcomes(D["ms"],D["o"],D["h"],D["l"],D["c"],s.ent,s.ddl,tp,sl,ptv,cost)
PER=[("2024",20240101,20241231),("2025",20250101,20251231),("驗證26",20260101,20261111),("新",20261112,20261231)]
def stat(p):
    n=len(p)
    if n==0: return (0,np.nan,np.nan,0.,0.)
    e=np.cumsum(p);dd=(e-np.maximum.accumulate(np.r_[0,e])[1:]).min()
    return (n,100*(p>0).mean(),p.mean(),p.sum(),dd)
def fmt(p,k):
    out=[]
    for nm,a,b in PER+[("全",0,99999999)]:
        q=(k>=a)&(k<=b);t=stat(p[q]);out.append(f"{nm}:{t[0]}筆 {t[1]:.1f}% {t[2]:+.0f}")
    return " | ".join(out)
