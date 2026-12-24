import pickle
from core import *
F=pickle.load(open("F.pkl","rb"));M=Mkt();ix={int(M.D["ms"][e]):i for i,e in enumerate(M.ent) if e>=0}
dec=[d for d in json.load(open(S+"dec.json")) if d["take"]];I=np.array([ix[d["ms"]] for d in dec]);sd=np.array([0 if d["dir"]==1 else 1 for d in dec]);k=np.array([d["key"] for d in dec]);p=M.P[sd,I];kd=np.array([d["kind"] for d in dec])
C={c:np.array([F[s][1][c][i] for s,i in zip(sd,I)]) for c in F[0][1]}
des=k<=20251231;val=(k>=20260101)&(k<=20261111);new=k>=20261112
TR=["MACD5柱>0","MACD15柱>0","MACD60柱>0","RSI5>50","RSI15>50","RSI60>50","KD>50","EMA20>50(5分)","EMA20>50(15分)","EMA20>50(60分)","價>EMA200","日線在EMA20上","日RSI>50","Supertrend多","DI多(15分)","DI多(60分)","VWAP上","盤中VWAP上","週VWAP上","SMC5結構多","SMC15結構多","午夜開盤上","0930開盤上","ES在VWAP上","NQ強於ES"]
RV=["RSI5<45（回檔）","KD<30","布林%b<0.5","VWAP-1σ以下","折價區(日區間下半)","折價深(<25%)","近1小時掃過低點","支撐重疊>=2","午夜開盤下","在前日高低內"]
def g(m): 
    t=stat(p[m]);return f"{t[0]:3d}筆 {t[1]:5.1f}% {t[2]:+5.0f}"
for nm,L in (("順勢票（25個）",TR),("回檔／折價票（10個）",RV),("全部 35 票",TR+RV)):
    sc=sum(C[c].astype(int) for c in L);a,b=np.quantile(sc[des],[1/3,2/3]);print("\n",nm,"門檻",a,b,"  分數與勝負相關 設計",round(np.corrcoef(sc[des],p[des]>0)[0,1],3),"驗證",round(np.corrcoef(sc[val],p[val]>0)[0,1],3))
    for t,m in (("低分",sc<=a),("中分",(sc>a)&(sc<=b)),("高分",sc>b)): print("  ",t,"設計",g(m&des),"| 24",g(m&(k<20250101)),"| 25",g(m&des&(k>20250101)),"| 驗證",g(m&val),"| 新",g(m&new))
print("\n單一指標：同意組 vs 不同意組（設計段兩年都是同意組勝率高的才列）");r=[]
for c,x in C.items():
    y=[k<20250101,des&(k>20250101),val,new];w=[(100*(p[q&x]>0).mean() if (q&x).sum()>4 else np.nan) for q in y];u=[(100*(p[q&~x]>0).mean() if (q&~x).sum()>4 else np.nan) for q in y];r.append((c,[a-b for a,b in zip(w,u)],w,[int((q&x).sum()) for q in y],[p[q&x].mean() if (q&x).any() else 0 for q in y]))
ok=[z for z in r if z[1][0]>0 and z[1][1]>0];ok.sort(key=lambda z:-min(z[1][0],z[1][1]))
for z in ok: print(f"  {z[0]:<18}差距 24:{z[1][0]:+.1f} 25:{z[1][1]:+.1f} 驗證:{z[1][2]:+.1f} 新:{z[1][3]:+.1f} ｜同意組勝率 {z[2][0]:.0f}/{z[2][1]:.0f}/{z[2][2]:.0f}/{z[2][3]:.0f} 筆數{z[3]} 每筆{[round(q) for q in z[4]]}")
print("設計兩年都有幫助",len(ok),"/",len(r),"其中驗證也有幫助",sum(z[1][2]>0 for z in ok))
