from core import *
LV={d["key"]:d for d in json.load(open(S+"lv.json"))}
@njit(cache=True)
def ema(x,n):
    a=2/(n+1);y=np.empty(len(x));y[0]=x[0]
    for i in range(1,len(x)): y[i]=y[i-1]+a*(x[i]-y[i-1])
    return y
@njit(cache=True)
def rma(x,n):
    y=np.empty(len(x));y[0]=x[0]
    for i in range(1,len(x)): y[i]=y[i-1]+(x[i]-y[i-1])/n
    return y
@njit(cache=True)
def rmax(x,n):
    y=np.empty(len(x))
    for i in range(len(x)):
        m=-np.inf
        for j in range(max(0,i-n+1),i+1):
            if x[j]>m: m=x[j]
        y[i]=m
    return y
def rmin(x,n): return -rmax(-x,n)
def sma(x,n):
    c=np.cumsum(np.r_[0.,x]);y=np.empty(len(x));y[:n]=x[:n];y[n-1:]=(c[n:]-c[:-n])/n;return y
def std(x,n): return np.sqrt(np.maximum(sma((x-x.mean())**2,n)-sma(x-x.mean(),n)**2,0))
def lag(x,k=1): y=np.roll(x,k);y[:k]=x[0];return y
def xup(a,b): return (a>b)&(lag(a)<=lag(b))
def rsi(c,n):
    d=np.r_[0,np.diff(c)];u=rma(np.maximum(d,0),n);w=rma(np.maximum(-d,0),n);return 100*u/np.maximum(u+w,1e-9)
def tr(h,l,c): p=lag(c);return np.maximum(h,p)-np.minimum(l,p)
def dmi(h,l,c,n=14):
    up=np.r_[0,np.diff(h)];dn=-np.r_[0,np.diff(l)];pm=np.where((up>dn)&(up>0),up,0.);mm=np.where((dn>up)&(dn>0),dn,0.);a=rma(tr(h,l,c),n)
    p=100*rma(pm,n)/a;m=100*rma(mm,n)/a;return p,m,rma(100*np.abs(p-m)/np.maximum(p+m,1e-9),n)
@njit(cache=True)
def supertrend(h,l,c,a,k):
    n=len(c);d=np.ones(n,np.int8);up=(h+l)/2+k*a;lo=(h+l)/2-k*a;U=up.copy();L=lo.copy()
    for i in range(1,n):
        L[i]=max(lo[i],L[i-1]) if c[i-1]>L[i-1] else lo[i]
        U[i]=min(up[i],U[i-1]) if c[i-1]<U[i-1] else up[i]
        d[i]=1 if c[i]>U[i-1] else (-1 if c[i]<L[i-1] else d[i-1])
    return d
@njit(cache=True)
def psar(h,l):
    n=len(h);d=np.ones(n,np.int8);s=l[0];ep=h[0];af=.02
    for i in range(1,n):
        s=s+af*(ep-s)
        if d[i-1]==1:
            s=min(s,l[i-1],l[max(0,i-2)])
            if l[i]<s: d[i]=-1;s=ep;ep=l[i];af=.02
            else:
                d[i]=1
                if h[i]>ep: ep=h[i];af=min(.2,af+.02)
        else:
            s=max(s,h[i-1],h[max(0,i-2)])
            if h[i]>s: d[i]=1;s=ep;ep=h[i];af=.02
            else:
                d[i]=-1
                if l[i]<ep: ep=l[i];af=min(.2,af+.02)
    return d
