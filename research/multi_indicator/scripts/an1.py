import pickle,numpy as np
from core import *
F=pickle.load(open("F.pkl","rb"));TN=list(F[0][0]);CN=list(F[0][1]);SN=["亞洲","倫敦","早盤","午盤","全時段"];DN=["多","空","多空"]
Q=np.load("sweep.npy");n=Q[:,5::3];w=Q[:,6::3];p=Q[:,7::3];wr=100*w/np.maximum(n,1);ev=p/np.maximum(n,1)
nm=lambda r:f"{TN[int(r[0])]}｜{SN[int(r[1])]}｜{DN[int(r[2])]}｜{'+'.join(CN[int(x)] for x in r[3:5] if x>=0) or '無過濾'}"
base=(Q[:,3]<0)&(Q[:,4]<0)
def line(i): return "  ".join(f"{a}:{int(n[i,j])}筆 {wr[i,j]:.1f}% {ev[i,j]:+.0f}" for j,a in enumerate(["24","25","26驗證","新"]))
print("== 無過濾：早盤，多空一起，依設計段勝率排序");
D=(n[:,0]+n[:,1]);dw=100*(w[:,0]+w[:,1])/D
q=np.flatnonzero(base&(Q[:,1]==2)&(Q[:,2]==2));q=q[np.argsort(-dw[q])]
for i in list(q[:22]): print("  ",nm(Q[i]),line(i))
b=np.flatnonzero(base&(Q[:,2]==2));print("無過濾 多空一起 共",len(b),"種；設計段每筆>0：",(((p[b,0]+p[b,1])>0)).sum(),"；三段都>0：",((p[b,:3]>0).all(1)).sum())
print("== 無過濾且三段都賺（任何方向）");b=np.flatnonzero(base&(p[:,:3]>0).all(1));b=b[np.argsort(-dw[b])]
for i in b[:25]: print("  ",nm(Q[i]),line(i))
for th in (74,75,76,78,80):
    s=(n[:,0]+n[:,1]>=100)&(wr[:,0]>=th)&(wr[:,1]>=th)&(ev[:,0]>0)&(ev[:,1]>0);k=s&(n[:,2]>=20)
    print(f"設計段兩年勝率>={th}%：{s.sum()} 種 → 驗證段中位勝率 {np.median(wr[k,2]):.1f}% 每筆中位 {np.median(ev[k,2]):+.0f}；驗證仍>=75%且賺 {((wr[k,2]>=75)&(ev[k,2]>0)).mean()*100:.0f}%；新資料中位勝率 {np.median(wr[k&(n[:,3]>=5),3]) if (k&(n[:,3]>=5)).any() else np.nan:.1f}% 每筆 {np.median(ev[k&(n[:,3]>=5),3]) if (k&(n[:,3]>=5)).any() else np.nan:+.0f}")
k=(n[:,0]+n[:,1]>=100)&(n[:,2]>=20);print("所有組合：驗證段中位勝率",np.median(wr[k,2]),"每筆",np.median(ev[k,2]),"仍>=75且賺",((wr[k,2]>=75)&(ev[k,2]>0)).mean()*100)
print("設計段 vs 驗證段 每筆 相關",np.corrcoef((p[k,0]+p[k,1])/D[k],ev[k,2])[0,1])
s=(D>=100)&(wr[:,0]>=75)&(wr[:,1]>=75)&(ev[:,0]>0)&(ev[:,1]>0);from collections import Counter
print("入選訊號",Counter(TN[int(x)] for x in Q[s,0]).most_common(15));print("時段",Counter(SN[int(x)] for x in Q[s,1]),"方向",Counter(DN[int(x)] for x in Q[s,2]));c=Counter()
for r in Q[s]:
    for x in r[3:5]:
        if x>=0:c[CN[int(x)]]+=1
print("過濾",c.most_common(15))
sc=(p[:,0]+p[:,1])/D;q=np.flatnonzero(s);q=q[np.argsort(-dw[q])][:15];print("== 設計段勝率最高 15")
for i in q: print("  ",nm(Q[i]),line(i))
