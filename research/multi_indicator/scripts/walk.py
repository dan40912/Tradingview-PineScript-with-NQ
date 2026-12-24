# 獨立核對：從原始 CSV 逐分鐘重走 sep.json 每一筆（不用共用函式）
import json,gzip,csv,glob
from datetime import datetime,timezone
import os;S=os.environ.get("MI_DIR",os.getcwd()).rstrip("/")+"/";b={}
for f in sorted(glob.glob(S+"eng/data/NQ_1m_*.csv.gz"),key=lambda f:("continuous" not in f,f)):
    for r in csv.DictReader(gzip.open(f,"rt",encoding="utf-8-sig")):
        if r["timestamp_utc"]<"2026-08-30": continue
        t=int(datetime.fromisoformat(r["timestamp_utc"].replace("Z","+00:00")).timestamp()*1000)
        if t not in b: b[t]=[float(r[x]) for x in("open","high","low","close")]
T=sorted(b);ix={t:i for i,t in enumerate(T)};J=json.load(open("sep.json"));bad=0;why=[]
for r in J["rows"]+J["miss"]:
    i=ix[r["ms"]];d=r["d"];L=b[T[i-1]][3];assert abs(L-r["lim"])<1e-6,(r,L)
    fill=None;j=i
    while T[j]<r["ms"]+16*60000 and T[j]<r.get("ddl",1e18):
        o,h,l,c=b[T[j]]
        if T[j]>=r["ms"]+60000:
            if d*(L-o)>=0: fill=(T[j],o,True);break
            if (l<L if d==1 else h>L): fill=(T[j],L,False);break
        if (h>=L+55 if d==1 else l<=L-55): r["cx"]="先到+55";break
        j+=1
    if (fill is None)!=("e" not in r): bad+=1;print("成交不同",r["key"],r["et"]);continue
    if fill is None: why.append(r.get("cx","15分鐘到"));continue
    t,e,op=fill;tp,sl=e+55*d,e-145*d;k=j
    while True:
        o,h,l,c=b[T[k]]
        if T[k]>r["ddl"]: x=o;break
        if (l<=sl if d==1 else h>=sl): x=(o if k>j and (o<sl if d==1 else o>sl) else sl);break
        if (k>j or op) and (h>=tp if d==1 else l<=tp): x=tp;break
        if T[k]==r["ddl"]: x=c;break
        k+=1
    if (t,e,T[k],x)!=(r["fms"],r["e"],r["xms"],r["x"]): bad+=1;print("不同",r["key"],r["et"],(t,e,T[k],x),r)
print("核對",len(J["rows"]),"筆成交＋",len(J["miss"]),"筆沒成交，不一致",bad)
print("沒成交原因",why)
