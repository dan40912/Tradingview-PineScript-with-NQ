import sys,csv
from port import *
@njit(cache=True)
def sim(ms,o,h,l,c,ent,ddl,sd,key,k,W,lim,rc=False):
    """逐筆照順序：掛單中或持倉中不接新訊號；當天再輸一筆會超過 -3000 就不做。回傳 狀態(0沒輪到 1成交 2沒成交) 進場價 進場idx 出場idx 出場價 mfe mae"""
    n=len(ent);S=np.zeros(n,np.int8);R=np.full((n,6),np.nan);busy=-1;day=-1;r=0.
    for q in range(n):
        i=ent[q]
        if ms[i]<=busy: continue
        if key[q]!=day: day=key[q];r=0.
        if r-2948<-3000: continue
        L=sd[q]==0;D=1. if L else -1.;ref=c[i-1] if rc else o[i];t0=ms[i];j=i;f=-1;e=0.;op=False;lastt=t0
        while j<len(ms) and ms[j]<ddl[q]:
            if ms[j]>=t0+(k+W)*60000: break
            lastt=ms[j]
            if ms[j]>=t0+k*60000:
                if not lim: f=j;e=o[j];op=True;break
                op=(o[j]<=ref) if L else (o[j]>=ref)
                if op: f=j;e=o[j];break
                if (l[j]<ref) if L else (h[j]>ref): f=j;e=ref;break
            if lim and ((h[j]>=ref+55) if L else (l[j]<=ref-55)): break
            j+=1
        if f<0: S[q]=2;busy=lastt;continue
        tp=e+D*55;sl=e-D*145;j=f;mfe=0.;mae=0.
        while True:
            if ms[j]>ddl[q]: x=o[j];break
            mae=max(mae,(e-l[j]) if L else (h[j]-e))
            if (l[j]<=sl) if L else (h[j]>=sl): x=o[j] if j>f and ((o[j]<sl) if L else (o[j]>sl)) else sl;break
            mfe=max(mfe,min(55.,(h[j]-e) if L else (e-l[j])))
            if (j>f or op) and ((h[j]>=tp) if L else (l[j]<=tp)): x=tp;break
            if ms[j]==ddl[q]: x=c[j];break
            j+=1
        S[q]=1;R[q,0]=e;R[q,1]=f;R[q,2]=j;R[q,3]=x;R[q,4]=mfe;R[q,5]=min(mae,abs(x-e) if x==sl else 145.);busy=ms[j];r+=D*(x-e)*20-48
    return S,R
class Plan:
    def __init__(s,M,t=20,new=True,k=1,lim=True,W=15,rc=None):
        rc=lim if rc is None else rc
        b=base(M);g=Sig(M);A=g.a14;q=A[b[0]]>=t;I,sd,nm=b[0][q],b[1][q],b[2][q]
        if new: r=A[g.I]>=t;I=np.r_[I,g.I[r]];sd=np.r_[sd,np.zeros(r.sum(),int)];nm=np.r_[nm,np.full(r.sum(),"早盤掃低多")]
        o=np.lexsort((nm=="早盤掃低多",I));s.I,s.sd,s.nm=I[o],sd[o],nm[o];D=M.D;s.M=M;s.A=A
        s.S,s.R=sim(D["ms"],D["o"],D["h"],D["l"],D["c"],M.ent[s.I],M.ddl[s.I],s.sd,M.key[s.I],k,W,lim,rc);g=s.S==1;s.g=g
        s.p=(np.where(s.sd==0,1,-1)*(s.R[:,3]-s.R[:,0])*20-48)[g];s.k=M.key[s.I][g];s.mfe=s.R[g,4];s.mae=s.R[g,5];s.vol=np.array([LV[x]["vol"] if x in LV and LV[x]["vol"] else 1. for x in s.k],float);s.vol=np.where(np.isnan(s.vol),1,s.vol)
def show(nm,P):
    x=stat(P.p);print(f"{nm}\n   {fmt(P.p,P.k)}\n   合計 {P.p.sum():.0f}｜回撤 {x[4]:.0f}｜每週 {len(P.p)/153.6:.1f} 筆｜訊號 {int((P.S>0).sum())} 沒成交 {int((P.S==2).sum())}")
@njit(cache=True)
def acct(st,en,p,mfe,mae,vol,starts,N,volscale,cut,target,maxd):
    ps=bu=0;days=[0.]
    for t in range(starts.shape[0]):
        eq=0.;pk=0.;best=0.;dn=0;fin=0
        for b in range(starts.shape[1]):
            for d in range(starts[t,b],starts[t,b]+20):
                d2=d%len(st);dn+=1;dp=0.
                for j in range(st[d2],en[d2]):
                    v=min(3.,max(1.,vol[j])) if volscale else 1.;u=(pk-eq)/6000;q=max(1,round(N/v*((.25 if u>2/3 else .5 if u>1/3 else 1.) if cut else 1.)))
                    pk=max(pk,eq+mfe[j]*2*q)
                    if eq-mae[j]*2*q<=pk-6000 or dp-mae[j]*2*q<=-3000: fin=-1;break
                    eq+=p[j]/10*q;dp+=p[j]/10*q;pk=max(pk,eq)
                if fin: break
                best=max(best,dp)
                if eq>=target and best<=.3*eq: fin=1;break
                if dn>=maxd: fin=2;break
            if fin: break
        if fin==1: ps+=1;days.append(dn)
        elif fin==-1: bu+=1
    return ps,bu,np.median(np.array(days[1:])) if len(days)>1 else np.nan
