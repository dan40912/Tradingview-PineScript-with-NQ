import final,json,csv,datetime as dt
from final import *
M=Mkt();P=Plan(M,20,True,1,True);D=M.D;off=D["off"];dec={(d["ms"],d["dir"],d["kind"]):d for d in json.load(open(S+"dec.json"))};g=Sig(M);B=M.B
TW=dt.timezone(dt.timedelta(hours=8));tw=lambda ms:dt.datetime.fromtimestamp(ms/1000,TW).strftime("%m/%d %H:%M");et=lambda i:f"{D['m'][i]//60:02d}:{D['m'][i]%60:02d}"
rows=[];miss=[];eq=pk=0.;streak=0
for q in range(len(P.I)):
    k=P.I[q];i=M.ent[k];key=int(M.key[k])
    if key<20260901 or P.S[q]==0: continue
    z=off[i];d=1 if P.sd[q]==0 else -1;lim=D["c"][i-1]-z;nm=P.nm[q];a=P.A[k]
    if nm=="早盤掃低多": why=f"跌破 5 分擺動低 {g.q[1][k]-z:,.2f}（最低 {B['l'][k]-z:,.2f}）後收回；RSI {g.r[k]:.0f}＞50；Supertrend 向上"
    else: why=dec[(int(D["ms"][i]),d,str(nm))]["why"]
    why+=f"；ATR {a:.0f}";r=dict(key=key,ms=int(D["ms"][i]),et=et(i),tw=tw(D["ms"][i]),nm=nm,d=d,why=why,lim=lim,kidx=int(k))
    if P.S[q]==2: r["mkt"]=float(M.P[P.sd[q],k]);miss.append(r);continue
    e,f,j,x,mfe,mae=P.R[q];f,j=int(f),int(j);e-=z;x-=z;pts=d*(x-e);pnl=pts*20-48
    res="止盈" if abs(pts-55)<1e-9 else "止損" if x==e-d*145 or pts<=-145 else "時間到"
    v=LV[key]["vol"] or 1;u=(pk-eq)/6000;qty=max(1,round(5/min(3,max(1,v))*(.25 if u>2/3 else .5 if u>1/3 else 1)))
    pk=max(pk,eq+mfe*2*qty);eq+=pnl/10*qty;pk=max(pk,eq)
    r.update(e=e,fet=et(f),ftw=tw(D["ms"][f]),fms=int(D["ms"][f]),tp=e+55*d,sl=e-145*d,x=x,xet=et(j),xtw=tw(D["ms"][j]),xms=int(D["ms"][j]),res=res,pts=pts,pnl=pnl,qty=qty,real=pnl/10*qty,vol=v,ddl=int(M.ddl[k]));rows.append(r)
json.dump(dict(rows=rows,miss=miss),open("sep.json","w"),ensure_ascii=False)
p=np.array([r["pnl"] for r in rows]);print("成交",len(rows),"沒成交",len(miss),"勝",(p>0).sum(),f"{100*(p>0).mean():.1f}%","合計",p.sum(),"每筆",p.mean(),"回撤",stat(p)[4],"實際口數合計",sum(r["real"] for r in rows))
def grp(f,nm):
    for v in dict.fromkeys(f(r) for r in rows): x=np.array([r["pnl"] for r in rows if f(r)==v]);print("  ",nm,v,len(x),"筆 勝",(x>0).sum(),f"{100*(x>0).mean():.1f}% 合計 {x.sum():.0f}")
grp(lambda r:r["key"]//100,"月");grp(lambda r:r["nm"],"點");grp(lambda r:"多" if r["d"]==1 else "空","方向");grp(lambda r:r["res"],"結局")
O=Plan(M,0,False,1,False);q=O.k>=20260901;print("對照 現在的做法 慢1分",stat(O.p[q]));O=Plan(M,0,False,0,False);q=O.k>=20260901;print("對照 v18.1 不延遲",stat(O.p[q]))
print("沒成交若市價",[(r["key"],r["et"],r["nm"],round(r["mkt"])) for r in miss]);from collections import Counter;print("口數",Counter(r["qty"] for r in rows))
s=m=0
for r in rows: s=s+1 if r["pnl"]<=0 else 0;m=max(m,s)
print("最多連虧",m);n=len(p);w=(p>0).mean();zz=1.96;c=(w+zz*zz/2/n)/(1+zz*zz/n);h=zz*np.sqrt(w*(1-w)/n+zz*zz/4/n/n)/(1+zz*zz/n);print("95%",100*(c-h),100*(c+h))
days=set(r["key"] for r in rows);al=[x for x in np.unique(M.key[M.ent>=0]) if x>=20260901];print("交易日",len(al),"有單",len(days))
