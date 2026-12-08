// 內建 AI 交易員歷史回測（私人研究用，不發布資料）。
// 資料：NQ 連續月 1 分 K CSV.gz（欄位 timestamp_taipei,timestamp_utc,open,high,low,close,volume,contract,trade_date,is_rth,is_contract_switch,day_quality,source），
// 例如 codex/replay-trading-exam 分支的 data/NQ_1m_continuous_20240102-20261019.csv.gz。資料不進 public/、不上線。
// 用法：node research/ai-traders-backtest.mjs <檔案.csv.gz> [rth|first60] [styles]
// 加上 styles：比較 AI 交易團隊的三種交易風格（穩健／平衡／積極，分析方法為自動選擇）。
// 規則與回放頁相同：sim.js 撮合（30 點分鐘內路徑）、每根完整 5 分 K 收盤判斷、MNQ 1 口、單邊 $0.75、日損 $100、ai-exits-v1 檢查。
// cap＝回放頁規則（每天最多兩筆、虧損後停手）；free＝不限筆數。random＝同時點、同 TP／SL、隨機方向的基準。
import { createReadStream } from "node:fs"; import { createGunzip } from "node:zlib"; import readline from "node:readline";
const R=new URL("../public/replay/",import.meta.url).href;
for (const f of ["sim.js","stats.js","ai-risk.js","ai-traders.js","ai-desk.js"]) await import(R+f);
const [file, windowArg="rth"] = process.argv.slice(2);
const days=new Map();
const rl=readline.createInterface({input:createReadStream(file).pipe(createGunzip())});
let header=null;
for await (const line of rl){ if(!header){header=line.split(",");continue;} const c=line.split(",");
  if(c[9]!=="1"||c[11]!=="normal") continue;
  const d=c[8]; if(!days.has(d)) days.set(d,{bars:[],switch:false});
  const day=days.get(d); if(c[10]==="1") day.switch=true;
  day.bars.push({m:Date.parse(c[1])/60000,o:+c[2],h:+c[3],l:+c[4],c:+c[5]}); }
