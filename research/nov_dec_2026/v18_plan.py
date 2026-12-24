# v18 計畫的勝率統計。用法見同資料夾 README.md
import sys,pandas as pd,numpy as np,math
src=open(sys.argv[2]).read().split("if __name__")[0].replace("NQ, ES = sys.argv[1], sys.argv[2]","NQ, ES='NQ.csv','ES.csv'").replace("'2026-09-15'}","'2026-09-15','2026-12-15'}")
exec(src)
A=build(n); C=build(n,'高勝率'); D=n[n.tier==2]; I=n[n.kind=='I2']
def ci(k,N):
    z=1.96;p=k/N;c=(p+z*z/2/N)/(1+z*z/N);h=z*math.sqrt(p*(1-p)/N+z*z/4/N/N)/(1+z*z/N);return f'{c-h:.0%}-{c+h:.0%}'
def st(b,lab):
    for w,a,z in(('11月','2026-11-01','2026-11-30'),('12月','2026-12-01','2026-12-23'),('合計','2026-11-01','2026-12-23')):
        x=b[(b.date>=a)&(b.date<=z)].sort_values('et'); k=int((x.pnl>0).sum())
        if not len(x): print(lab,w,0);continue
        q=x.pnl.cumsum(); dd=(q-np.maximum(q.cummax(),0)).min()
        print(lab,w,len(x),'筆 勝',k,f'{k/len(x):.1%}',ci(k,len(x)),'合計',x.pnl.sum(),'每筆',round(x.pnl.mean()),'回撤',dd,x.why.value_counts().to_dict())
for b,l in((I,'I2(js)'),(A,'v18一層'),(C,'只做多'),(D,'二層紙上')): st(b,l)
x=A[A.date>='2026-11-01']
print(x.groupby(['kind','dir']).pnl.agg(['size',lambda s:(s>0).sum(),'sum']))
for b,f in((A,'v18_tier1_trades.csv'),(D,'v18_tier2_paper_trades.csv')):
    x=b[b.date>='2026-11-01'].sort_values('et')
    y=x.assign(entry_et=x.et.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d %H:%M'),exit_et=x.xt.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d %H:%M'))[['date','kind','dir','entry_et','entry','exit_et','exit','why','pnl','mae','mfe','vol']]
    y.to_csv(sys.argv[1]+'/'+f,index=False); print(y.to_string())
print(I[I.date>='2026-11-01'][['date','dir','entry','exit','why','pnl','skipWhy','inPlan']].to_string())
print('open/no exit',A.xt.isna().sum())
