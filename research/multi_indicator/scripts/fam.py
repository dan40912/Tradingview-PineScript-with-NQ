import pickle
from core import *
F=pickle.load(open("F.pkl","rb"));TN=list(F[0][0]);CN=list(F[0][1]);SN=["亞洲","倫敦","早盤","午盤","全時段"];DN=["多","空","多空"]
Q=np.load("sweep.npy");n=Q[:,5::3];w=Q[:,6::3];p=Q[:,7::3];wr=100*w/np.maximum(n,1);D=n[:,0]+n[:,1]
s=(D>=100)&(wr[:,0]>=75)&(wr[:,1]>=75)&(p[:,0]>0)&(p[:,1]>0)
fl=lambda r:'+'.join(CN[int(x)] for x in r[3:5] if x>=0) or '無過濾'
line=lambda i:"  ".join(f"{a}:{int(n[i,j])}筆 {wr[i,j]:.1f}% {p[i,j]/max(n[i,j],1):+.0f}" for j,a in enumerate(["24","25","26","新"]))
print("== 設計段入選、驗證段也過關（全部列出）")
g=np.flatnonzero(s&(wr[:,2]>=75)&(p[:,2]>0)&(n[:,2]>=20))
for i in g: r=Q[i];print("  ",TN[int(r[0])],SN[int(r[1])],DN[int(r[2])],fl(r),line(i))
print("== 家族：同一訊號＋時段＋方向入選>=3 種，看整個家族驗證成績")
import collections;fam=collections.defaultdict(list)
for i in np.flatnonzero(s): fam[tuple(Q[i,:3].astype(int))].append(i)
for f,L in sorted(fam.items(),key=lambda z:-len(z[1])):
    if len(L)>=3: L=np.array(L);k=L[n[L,2]>=15];print("  ",TN[f[0]],SN[f[1]],DN[f[2]],len(L),"種｜驗證中位勝率",round(np.median(wr[k,2]),1),"每筆",round(np.median(p[k,2]/n[k,2])),"｜驗證仍賺的比例",round((p[k,2]>0).mean(),2))
print("== 早盤 SMC／ICT 掃低收回 做多／做空：RSI5>50+Supertrend 的鄰居")
for T in ("SMC 掃5分擺動低收回","ICT 掃流動性收回","收上 15分擺動低","影線掃過 15分擺動低","收上 夜盤低","收上 前日低","收上 亞洲低","收上 倫敦低"):
    for d in (0,1):
        for c in (("RSI5>50","Supertrend多"),("MACD5柱>0","RSI15>50"),("RSI5>50",None),("Supertrend多",None),(None,None)):
            a=[CN.index(x) if x else -1 for x in c];a=sorted([x for x in a if x>=0])+[-1]*(sum(x<0 for x in a))
            j=np.flatnonzero((Q[:,0]==TN.index(T))&(Q[:,1]==2)&(Q[:,2]==d)&(Q[:,3]==a[0])&(Q[:,4]==a[1]))
            if len(j): print("  ",T,DN[d],"+".join(x for x in c if x) or "無過濾",line(j[0]))