const list=[...days].filter(([,d])=>!d.switch&&d.bars.length>=300).map(([date,d])=>({date,bars:d.bars.sort((a,b)=>a.m-b.m)}));
// 決定性亂數（基準：同時點、同 TP／SL，隨機方向）
let seed=12345; const rnd=()=>((seed=(seed*1103515245+12345)%2147483648)/2147483648);
function runDesk(bars,style,strategy="auto",{dailyLimit=100,inst="MNQ"}={}){
  const sim=ExamSim.create({inst,maxLoss:dailyLimit,comm:{NQ:2.25,MNQ:0.75}}); sim.tick(bars[0].o,bars[0].m,true);
  for(let c=1;c<bars.length;c++){
    for(const p of ExamSim.barPath(bars[c-1],30).slice(1)) sim.tick(p.p,bars[c-1].m+p.f*0.999,false);
    sim.tick(bars[c].o,bars[c].m,true);
    if(bars[c].m%5||sim.S.pos.qty||sim.S.orders.length||sim.S.locked) continue;
    const remaining=Math.max(0,dailyLimit+Math.min(0,sim.dayPnl()));
    const d=GoodTraderAIDesk.deliberate({style,strategy,bars:bars.slice(0,c),instrument:inst,remainingRisk:remaining,closed:sim.S.closed});
    if(d.action!=="wait") sim.place(d.action==="long"?1:-1,"MKT",1,null,d.tpPoints,d.slPoints);
  }
  sim.flatten("end"); return sim;
}
function run(bars,strategy,{cap=true,dailyLimit=100,inst="MNQ"}={}){
  if(strategy.startsWith("desk:")) return runDesk(bars,strategy.slice(5));
  const sim=ExamSim.create({inst,maxLoss:dailyLimit,comm:{NQ:2.25,MNQ:0.75}}); sim.tick(bars[0].o,bars[0].m,true);
  for(let c=1;c<bars.length;c++){
    for(const p of ExamSim.barPath(bars[c-1],30).slice(1)) sim.tick(p.p,bars[c-1].m+p.f*0.999,false);
    sim.tick(bars[c].o,bars[c].m,true);
    if(bars[c].m%5||sim.S.pos.qty||sim.S.orders.length||sim.S.locked) continue;
    if(cap&&(sim.S.closed.length>=2||sim.S.closed.some(t=>t.pnl-t.comm<0))) continue;
    const remaining=Math.max(0,dailyLimit+Math.min(0,sim.dayPnl()));
    let d=GoodTraderAITraders.decide({strategy:strategy==="random"?"trend":strategy,bars:bars.slice(0,c),instrument:inst,remainingRisk:remaining});
    if(strategy==="random"){ const x=GoodTraderAITraders.indicators(bars.slice(0,c)); if(!x||rnd()>0.08) continue; const sl=Math.round(Math.min(40,Math.max(2,1.5*x.atr))*4)/4; d={action:rnd()<0.5?"long":"short",tpPoints:sl*2,slPoints:sl}; }
    if(d.action==="wait") continue;
    if(!GoodTraderAIRisk.validate(d,inst,remaining).ok) continue;
    const risk=d.slPoints*(inst==="NQ"?20:2)+(inst==="NQ"?2.25:0.75)*2; if(risk>remaining) continue;
    sim.place(d.action==="long"?1:-1,"MKT",1,null,d.tpPoints,d.slPoints);
  }
  sim.flatten("end"); return sim;
}
const pct=v=>(v*100).toFixed(1)+"%";
function report(name,opts,window){
  const trades=[]; const dayNets=[];
  for(const {date,bars} of list){ const b=window==="first60"?bars.slice(0,61):bars; const sim=run(b,name,opts); dayNets.push({date,net:sim.dayPnl()}); for(const t of sim.S.closed) trades.push({...t,net:t.pnl-t.comm,date}); }
  const wins=trades.filter(t=>t.net>0), losses=trades.filter(t=>t.net<0);
  const total=trades.reduce((a,t)=>a+t.net,0), gw=wins.reduce((a,t)=>a+t.net,0), gl=-losses.reduce((a,t)=>a+t.net,0);
  let eq=0,peak=0,dd=0; for(const d of dayNets){eq+=d.net;peak=Math.max(peak,eq);dd=Math.max(dd,peak-eq);}
  const byYear={}; for(const d of dayNets){const y=d.date.slice(0,4); byYear[y]=(byYear[y]||0)+d.net;}
  const half=Math.floor(dayNets.length/2); const h1=dayNets.slice(0,half).reduce((a,d)=>a+d.net,0), h2=dayNets.slice(half).reduce((a,d)=>a+d.net,0);
  const exits={}; for(const t of trades) exits[t.why]=(exits[t.why]||0)+1;
  const mean=total/Math.max(1,trades.length), sd=Math.sqrt(trades.reduce((a,t)=>a+(t.net-mean)**2,0)/Math.max(1,trades.length-1)), tstat=mean/(sd/Math.sqrt(Math.max(1,trades.length)));
  console.log(JSON.stringify({strategy:name,window,cap:opts.cap!==false,days:dayNets.length,trades:trades.length,winRate:pct(wins.length/Math.max(1,trades.length)),net:+total.toFixed(2),perTrade:+mean.toFixed(2),profitFactor:+(gw/Math.max(1e-9,gl)).toFixed(2),avgWin:+(gw/Math.max(1,wins.length)).toFixed(2),avgLoss:+(-gl/Math.max(1,losses.length)).toFixed(2),maxDD:+dd.toFixed(2),winDays:pct(dayNets.filter(d=>d.net>0).length/dayNets.length),half1:+h1.toFixed(2),half2:+h2.toFixed(2),tstat:+tstat.toFixed(2),byYear:Object.fromEntries(Object.entries(byYear).map(([k,v])=>[k,+v.toFixed(2)])),exits}));
}
console.error("days",list.length,list[0].date,list.at(-1).date);
const only=process.argv[4];
if(only==="styles") { for(const s of ["desk:steady","desk:balanced","desk:aggressive"]) report(s,{cap:true},windowArg); }
else for(const window of [windowArg]) for(const s of ["auto","trend","reversion","breakout","random"]) { report(s,{cap:true},window); report(s,{cap:false,dailyLimit:100},window); }