if __name__=="__main__":
    M=Mkt();alld=np.unique(M.key[M.ent>=0]);PL={}
    for k in (0,1,2,3): 
        PL["now",k]=Plan(M,0,False,k,False);show(f"慢{k}分 現在的做法（v18.1、市價）",PL["now",k]);PL["new",k]=Plan(M,20,True,k,True);show(f"慢{k}分 新方案",PL["new",k])
    P=PL["new",1];g=P.g
    print("\n新方案 慢1分 各進場點")
    for K in dict.fromkeys(P.nm): q=P.nm[g]==K;print("  ",K,"/".join(sorted({["多","空"][x] for x in P.sd[g][q]})),fmt(P.p[q],P.k[q]))
    print("拆解（都慢1分）");show("  只換限價單",Plan(M,0,False,1,True));show("  限價單＋ATR>=20",Plan(M,20,False,1,True));show("  限價單＋新進場點",Plan(M,0,True,1,True))
    rng=np.random.default_rng(3);B=lambda P:[np.bincount(np.searchsorted(alld,P.k),w,minlength=len(alld)) for w in (np.ones(len(P.p)),(P.p>0)*1.,P.p)]
    for nm,q in (("全期",0),("只看 2026 起",20260101)):
        s=alld>=q;W=rng.multinomial(s.sum(),np.ones(s.sum())/s.sum(),5000)
        for k in (1,3): a,b=[[W@x[s] for x in B(PL[z,k])] for z in ("now","new")];dw=100*(b[1]/b[0]-a[1]/a[0]);ds=b[2]-a[2];print(nm,f"慢{k}分 新−舊 勝率差",np.round(np.quantile(dw,[.025,.5,.975]),1),"合計差",np.round(np.quantile(ds,[.025,.5,.975])),"勝率較高機率",round((dw>0).mean(),3),"賺較多機率",round((ds>0).mean(),3),"｜新方案勝率95%",np.round(np.quantile(100*b[1]/b[0],[.025,.975]),1),"每筆95%",np.round(np.quantile(b[2]/b[0],[.025,.975])))
    mm=lambda P:(lambda u:[(int(x),round(P.p[P.k//100==x].sum())) for x in u])(np.unique(P.k//100));z=mm(P);print("新方案 月損益 賺錢月份",sum(v>0 for _,v in z),"/",len(z),"最差",sorted(z,key=lambda v:v[1])[:4]);z=mm(PL["now",1]);print("現在 月損益 賺錢月份",sum(v>0 for _,v in z),"/",len(z),"最差",sorted(z,key=lambda v:v[1])[:4])
    sg=P.p<-2000;r=m=0
    for x in sg: r=r+1 if x else 0;m=max(m,r)
    print("最多連續止損",m)
    print("\n帳戶模擬（$6,000 回落、單日 $3,000、目標 $9,000、一致性 30%；120 個交易日內）");ST=rng.integers(0,len(alld),(4000,10))
    def ac(P,p,N,ST=ST): st=np.searchsorted(P.k,alld);en=np.searchsorted(P.k,alld,side="right");a=acct(st,en,p,P.mfe,P.mae,P.vol,ST,N,True,True,9000.,120);return f"{100*a[0]/len(ST):.0f}%/{100*a[1]/len(ST):.0f}%/{a[2]:.0f}天"
    for nm in ("now","new"):
        P=PL[nm,1];bad=P.p.copy();w=np.flatnonzero(P.p>1000);x=rng.choice(w,int(.08*len(w)),replace=False);bad[x]=-2948;Pb=type("Z",(),dict(k=P.k,mfe=P.mfe,mae=np.where(np.isin(np.arange(len(bad)),x),145,P.mae),vol=P.vol))
        for N in (2,3,4,5,6,8,10): print("  ",{"now":"現在","new":"新方案"}[nm],f"基準{N}口 達標/出局/中位天數：歷史",ac(P,P.p,N),"｜勝率打折(止盈的8%改成止損)",ac(Pb,bad,N))
    with open("new_plan_trades.csv","w",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f);w.writerow(["交易日","訊號時間(美東)","進場點","方向","訊號價","成交價","TP","SL","出場價","損益點數","10口MNQ損益","5分ATR"]);P=PL["new",1];off=M.D["off"]
        for q in np.flatnonzero(P.g):
            i=M.ent[P.I[q]];m=M.D["m"][i];z=off[i];e,x=P.R[q,0]-z,P.R[q,3]-z;d=1 if P.sd[q]==0 else -1;w.writerow([M.key[P.I[q]],f"{m//60:02d}:{m%60:02d}",P.nm[q],"多" if d==1 else "空",M.D["o"][i]-z,e,e+55*d,e-145*d,x,d*(x-e),d*(x-e)*20-48,round(P.A[P.I[q]],1)])