@njit(cache=True)
def smc(o,h,l,c,atr,k):
    # 擺動高低（左右各 k 根，晚 k 根才確認）→ BOS／CHoCH、FVG、OB。全部只用已收盤的 K 棒
    n=len(c);sh=np.full(n,np.nan);sl=np.full(n,np.nan);psl=np.full(n,np.nan);psh=np.full(n,np.nan);st=np.zeros(n,np.int8)
    bos=np.zeros(n,np.bool_);cho=np.zeros(n,np.bool_);fvgN=np.zeros(n,np.bool_);fvgT=np.zeros(n,np.bool_);obT=np.zeros(n,np.bool_);disp=np.zeros(n,np.bool_);slb=np.zeros(n,np.int64)
    H=np.nan;L=np.nan;PH=np.nan;PL=np.nan;s=0;fT=np.nan;fB=np.nan;fi=-999;oT=np.nan;oB=np.nan;oi=-999;brk=True;Li=0
    for i in range(n):
        q=i-k
        if q>=k:
            a=True;b=True
            for j in range(q-k,q+k+1):
                if h[j]>h[q]: a=False
                if l[j]<l[q]: b=False
            if a: PH=H;H=h[q];brk=False
            if b: PL=L;L=l[q];Li=q
        if not np.isnan(H) and c[i]>H and not brk:
            bos[i]=True;cho[i]=(s==-1);s=1;brk=True
            for j in range(i,max(-1,i-12),-1):     # 突破前最後一根反向 K＝OB
                if c[j]<o[j]: oT=h[j];oB=l[j];oi=i;break
        if not np.isnan(L) and c[i]<L: s=-1
        disp[i]=(c[i]-o[i])>1.5*atr[i-1] if i>0 else False
        # FVG 回測：先判斷舊的，再更新新的
        if i-fi<=48 and i>fi and l[i]<=fT:
            if c[i]>=fB: fvgT[i]=True
            fi=-999
        if i-oi<=60 and i>oi and l[i]<=oT:
            if c[i]>=oB: obT[i]=True
            oi=-999
        if i>=2 and l[i]>h[i-2] and l[i]-h[i-2]>0.1*atr[i-1]: fvgN[i]=True;fT=l[i];fB=h[i-2];fi=i
        sh[i]=H;sl[i]=L;psl[i]=PL;psh[i]=PH;st[i]=s;slb[i]=Li
    return sh,sl,psh,psl,st,bos,cho,fvgN,fvgT,obT,disp,slb
@njit(cache=True)
def sessions(m,key,wd,o,h,l,c,v):
    # 每根 5 分K 收盤當下已知的當日價位。m＝開棒分鐘
    n=len(m);N=22;R=np.full((N,n),np.nan);XX=np.full((6,n),np.nan)
    cur=np.full(N,np.nan);day=-1;pv=0.;vv=0.;pv2=0.;rp=0.;rv=0.;rp2=0.;dh=np.nan;dl=np.nan;wkH=np.nan;wkL=np.nan;pwH=np.nan;pwL=np.nan;wp=0.;wv=0.
    RH=np.nan;RL=np.nan;RC=np.nan;PH=np.nan;PL=np.nan;PC=np.nan;lastm=0
    for i in range(n):
        if key[i]!=day:
            if not np.isnan(RH): PH=RH;PL=RL;PC=RC
            RH=np.nan;RL=np.nan;RC=np.nan
            newwk = i==0 or wd[i]<wd[i-1]
            if newwk: pwH=wkH;pwL=wkL;wkH=np.nan;wkL=np.nan;wp=0.;wv=0.
            day=key[i];cur[:]=np.nan;pv=vv=pv2=rp=rv=rp2=0.;dh=np.nan;dl=np.nan
        x=m[i];tp=(h[i]+l[i]+c[i])/3;pv+=tp*v[i];vv+=v[i];pv2+=tp*tp*v[i];wp+=tp*v[i];wv+=v[i]
        dh=h[i] if np.isnan(dh) else max(dh,h[i]);dl=l[i] if np.isnan(dl) else min(dl,l[i])
        wkH=h[i] if np.isnan(wkH) else max(wkH,h[i]);wkL=l[i] if np.isnan(wkL) else min(wkL,l[i])
        def_=(x>=1080 or x<180)
        if def_:
            cur[0]=h[i] if np.isnan(cur[0]) else max(cur[0],h[i]);cur[1]=l[i] if np.isnan(cur[1]) else min(cur[1],l[i])
        if 180<=x<510:
            cur[2]=h[i] if np.isnan(cur[2]) else max(cur[2],h[i]);cur[3]=l[i] if np.isnan(cur[3]) else min(cur[3],l[i])
        if x>=1080 or x<570:
            cur[4]=h[i] if np.isnan(cur[4]) else max(cur[4],h[i]);cur[5]=l[i] if np.isnan(cur[5]) else min(cur[5],l[i])
        if x==0: cur[6]=o[i]
        if x==510: cur[7]=o[i]
        if x==570: cur[8]=o[i]
        if 570<=x<960:
            RH=h[i] if np.isnan(RH) else max(RH,h[i]);RL=l[i] if np.isnan(RL) else min(RL,l[i]);RC=c[i];rp+=tp*v[i];rv+=v[i];rp2+=tp*tp*v[i]
            if x<575: cur[9]=RH;cur[10]=RL
            if x<585: cur[11]=RH;cur[12]=RL
            if x<600: cur[13]=RH;cur[14]=RL
            if x<630: cur[15]=RH;cur[16]=RL
        for j in range(17): R[j,i]=cur[j]
        w=pv/vv if vv>0 else c[i]
        R[17,i]=w;R[18,i]=np.sqrt(max(pv2/vv-w*w,0)) if vv>0 else 0
        if rv>0: R[19,i]=rp/rv
        R[20,i]=dh;R[21,i]=dl
        XX[0,i]=PH;XX[1,i]=PL;XX[2,i]=PC;XX[3,i]=pwH;XX[4,i]=pwL;XX[5,i]=wp/wv if wv>0 else c[i]
        lastm=x
    return R,XX
