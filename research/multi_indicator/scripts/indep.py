# 獨立驗算：不用 numba、不用共用函式、不補換月價差，照白話規則從 CSV 逐根算新進場點，並逐分鐘走單
import gzip,csv,glob,sys
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import core,port,numpy as np
ET=ZoneInfo("America/New_York");y0,y1=sys.argv[1],sys.argv[2]
bars={}
for f in sorted(glob.glob(core.S+"eng/data/NQ_1m_*.csv.gz"),key=lambda f:("continuous" not in f,f)):
    for r in csv.DictReader(gzip.open(f,"rt",encoding="utf-8-sig")):
        t=r["timestamp_utc"]
        if y0<=t[:10]<=y1 and t not in bars: bars[t]=tuple(float(r[x]) for x in ("open","high","low","close"))
T=sorted(bars);m1=[(datetime.fromisoformat(t.replace("Z","+00:00")),)+bars[t] for t in T];pos={b[0]:i for i,b in enumerate(m1)}
b5=[]
for i,(t,o,h,l,c) in enumerate(m1):
    k=t.replace(minute=t.minute//5*5)
    if b5 and b5[-1][0]==k: b=b5[-1];b[2]=max(b[2],h);b[3]=min(b[3],l);b[4]=c
    else: b5.append([k,o,h,l,c])
atr14=atr10=None;ag=al=0;up=dn=None;d=1;pc=None;SL=None;out=[]
for i,(t,o,h,l,c) in enumerate(b5):
    tr=h-l if pc is None else max(h,pc)-min(l,pc)
    atr14=tr if atr14 is None else atr14+(tr-atr14)/14;atr10=tr if atr10 is None else atr10+(tr-atr10)/10
    ch=0 if pc is None else c-pc;ag+=(max(ch,0)-ag)/14;al+=(max(-ch,0)-al)/14;rs=100*ag/max(ag+al,1e-9)
    U=(h+l)/2+3*atr10;L=(h+l)/2-3*atr10
    if up is not None:
        if not(L>dn or pc<dn): L=dn
        if not(U<up or pc>up): U=up
        d=(1 if c>U else -1) if d==-1 else (-1 if c<L else 1)
    up,dn=U,L
    if i>=6:
        w=[x[3] for x in b5[i-6:i+1]]
        if w[3]==min(w): SL=w[3]
    e=t+timedelta(minutes=5);z=e.astimezone(ET);mm=z.hour*60+z.minute
    if SL is not None and l<SL<c and rs>50 and d==1 and atr14>=20 and 575<=mm<=690 and not 598<=mm<=602: out.append((e,round(atr14,1)))
    pc=c
M=core.Mkt();s=port.Sig(M);I=s.I[s.a14[s.I]>=20];ref={int(M.D["ms"][M.ent[i]]):round(float(s.a14[i]),1) for i in I}
a={int(e.timestamp()*1000):v for e,v in out};lo=int((m1[0][0]+timedelta(days=5)).timestamp()*1000);hi=int(m1[-1][0].timestamp()*1000);ref={k:v for k,v in ref.items() if lo<=k<=hi};a={k:v for k,v in a.items() if k>=lo}
f=lambda k:datetime.fromtimestamp(k/1000,ET).strftime("%Y-%m-%d %H:%M")
print(y0,y1,"共同程式",len(ref),"獨立寫法",len(a),"相同",len(set(a)&set(ref)),"｜只有共同",[f(k) for k in sorted(set(ref)-set(a))][:8],"｜只有獨立",[f(k) for k in sorted(set(a)-set(ref))][:8],"｜ATR最大差",max((abs(a[k]-ref[k]) for k in set(a)&set(ref)),default=0))
