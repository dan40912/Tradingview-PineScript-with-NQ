import json,csv,datetime as dt
from zoneinfo import ZoneInfo
J=json.load(open("sep.json"));R=J["rows"];ET=ZoneInfo("America/New_York")
e=lambda ms,f="%m/%d %H:%M":dt.datetime.fromtimestamp(ms/1000,ET).strftime(f);n=lambda x:f"{x:,.2f}";m=lambda x:("+" if x>=0 else "−")+f"${abs(x):,.0f}"
def out(r): return {"止盈":"✅ 止盈","止損":"❌ 止損"}.get(r["res"],"⏱ 時間到，"+("小賺" if r["pnl"]>0 else "虧"))
w=lambda L:sum(r["pnl"]>0 for r in L);T=[]
T+=["# 2026-09-01～12-23 逐筆回測（新方案）","","研究用途，不是投資建議。規則見 [README.md](README.md)：v18.1 六個點＋早盤掃低多，ATR(14) ≥ 20，限價單掛訊號 K 收盤價，假設 AI 慢 1 分鐘按單。止盈 +55、止損 −145。","",
"- 損益以 **10 口 MNQ** 計，每筆已扣 $48。勝＝扣成本後賺錢。","- 時間是訊號出現的時間；台灣時間在括號裡。進場價是實際成交價，TP／SL 從成交價算。","- 每一筆都用另一套程式從原始 1 分 K 重走一次，66 筆成交和 9 筆沒成交都一致。","","## 統整","",
"| 月份 | 筆數 | 勝 | 敗 | 勝率 | 損益 |","|---|---:|---:|---:|---:|---:|"]
mo={}
for r in R: mo.setdefault(r["key"]//100%100,[]).append(r)
for k,L in mo.items(): T.append(f"| {k} 月{'（到 23 日）' if k==12 else ''} | {len(L)} | {w(L)} | {len(L)-w(L)} | {100*w(L)/len(L):.1f}% | {m(sum(r['pnl'] for r in L))} |")
T.append(f"| **合計** | **{len(R)}** | **{w(R)}** | **{len(R)-w(R)}** | **{100*w(R)/len(R):.1f}%** | **{m(sum(r['pnl'] for r in R))}** |")
T+=["","| 進場點 | 筆數 | 勝 | 勝率 | 損益 |","|---|---:|---:|---:|---:|"];nm={}
for r in R: nm.setdefault(r["nm"],[]).append(r)
for k,L in sorted(nm.items(),key=lambda z:-w(z[1])/len(z[1])): T.append(f"| {k} | {len(L)} | {w(L)} | {100*w(L)/len(L):.1f}% | {m(sum(r['pnl'] for r in L))} |")
i=0
for k,L in mo.items():
    T+=["",f"## {k} 月","","| # | 美東（台灣）時間 | 動作 | 理由 | 進場 | TP | SL | 結局 | 損益 |","|---:|---|---|---|---:|---:|---:|---|---:|"]
    for r in L:
        i+=1;r["no"]=i;T.append(f"| {i} | {e(r['ms'])}（{r['tw']}） | {'BUY' if r['d']==1 else 'SELL'} {r['nm']} | {r['why']} | {n(r['e'])} | {n(r['tp'])} | {n(r['sl'])} | {out(r)} {e(r['xms'],'%H:%M')} | {m(r['pnl'])} |")
T+=["","## 沒成交的 9 筆","","限價單掛出後，價格沒有回來就直接走到 +55 點，所以取消。這 9 筆用市價進場都會止盈，這是限價單的代價。","","| 美東（台灣）時間 | 動作 | 理由 | 限價 |","|---|---|---|---:|"]
for r in J["miss"]: T.append(f"| {e(r['ms'])}（{r['tw']}） | {'BUY' if r['d']==1 else 'SELL'} {r['nm']} | {r['why']} | {n(r['lim'])} |")
D="research/multi_indicator/";open(D+"回測_2026-09至12月.md","w",encoding="utf-8").write("\n".join(T)+"\n")
with open(D+"回測_2026-09至12月.csv","w",newline="",encoding="utf-8-sig") as f:
    c=csv.writer(f);c.writerow(["#","訊號時間(美東)","訊號時間(台灣)","動作","進場點","理由","限價","成交價","成交時間(美東)","TP","SL","結局","出場價","出場時間(美東)","點數","損益(10口MNQ)","照公式口數","損益(照公式口數)"])
    for r in R: c.writerow([r["no"],e(r["ms"],"%Y-%m-%d %H:%M"),"2026-"+r["tw"].replace("/","-"),"BUY" if r["d"]==1 else "SELL",r["nm"],r["why"],r["lim"],r["e"],e(r["fms"],"%Y-%m-%d %H:%M"),r["tp"],r["sl"],out(r)[2:].strip(),r["x"],e(r["xms"],"%Y-%m-%d %H:%M"),r["pts"],r["pnl"],r["qty"],round(r["real"],1)])
print("\n".join(l for l in T[:45]));print("----敗單");
for r in R:
    if r["pnl"]<=0: print(r["no"],e(r["ms"]),r["d"],r["nm"],r["why"],n(r["e"]),n(r["tp"]),n(r["sl"]),out(r),m(r["pnl"]))
q=pk=dd=0
for r in R: q+=r["real"];pk=max(pk,q);dd=min(dd,q-pk)
print("照公式口數 合計",q,"回撤",dd);N=[r for r in R if r["key"]>=20261112];print("11/12起",len(N),w(N))
