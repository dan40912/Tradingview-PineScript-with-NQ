import sys
from core import *
import feats
from feats import *
@njit(cache=True)
def st_tv(h,l,c,a,k):      # 和 TradingView 內建 Supertrend 相同的翻轉寫法
    n=len(c);d=np.ones(n,np.int8);U=(h+l)/2+k*a;L=(h+l)/2-k*a
    for i in range(1,n):
        if not (L[i]>L[i-1] or c[i-1]<L[i-1]): L[i]=L[i-1]
        if not (U[i]<U[i-1] or c[i-1]>U[i-1]): U[i]=U[i-1]
        d[i]=(1 if c[i]>U[i] else -1) if d[i-1]==-1 else (-1 if c[i]<L[i] else 1)
    return d
class Sig:
    def __init__(s,M,n=10,sm=3.,rt=50,k=3):
        B=M.B;o,h,l,c=B["o"],B["h"],B["l"],B["c"];s.a14=rma(tr(h,l,c),14);a=rma(tr(h,l,c),n);s.q=smc(o,h,l,c,s.a14,k);s.r=rsi(c,14);s.d=st_tv(h,l,c,a,sm)
        s.I=np.flatnonzero((l<s.q[1])&(c>s.q[1])&(s.r>rt)&(s.d==1)&(M.ent>=0)&(M.se==2))
def base(M):               # v18.1：含被「已有持倉／當日風險」擋下的單，合併時重新排隊
    dec=[d for d in json.load(open(S+"dec.json")) if d["take"] or (d["no"] and ("已有持倉" in d["no"] or "今天已實現" in d["no"]) and "；" not in d["no"])]
    e0=M.B["en"]+1;ix={int(M.D["ms"][min(x,len(M.D["ms"])-1)]):i for i,x in enumerate(e0)};I=np.array([ix[d["ms"]] for d in dec]);sd=np.array([0 if d["dir"]==1 else 1 for d in dec]);ok=M.ent[I]>=0;return I[ok],sd[ok],np.array([d["kind"] for d in dec])[ok]
def merge(M,parts):
    I=np.concatenate([p[0] for p in parts]);sd=np.concatenate([p[1] for p in parts]);t=np.concatenate([np.full(len(p[0]),j) for j,p in enumerate(parts)]);o=np.lexsort((t,I));I,sd,t=I[o],sd[o],t[o];g=pick(I,sd,M.P,M.X,M.ent,M.key);return I[g],sd[g],t[g]
def rep(nm,M,r,full=True):
    I,sd,t=r;p=M.P[sd,I];k=M.key[I];x=stat(p);q=k>=0;d,iv=np.unique(k,return_inverse=True);dp=np.bincount(iv,p)
    print(f"{nm}\n   {fmt(p,k)}\n   合計 {p.sum():.0f} 最大回撤 {x[4]:.0f} 報酬/回撤 {p.sum()/-x[4]:.1f} 每週 {len(p)/(768/5):.1f} 筆 最差一天 {dp.min():.0f} 止盈/止損/時間 {[(int((M.W[sd,I]==z).sum())) for z in (1,-1,0)]}")
    return p,k
if __name__=="__main__":
    M=Mkt();b=base(M);print("Supertrend 寫法");
    for n in (7,10,14,20):
        s=Sig(M,n);g=pick(s.I,np.zeros(len(s.I),int),M.P,M.X,M.ent,M.key);print("  ATR長度",n,fmt(M.P[0,s.I[g]],M.key[s.I[g]]))
    s=Sig(M);z=np.zeros(len(s.I),int);A=s.a14
    for t in (0,15,20,25,30): q=A[s.I]>=t;J=s.I[q];g=pick(J,z[q],M.P,M.X,M.ent,M.key);print("  S7 且 ATR>=",t,fmt(M.P[0,J[g]],M.key[J[g]]))
    print()
    B0=(b[0],b[1]);f=lambda t:(b[0][A[b[0]]>=t],b[1][A[b[0]]>=t]);N=lambda t:(s.I[A[s.I]>=t],z[A[s.I]>=t])
    R={}
    R["A"]=rep("A 現在的 v18.1",M,merge(M,[B0]));R["B"]=rep("B v18.1＋ATR>=20",M,merge(M,[f(20)]));R["C"]=rep("C v18.1＋新進場點",M,merge(M,[B0,N(0)]));R["D"]=rep("D v18.1(ATR>=20)＋新進場點",M,merge(M,[f(20),N(0)]));R["E"]=rep("E 兩者都 ATR>=20",M,merge(M,[f(20),N(20)]));R["F"]=rep("F 兩者都 ATR>=25",M,merge(M,[f(25),N(25)]));R["G"]=rep("G 只做多：v18.1多(ATR>=20)＋新進場點",M,merge(M,[(f(20)[0][f(20)[1]==0],f(20)[1][f(20)[1]==0]),N(20)]))
    # 逐日配對抽樣：和 A 比
    days=np.unique(M.key[M.ent>=0]);rng=np.random.default_rng(5)
    def day(r,q): p,k=r;m=(k>=q[0])&(k<=q[1]);p,k=p[m],k[m];j=np.searchsorted(days,k);n=len(days);return np.bincount(j,minlength=n),np.bincount(j,p>0,minlength=n),np.bincount(j,p,minlength=n)
    for nm,q in (("全期",(0,99999999)),("只看 2026 起",(20260101,99999999))):
        sel=(days>=q[0])&(days<=q[1]);W=rng.multinomial(sel.sum(),np.ones(sel.sum())/sel.sum(),4000);a=[W@x[sel] for x in day(R["A"],q)]
        for c in "BCDEFG": v=[W@x[sel] for x in day(R[c],q)];dw=100*(v[1]/v[0]-a[1]/a[0]);ds=v[2]-a[2];print(nm,c,"勝率差95%",np.round(np.quantile(dw,[.025,.5,.975]),1),"總獲利差95%",np.round(np.quantile(ds,[.025,.5,.975])),"獲利較多機率",round((ds>0).mean(),2),"勝率較高機率",round((dw>0).mean(),2))
    # NQ 訊號時間點拿去做 ES
    E=Mkt("ES",tp=11.,sl=28.75,ptv=100.,cost=48.);g=pick(s.I,z,M.P,M.X,M.ent,M.key);bk={int(x):i for i,x in enumerate(E.B["b"])};J=np.array([bk.get(int(M.B["b"][i]),-1) for i in s.I[g]]);J=J[J>=0];p=E.P[0,J];o=~np.isnan(p);print("NQ 新訊號出現時買 ES：",fmt(p[o],E.key[J][o]))
