import pickle,time
from core import *
from numba import prange
F=pickle.load(open("F.pkl","rb"));M=Mkt();TN=list(F[0][0]);CN=list(F[0][1]);nc=len(CN)
per=np.select([M.key<=20241231,M.key<=20251231,M.key<=20261111],[0,1,2],3)
Cm=np.stack([np.stack([F[s][1][k] for k in CN],1) for s in (0,1)]).astype(np.uint8)   # [side,n,ctx]
@njit(parallel=True,cache=True)
def run(idx,side,A,B,Cm,P,X,ent,key,per):
    R=np.zeros((len(A),4,3))
    for r in prange(len(A)):
        a=A[r];b=B[r];last=-1;day=-1;z=0.0
        for q in range(len(idx)):
            k=idx[q];s=side[q]
            if a>=0 and Cm[s,k,a]==0: continue
            if b>=0 and Cm[s,k,b]==0: continue
            if ent[k]<=last or np.isnan(P[s,k]): continue
            if key[k]!=day: day=key[k];z=0.0
            if z<-52: continue
            last=X[s,k];p=P[s,k];z+=p;t=per[k];R[r,t,0]+=1;R[r,t,1]+=p>0;R[r,t,2]+=p
    return R
A=[-1];B=[-1]
for i in range(nc):
    A.append(i);B.append(-1)
for i in range(nc):
    for j in range(i+1,nc): A.append(i);B.append(j)
A=np.array(A);B=np.array(B);SN=["亞洲","倫敦","早盤","午盤","全時段"];DN=["多","空","多空"]
t=time.time();rows=[];tot=0;meta=[]
for ti,T in enumerate(TN):
    if T.startswith("對照") : continue
    for z in range(5):
        ok=(M.ent>=0)&((M.se==z) if z<4 else True)
        L=np.flatnonzero(F[0][0][T]&ok);H=np.flatnonzero(F[1][0][T]&ok)
        for d in range(3):
            if d==0: idx,sd=L,np.zeros(len(L),np.int64)
            elif d==1: idx,sd=H,np.ones(len(H),np.int64)
            else:
                idx=np.r_[L,H];sd=np.r_[np.zeros(len(L),np.int64),np.ones(len(H),np.int64)];o=np.argsort(idx,kind="stable");idx,sd=idx[o],sd[o]
            if len(idx)<100: continue
            R=run(idx,sd,A,B,Cm,M.P,M.X,M.ent,M.key,per);n=R[:,0,0]+R[:,1,0];g=np.flatnonzero((n>=100)&(R[:,0,0]>=30)&(R[:,1,0]>=30));tot+=len(g)
            rows.append(np.c_[np.full(len(g),ti),np.full(len(g),z),np.full(len(g),d),A[g],B[g],R[g].reshape(len(g),12)])
Q=np.concatenate(rows);np.save("sweep.npy",Q);print("有效組合",tot,"耗時",time.time()-t)