import datetime
def build(M,E,s):
    """s=+1 原價；s=-1 鏡像（做空＝在鏡像圖上做多）。回傳 訊號 T、背景條件 C、連續特徵 X"""
    B=M.B;n=len(B["b"]);sg=lambda o,h,l,c:(o,h,l,c) if s==1 else (-o,-l,-h,-c)
    o,h,l,c=sg(B["o"],B["h"],B["l"],B["c"]);v=B["v"];m=B["m"];key=B["key"]
    uk,iv=np.unique(key,return_inverse=True);wd=np.array([datetime.date(k//10000,k//100%100,k%100).weekday() for k in uk])[iv]
    a=rma(tr(h,l,c),14);T={};C={};X={}
    # ---- 高時間框架（只用已收完的那根）----
    def htf(mins):
        D=M.D;q=bars(D,mins);O,H,L,K=sg(q["o"],q["h"],q["l"],q["c"]);ix=np.searchsorted(q["end"],B["end"],side="right")-1;return O,H,L,K,q["v"],np.maximum(ix,0)
    # ---- 指標 ----
    def macd(c): d=ema(c,12)-ema(c,26);sg_=ema(d,9);return d,sg_,d-sg_
    d5,s5,h5=macd(c);r5=rsi(c,14);r2=rsi(c,2);p5,m5,adx5=dmi(h,l,c);e9,e20,e50,e200=[ema(c,k) for k in (9,20,50,200)]
    T["MACD5 黃金交叉"]=xup(h5,0*h5);T["MACD5 零軸下黃金交叉"]=xup(h5,0*h5)&(d5<0);T["MACD5 上穿零軸"]=xup(d5,0*d5)
    T["MACD5 柱體收斂3根"]=(h5<0)&(h5>lag(h5))&(lag(h5)>lag(h5,2))&(lag(h5,2)>lag(h5,3))&~((lag(h5,3)>lag(h5,4)))
    T["RSI14 上穿30"]=xup(r5,30+0*r5);T["RSI14 上穿50"]=xup(r5,50+0*r5);T["RSI14 上穿70（動能）"]=xup(r5,70+0*r5);T["RSI2<10 且在EMA200上"]=(r2<10)&(lag(r2)>=10)&(c>e200)
    K=100*(c-rmin(l,14))/np.maximum(rmax(h,14)-rmin(l,14),1e-9);Ks=sma(K,3);Kd=sma(Ks,3);T["KD 低檔交叉"]=xup(Ks,Kd)&(Kd<25)
    tpz=(h+l+c)/3;cci=(tpz-sma(tpz,20))/(0.015*np.maximum(sma(np.abs(tpz-sma(tpz,20)),20),1e-9));T["CCI 上穿-100"]=xup(cci,-100+0*cci)
    mf=tpz*0+1;up=np.where(tpz>lag(tpz),v,0.);mfi=100*sma(up,14)/np.maximum(sma(v,14),1e-9);T["MFI 上穿20"]=xup(mfi,20+0*mfi)
    T["EMA9/20 交叉"]=xup(e9,e20);T["EMA20/50 交叉"]=xup(e20,e50);T["上穿EMA200"]=xup(c,e200)
    T["多頭排列回測EMA20"]=(e20>e50)&(e50>e200)&(l<=e20)&(c>e20)&(lag(l)>lag(e20));T["多頭排列回測EMA50"]=(e20>e50)&(e50>e200)&(l<=e50)&(c>e50)&(lag(l)>lag(e50))
    st=supertrend(h,l,c,a,3.);T["Supertrend 翻多"]=(st==1)&(lag(st)==-1);ps=psar(h,l);T["PSAR 翻多"]=(ps==1)&(lag(ps)==-1)
    T["唐奇安20突破"]=(c>lag(rmax(h,20)))&~(lag(c)>lag(rmax(h,20),2));T["唐奇安55突破"]=(c>lag(rmax(h,55)))&~(lag(c)>lag(rmax(h,55),2))
    T["DI 交叉且ADX>25"]=xup(p5,m5)&(adx5>25);T["ADX>25 且DI多方轉強"]=xup(adx5,25+0*adx5)&(p5>m5)
    mb=sma(c,20);sd=std(c,20);T["布林下軌收回"]=(c>mb-2*sd)&(lag(c)<=lag(mb-2*sd));bw=sd/np.maximum(sma(sd,100),1e-9);T["布林擠壓後向上突破"]=(lag(rmin(bw,6))<.6)&(c>mb+2*sd)&(lag(c)<=lag(mb+2*sd));T["肯特納上軌突破"]=xup(c,e20+2*a)
    tk=(rmax(h,9)+rmin(l,9))/2;kj=(rmax(h,26)+rmin(l,26))/2;sa=lag((tk+kj)/2,26);sb=lag((rmax(h,52)+rmin(l,52))/2,26);T["一目均衡 轉換線交叉（雲上）"]=xup(tk,kj)&(c>np.maximum(sa,sb));T["一目均衡 突破雲"]=xup(c,np.maximum(sa,sb))
    hac=(o+h+l+c)/4;hao=ema(lag(hac),3);T["平均K 翻多"]=(hac>hao)&(lag(hac)<=lag(hao))&(lag(hac,2)<=lag(hao,2))
    # ---- 時段價位 ----
    R,Y=sessions(m,key,wd,o,h,l,c,v);AH,AL,LH,LL,NH,NL,MO,EO,RO,O5H,O5L,O15H,O15L,O30H,O30L,IBH,IBL,VW,VS,RV,DH,DL=R;PDH,PDL,PDC,PWH,PWL,WV=Y
    off=B["off"];g=lambda f:np.array([LV[k][f] if k in LV and LV[k][f] is not None else np.nan for k in uk],float)[iv]
    if s==1: VAH,VAL,POC=g("vah")+off,g("val")+off,g("poc")+off
    else: VAH,VAL,POC=-(g("val")+off),-(g("vah")+off),-(g("poc")+off)
    nolv=np.array([np.isnan(LV[k]["val"]) if k in LV and LV[k]["val"] is not None else True for k in uk])[iv]
    P=(PDH+PDL+PDC)/3;raw=(B["c"]-off)*1.0;rn=s*np.round((raw if s==1 else raw)/100)*100+s*off  # 最近的整百價位
    q15=smc(*htf(15)[:4],rma(tr(*htf(15)[1:4]),14),2);ix15=htf(15)[5];SW15L=q15[1][ix15];SW15H=q15[0][ix15];ST15=q15[4][ix15]
    rth=(m>=570)&(m<960);lon=(m>=180)&(m<960);
    levels={"前日高":PDH,"前日低":PDL,"前日收":PDC,"VAH":VAH,"VAL":VAL,"POC":POC,"夜盤高":np.where(rth,NH,np.nan),"夜盤低":np.where(rth,NL,np.nan),"亞洲高":np.where(lon,AH,np.nan),"亞洲低":np.where(lon,AL,np.nan),
        "倫敦高":np.where(rth,LH,np.nan),"倫敦低":np.where(rth,LL,np.nan),"上週高":PWH,"上週低":PWL,"樞軸P":P,"樞軸S1":2*P-PDH,"樞軸R1":2*P-PDL,"午夜開盤":MO,"0830開盤":EO,"0930開盤":np.where(m>=575,RO,np.nan),
        "VWAP":VW,"盤中VWAP":np.where(m>=585,RV,np.nan),"週VWAP":WV,"VWAP-2σ":VW-2*VS,"VWAP+1σ":VW+VS,"開盤30高":np.where(m>=600,O30H,np.nan),"開盤30低":np.where(m>=600,O30L,np.nan),"開盤15高":np.where(m>=585,O15H,np.nan),"開盤5高":np.where(m>=575,O5H,np.nan),"IB高":np.where(m>=630,IBH,np.nan),"IB低":np.where(m>=630,IBL,np.nan),"整百":rn,"15分擺動低":SW15L,"15分擺動高":SW15H}
    same=key==lag(key);lo6=rmin(l,6);near=np.zeros(n)
    for k,L in levels.items():
        with np.errstate(invalid="ignore"):
            T["收上 "+k]=(c>L)&(lag(c)<=L)&same                                   # 支撐＝掃低收回；壓力＝突破
            T["守住 "+k]=(rmin(l,3)<=L+.1*a)&(rmin(c,3)>L)&(c>o)&(lag(lo6,3)>L+.1*a)&(key==lag(key,3))          # 從上方回測守住
            if k not in ("整百",): near=near+((c>L)&(c-L<1.0*a)).astype(float)
            T["影線掃過 "+k]=(l<L)&(c>L)&(o>L)&((np.minimum(o,c)-l)>.5*(h-l))&same if k in ("前日低","夜盤低","亞洲低","倫敦低","VAL","上週低","15分擺動低") else None
    T={k:v for k,v in T.items() if v is not None}
    # ---- SMC／ICT ----
    sh,sl_,psh,psl,st5,bos,cho,fN,fT,obT,disp,slb=smc(o,h,l,c,a,3)
    T["SMC 結構突破BOS"]=bos;T["SMC 轉向CHoCH"]=cho;T["SMC FVG回測"]=fT;T["SMC FVG回測（結構多）"]=fT&(st5==1);T["SMC FVG回測（15分結構多）"]=fT&(ST15==1);T["SMC 訂單塊OB回測"]=obT;T["SMC OB回測（15分結構多）"]=obT&(ST15==1);T["SMC 位移K"]=disp
    leg=(sh-c)/np.maximum(sh-sl_,1e-9);inO=(leg>=.62)&(leg<=.79)&(st5==1)&(c>o);T["ICT OTE回檔62-79%"]=inO&~lag(inO)
    sweep=np.zeros(n,bool)
    with np.errstate(invalid="ignore"):
        for k in ("前日低","夜盤低","亞洲低","倫敦低","15分擺動低"): sweep|=(l<levels[k])&(c>levels[k])&same
        sweep5=(l<sl_)&(c>sl_)
        T["ICT 掃流動性收回"]=sweep;T["SMC 掃5分擺動低收回"]=sweep5;T["SMC 等低點被掃收回"]=sweep5&(np.abs(sl_-psl)<.15*a)
        rs=rmax(sweep.astype(float),12)>0;rc=rmax((cho|disp).astype(float),8)>0
        T["ICT 掃低→CHoCH"]=cho&rs;T["ICT 2022模型 掃低→轉向→FVG"]=fT&rs&rc
        kz=((m>=600)&(m<660))|((m>=840)&(m<870))|((m>=180)&(m<240));T["ICT 銀彈 時段內FVG"]=fT&kz;T["ICT 銀彈（15分結構多）"]=fT&kz&(ST15==1)
        T["ICT Judas 開盤假跌破"]=(m>=570)&(m<630)&(rmin(l,6)<MO)&(c>RO)&(lag(c)<=RO)
        T["ICT PO3 倫敦掃亞洲低收回"]=(m>=180)&(m<480)&(c>AL)&(lag(c)<=AL)
        T["ICT 午夜開盤折價+CHoCH"]=cho&(c<MO)
        # SMT：NQ 破 5 分擺動低、ES 沒破自己的
        Eo,Eh,El,Ec=sg(E["o"],E["h"],E["l"],E["c"]);Ea=rma(tr(Eh,El,Ec),14);Es=smc(Eo,Eh,El,Ec,Ea,3);T["ICT SMT背離（ES沒破低）"]=(l<sl_)&(El>Es[1])&(c>o);T["ICT SMT背離+收回"]=(l<sl_)&(El>Es[1])&(c>sl_)
        # RSI 背離
        pr=r5[np.maximum(slb,0)];T["RSI 底背離"]=(l<sl_)&(r5>pr+3)&(c>o)
        # 型態
        body=np.abs(c-o);rg=np.maximum(h-l,1e-9);T["吞噬K"]=(c>o)&(lag(c)<lag(o))&(c>lag(o))&(o<=lag(c))&(body>.5*a);T["錘子K"]=((np.minimum(o,c)-l)>.6*rg)&(rg>a)&(c>o);T["三紅兵"]=(c>o)&(lag(c)>lag(o))&(lag(c,2)>lag(o,2))&(c>lag(c))&(lag(c)>lag(c,2))&(c-lag(o,2)>1.5*a)
        ins=(h<lag(h))&(l>lag(l));T["內包線突破"]=lag(ins)&(c>lag(h,2));nr=rg<=rmin(rg,7);T["NR7 突破"]=lag(nr)&(c>lag(h))
        va=v/np.maximum(sma(v,50),1);T["爆量下殺後反彈"]=(lag(va)>2)&(lag(c)<lag(o))&(lag(rg)>1.5*a)&(c>o);T["爆量上攻"]=(va>2)&(c>o)&(body>a)
        T["跳空低開補缺"]=(m==570)&(RO<PDC)&(c>o);T["跳空高開延續"]=(m==570)&(RO>PDC)&(c>o)
        T["開盤5分順勢"]=(m==570)&(c>o);T["開盤15分順勢"]=(m==580)&(c>RO);T["開盤30分順勢"]=(m==600)&(c>RO)
    T["對照：每根都進"]=np.ones(n,bool)
    # ---- 背景條件（每個指標「同意做多」的常見用法）----
    H15=htf(15);H60=htf(60);
    def hf(Z,f): return f[Z[5]]
    c15,c60=H15[3],H60[3];mh15=hf(H15,macd(c15)[2]);mh60=hf(H60,macd(c60)[2]);ml15=hf(H15,macd(c15)[0]);ml60=hf(H60,macd(c60)[0]);r15=hf(H15,rsi(c15,14));r60=hf(H60,rsi(c60,14))
    e15=hf(H15,ema(c15,20)-ema(c15,50));e60=hf(H60,ema(c60,20)-ema(c60,50));a15=hf(H15,rma(tr(*H15[1:4]),14));a60=hf(H60,rma(tr(*H60[1:4]),14));p15,m15,x15=[hf(H15,z) for z in dmi(*H15[1:4])];p60,m60,x60=[hf(H60,z) for z in dmi(*H60[1:4])]
    # 日線：前一日收盤 vs 日 EMA20（只用已收完的 RTH）
    dc=np.array([np.nan]*len(uk));msk=(m>=570)&(m<960);last=np.zeros(len(uk),int)-1
    np.maximum.at(last,iv[msk],np.flatnonzero(msk));okd=last>=0;dcl=np.where(okd,c[np.maximum(last,0)],np.nan);
    f=dcl.copy()
    for i in range(1,len(f)):
        if np.isnan(f[i]): f[i]=f[i-1]
    f[np.isnan(f)]=f[~np.isnan(f)][0];de=ema(f,20);dr=rsi(f,14);ddir=np.r_[0,np.diff(f)];prev=np.maximum(np.arange(len(uk))-1,0)
    D20=(f-de)[prev][iv];DR=dr[prev][iv];DD=ddir[prev][iv]
    vol=np.array([LV[k]["vol"] if k in LV and LV[k]["vol"] is not None else np.nan for k in uk],float)[iv]
    El2=(Ec-ema(Ec,20))/Ea;ew=sessions(m,key,wd,Eo,Eh,El,Ec,E["v"])[0][17]
    ret=lambda x,k:(x-lag(x,k));rs60=ret(c,12)/np.maximum(sma(np.abs(ret(c,12)),200),1e-9)-ret(Ec,12)/np.maximum(sma(np.abs(ret(Ec,12)),200),1e-9)
    pos=(c-DL)/np.maximum(DH-DL,1e-9)
    X.update({"macd5":h5/a,"macdL5":d5/a,"macd15":mh15/a15,"macd60":mh60/a60,"macdL60":ml60/a60,"rsi5":r5,"rsi15":r15,"rsi60":r60,"rsi2":r2,"rsiD":DR,"kd":Ks,"cci":cci,"mfi":mfi,"adx5":adx5,"di5":p5-m5,"adx15":x15,"di15":p15-m15,"adx60":x60,"di60":p60-m60,
        "ema20":(c-e20)/a,"ema50":(c-e50)/a,"ema200":(c-e200)/a,"stack5":(e20-e50)/a,"stack15":e15/a15,"stack60":e60/a60,"bb":(c-mb)/np.maximum(sd,1e-9),"bw":bw,"st5":st.astype(float),"psar":ps.astype(float),
        "vwap":(c-VW)/a,"vwapσ":(c-VW)/np.maximum(VS,1),"rvwap":(c-RV)/a,"wvwap":(c-WV)/a60,"pos":pos,"smc5":st5.astype(float),"smc15":ST15.astype(float),"near":near,"rs60":rs60,"esv":(Ec-ew)/Ea,"esm":El2,"vr":va,"vol":vol,"atr":a/55,
        "mo":(c-MO)/a60,"ro":(c-RO)/a60,"pdh":(c-PDH)/a60,"pdl":(c-PDL)/a60,"pdc":(c-PDC)/a60,"vah":(c-VAH)/a60,"val":(c-VAL)/a60,"poc":(c-POC)/a60,"onh":(c-NH)/a60,"onl":(c-NL)/a60,"d20":D20/a60,"dd":DD/a60,"ret3":ret(c,3)/a,"ret12":ret(c,12)/a,"ret48":ret(c,48)/a,"body":(c-o)/a,"wick":(np.minimum(o,c)-l)/a,"m":((m-1080)%1440).astype(float),"wd":wd.astype(float),
        "swp":sweep.astype(float),"rsw":rs.astype(float),"leg":np.clip(leg,-3,4)})
    with np.errstate(invalid="ignore"):
        C.update({"MACD5柱>0":h5>0,"MACD5柱上升":h5>lag(h5),"MACD15柱>0":mh15>0,"MACD60柱>0":mh60>0,"MACD60線>0":ml60>0,"RSI5>50":r5>50,"RSI5<45（回檔）":r5<45,"RSI5<35（超賣）":r5<35,"RSI5<70（未過熱）":r5<70,"RSI15>50":r15>50,"RSI15<45":r15<45,"RSI60>50":r60>50,"RSI60<45":r60<45,"日RSI>50":DR>50,
            "KD<30":Ks<30,"KD>50":Ks>50,"布林%b<0.5":c<mb,"在布林下軌附近":c<mb-1.2*sd,"EMA20>50(5分)":e20>e50,"EMA20>50(15分)":e15>0,"EMA20>50(60分)":e60>0,"價>EMA200":c>e200,"價<EMA200":c<e200,"日線在EMA20上":D20>0,"日線在EMA20下":D20<0,"前一日上漲":DD>0,"前一日下跌":DD<0,
            "Supertrend多":st==1,"DI多(15分)":p15>m15,"DI多(60分)":p60>m60,"ADX5>25":adx5>25,"ADX5<20":adx5<20,"ADX15>25":x15>25,"ADX60<20":x60<20,"VWAP上":c>VW,"VWAP下":c<VW,"盤中VWAP上":c>RV,"盤中VWAP下":c<RV,"週VWAP上":c>WV,"VWAP-1σ以下":c<VW-VS,
            "SMC5結構多":st5==1,"SMC15結構多":ST15==1,"折價區(日區間下半)":pos<.5,"溢價區(日區間上半)":pos>.5,"折價深(<25%)":pos<.25,"近1小時掃過低點":rs,"支撐重疊>=2":near>=2,"支撐重疊>=3":near>=3,"午夜開盤上":c>MO,"午夜開盤下":c<MO,"0930開盤上":c>RO,"0930開盤下":c<RO,"ES在VWAP上":Ec>ew,"NQ強於ES":rs60>0,"NQ弱於ES":rs60<0,
            "量>1.2倍":va>1.2,"量<0.8倍":va<.8,"波動>=1.2":vol>=1.2,"波動<1.2":vol<1.2,"ATR5>=25":a>=25,"ATR5>=35":a>=35,"ATR5<25":a<25,"在價值區內":(c<VAH)&(c>VAL),"在價值區下":c<VAL,"在價值區上":c>VAH,"在前日高低內":(c<PDH)&(c>PDL),"近15分跌>1ATR":ret(c,3)<-a,"近1小時跌":ret(c,12)<0,"近1小時漲":ret(c,12)>0})
    return {k:np.asarray(v,bool) for k,v in T.items() if v is not None},{k:np.asarray(v,bool) for k,v in C.items()},{k:np.asarray(v,np.float32) for k,v in X.items()}
def all_feats(M,sym="NQ"):
    e=load("ES" if sym=="NQ" else "NQ");eb=bars(e,5);j=np.clip(np.searchsorted(eb["b"],M.B["b"],side="right")-1,0,None)   # 同一時間已收盤的另一市場
    E={k:eb[k][j] for k in ("o","h","l","c","v")};return build(M,E,1),build(M,E,-1)
if __name__=="__main__":
    import time,pickle;t=time.time();M=Mkt();F=all_feats(M);print("features",time.time()-t);pickle.dump(F,open("F.pkl","wb"))
    for i in (0,1):print(len(F[i][0]),len(F[i][1]),len(F[i][2]))
    v=M.ent>=0
    for k in F[0][0]:print(f"{k}: 多{int((F[0][0][k]&v).sum())} 空{int((F[1][0][k]&v).sum())}",end="｜")
