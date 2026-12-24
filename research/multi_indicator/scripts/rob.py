import pickle,sys
from core import *
import feats
from feats import *
def s7(M,k=3,rt=50,sm=3.,s=1,z=2,smode="both"):
    B=M.B;o,h,l,c=(B["o"],B["h"],B["l"],B["c"]) if s==1 else (-B["o"],-B["l"],-B["h"],-B["c"]);a=rma(tr(h,l,c),14)
    q=smc(o,h,l,c,a,k);sig=(l<q[1])&(c>q[1])
    if rt: sig&=rsi(c,14)>rt
    if sm: sig&=supertrend(h,l,c,a,sm)==1
    return np.flatnonzero(sig&(M.ent>=0)&(M.se==z))
def ev(M,I,s=0): 
    g=pick(I,np.full(len(I),s),M.P,M.X,M.ent,M.key);return I[g]
def show(nm,M,I,s=0): I=ev(M,I,s);print(f"  {nm:<30}",fmt(M.P[s,I],M.key[I]))
w=sys.argv[1]
if w=="param":
    M=Mkt();print("參數變化")
    for k in (2,3,4,5,6): show(f"擺動左右{k}根",M,s7(M,k))
    for r in (0,40,45,50,55,60): show(f"RSI>{r}",M,s7(M,3,r))
    for m in (0,1.5,2,2.5,3,3.5,4): show(f"Supertrend倍數{m}",M,s7(M,3,50,m))
    for z,n in enumerate(["亞洲","倫敦","早盤","午盤"]): show("時段 "+n,M,s7(M,z=z))
    show("做空鏡像",M,s7(M,s=-1),1)
    I=ev(M,s7(M));e=M.ent[I];mm=M.D["m"][e]
    for a,b in ((575,600),(600,630),(630,660),(660,691)): q=(mm>=a)&(mm<b);print("   進場",f"{a//60}:{a%60:02d}-{b//60}:{b%60:02d}",fmt(M.P[0,I[q]],M.key[I[q]]))
    dd=[d for d in json.load(open(S+"dec.json")) if d["take"]];dk={d["key"] for d in dd if d["dir"]==1 and 575<=0+d["ms"]%1 or True};
    st={d["ms"] for d in dd};print("   和 v18.1 同一分鐘的單",sum(int(M.D["ms"][x]) in st for x in e),"/",len(e))
    kq=M.key[I]//100;qq=(M.key[I]//10000)*10+((M.key[I]//100%100)-1)//3+1
    print("   各季",[(int(x),int((qq==x).sum()),round(100*(M.P[0,I][qq==x]>0).mean()),round(M.P[0,I][qq==x].sum())) for x in np.unique(qq)]);print("   出場",{x:int((M.W[0,I]==x).sum()) for x in (1,-1,0)})
if w=="delay":
    print("晚進場／成本");
    for d in (0,1,2,3,5): M=Mkt(delay=d);show(f"晚{d}分",M,s7(M))
    M=Mkt(cost=96.);show("成本加倍",M,s7(M));M=Mkt(cost=48+40.);show("多2點滑價",M,s7(M))
if w=="es":
    N=load("NQ");E=load("ES")
    def adr(D): r=(D["m"]>=570)&(D["m"]<960);k=D["key"][r];st=np.r_[0,np.flatnonzero(np.diff(k))+1];return np.median(np.maximum.reduceat(D["h"][r],st)-np.minimum.reduceat(D["l"][r],st))
    r=adr(E)/adr(N);print("ES／NQ 振幅比",r,"TP",55*r,"SL",145*r)
    for f in (r,): 
        M=Mkt("ES",tp=round(55*f*4)/4,sl=round(145*f*4)/4,ptv=20/f,cost=48.);
        for z,n in ((2,"早盤"),(3,"午盤"),(1,"倫敦")): show("ES "+n+" S7多",M,s7(M,z=z))
        show("ES 早盤 只有掃低",M,s7(M,3,0,0));show("ES 早盤 S7空",M,s7(M,s=-1),1);q=np.flatnonzero((M.ent>=0)&(M.se==2));print("   ES 早盤每根都做多",fmt(M.P[0,q],M.key[q]))
if w=="atr":
    M=Mkt();a=rma(tr(M.B["h"],M.B["l"],M.B["c"]),14);dec=[d for d in json.load(open(S+"dec.json")) if d["take"]];ix={int(M.D["ms"][e]):i for i,e in enumerate(M.ent) if e>=0}
    I=np.array([ix[d["ms"]] for d in dec]);sd=np.array([0 if d["dir"]==1 else 1 for d in dec]);p=M.P[sd,I];k=M.key[I];kd=np.array([d["kind"] for d in dec]);A=a[I]
    for t in (0,10,15,18,20,22,25,28,30,35,40,50): q=A>=t;x=p[q];print(f"  ATR5>={t:<3}",fmt(x,k[q]),"合計",round(x.sum()),"回撤",round(stat(x)[4]))
    print("  低波動 ATR<25 的單",fmt(p[A<25],k[A<25]));
    for K in dict.fromkeys(kd): print("  ",K,"全部",fmt(p[kd==K],k[kd==K]));q=(kd==K)&(A>=25);print("      ATR>=25",fmt(p[q],k[q]))
    q=np.flatnonzero((M.ent>=0)&(a>=25));print("  對照：高波動每根都做 多",fmt(M.P[0,q],M.key[q]));print("  對照：高波動每根都做 空",fmt(M.P[1,q],M.key[q]))
if w=="nulls":
    import glob
    Q=np.load("sweep.npy")
    def cnt(Q,t,n0): n=Q[:,5::3];wr=100*Q[:,6::3]/np.maximum(n,1);p=Q[:,7::3];return int(((n[:,0]>=40)&(n[:,1]>=40)&(n[:,2]>=40)&(wr[:,:3]>=t).all(1)&(p[:,:3]>0).all(1)).sum())
    print("三段各>=40筆、勝率都>=t 的組合數：真實 vs 運氣對照")
    for t in (74,75,76,77,78,79): print("  t",t,"真實",cnt(Q,t,40),"對照",[cnt(np.load(f),t,40) for f in sorted(glob.glob("null_*.npy"))])
