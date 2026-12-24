import core
from port import *
def mk(dd): core.DDL=np.array(dd);return Mkt()
def plan(M,t=20,both=True):
    b=base(M);s=Sig(M);A=s.a14;q=A[b[0]]>=t;r=(A[s.I]>=t);z=np.zeros(r.sum(),int);return merge(M,[(b[0][q],b[1][q]),(s.I[r],z)] if both else [(b[0][q],b[1][q])])
C={"原本 亞洲02:59 早盤12:29":[179,509,749,949],"早盤到13:59":[179,509,839,949],"早盤到15:49":[179,509,949,949],"亞洲到08:29":[509,509,749,949],"亞洲到12:29":[749,509,749,949],"亞洲08:29＋早盤15:49":[509,509,949,949],"早盤11:59":[179,509,719,949]}
for n,d in C.items():
    M=mk(d)
    for lab,(t,bo) in {"v18.1":(0,False),"E方案":(20,True)}.items(): rep(f"[{lab}] {n}",M,plan(M,t,bo))
