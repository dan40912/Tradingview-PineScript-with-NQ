import pickle,sys,warnings;warnings.filterwarnings("ignore")
from core import *
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
F=pickle.load(open("F.pkl","rb"));M=Mkt();FN=list(F[0][2]);v=(M.ent>=0)
if sys.argv[1]!="all": v&=np.isin(M.se,[int(x) for x in sys.argv[1]])
ii=np.flatnonzero(v);X=np.concatenate([np.stack([F[s][2][f][ii] for f in FN]+[np.full(len(ii),s,np.float32)],1) for s in (0,1)]);sd=np.repeat([0,1],len(ii));bi=np.r_[ii,ii];P=M.P[sd,bi];K=M.key[bi];ok=~np.isnan(P);X,sd,bi,P,K=X[ok],sd[ok],bi[ok],P[ok],K[ok];y=(P>0).astype(int)
Q=[(20250101,20250331),(20250401,20250630),(20250701,20250930),(20251001,20251231),(20260101,20260331),(20260401,20260630),(20260701,20260930),(20261001,20261231)];pq=lambda a:{101:a//10000*10000-10000+1001}.get(a%10000,a-300)
out={}
for a,b in Q:
    c0=pq(a);tr=K<c0;ca=(K>=c0)&(K<a);te=(K>=a)&(K<=b)
    for nm in ("LGB","LOG"):
        if nm=="LGB":
            m=lgb.LGBMRegressor(n_estimators=250,learning_rate=.03,num_leaves=15,min_child_samples=1500,subsample=.4,subsample_freq=1,colsample_bytree=.4,reg_lambda=20,n_jobs=2,verbose=-1).fit(X[tr],P[tr]);f=m.predict
        else:
            sc=StandardScaler().fit(np.nan_to_num(X[tr]));z=lambda q:np.clip(sc.transform(np.nan_to_num(q)),-4,4);m=LogisticRegression(C=.002,max_iter=300).fit(z(X[tr]),y[tr]);f=lambda q:m.predict_proba(z(q))[:,1]
        s1,s2=f(X[ca]),f(X[te]);out.setdefault((nm,"ic"),[]).append(np.corrcoef(s2,P[te])[0,1])
        for q in (.90,.95,.98,.99): out.setdefault((nm,q),[]).append((bi[te][s2>=np.quantile(s1,q)],sd[te][s2>=np.quantile(s1,q)]))
        out.setdefault((nm,"s"),[]).append((bi[te],sd[te],s2,np.searchsorted(np.sort(s1),s2)/len(s1)))
for nm in ("LGB","LOG"):
    print(sys.argv[1],nm,"各季預測與損益相關",np.round(out[(nm,"ic")],3))
    for q in (.90,.95,.98,.99):
        I=np.concatenate([x[0] for x in out[(nm,q)]]);D=np.concatenate([x[1] for x in out[(nm,q)]]);o=np.lexsort((D,I));I,D=I[o],D[o];g=pick(I,D,M.P,M.X,M.ent,M.key);print("   最有把握前",round(100-q*100),"%：",fmt(M.P[D[g],I[g]],M.key[I[g]]))
pickle.dump({nm:out[(nm,"s")] for nm in ("LGB","LOG")},open(f"ml_{sys.argv[1]}.pkl","wb"))
