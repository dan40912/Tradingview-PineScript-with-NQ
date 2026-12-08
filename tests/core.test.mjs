import test from "node:test";
import assert from "node:assert/strict";
import { parseMarketCSV } from "../public/data/market-csv.js";
import { decide } from "../server/decide.mjs";
import { runOpenAI } from "../server/openai-api.mjs";
import "../public/replay/timeframe.js";
import "../public/replay/strategy.js";
import "../public/replay/contracts.js";
import { compareScenario } from "../research/compare.mjs";
import { createRequire } from "node:module";
import { validateStrategyContext, strategyAvailability } from "../public/data/strategy-context.js";
import { compareRecords } from "../public/results/records.js";

test("mode comparison recomputes statistics and separates cost, model and repeated runs",()=>{
  const record={type:"good-trader-session",version:1,ended:true,sessionId:"00000000-0000-0000-0000-000000000001",mode:"teach",instrument:"MNQ",dataset:{barCount:60,firstBar:570,lastBar:629,timeBasis:"scenario-minute",hash:"a".repeat(64),source:{type:"synthetic"},instrument:{symbol:"MNQ"}},simulation:{version:1,quantity:1,dailyLimit:100,commissionPerSide:0.75},rule:{name:"fixture"},closed:[{pnl:20,comm:1.5,inst:"MNQ",qty:1},{pnl:-10,comm:1.5,inst:"MNQ",qty:1}],aiDecisions:[],statistics:{winRate:1}};
  const result=compareRecords([record,record]);
  assert.equal(result[0].rows[0].statistics.winRate,0.5);
  assert.equal(result[0].rows[0].sessions,1);
  const alternate={...record,sessionId:"00000000-0000-0000-0000-000000000002",simulation:{...record.simulation,dailyLimit:300}};
  assert.equal(compareRecords([record,alternate]).length,2);
  assert.equal(compareRecords([record,{...alternate,simulation:record.simulation,repeat:true}])[0].rows.length,2);
  assert.throws(()=>compareRecords([record,{...record,closed:[]}]),/衝突/);
});
const require=createRequire(import.meta.url);
const legacyValue=require("../research/vendor/value-coach.cjs");
const legacyRR=require("../research/vendor/rr-coach.cjs");
globalThis.ValueCoach=legacyValue;
globalThis.RRCoach=legacyRR;
globalThis.AutoCoach=require("../research/vendor/auto-coach.cjs");
await import("../public/replay/legacy-adapter.js");

test("legacy bridge retains I2 exits and enforces actual remaining risk",()=>{
  const start=Date.parse("2026-01-02T14:30:00Z")/60000;
  const bars=Array.from({length:16},(_,i)=>({m:start+i,o:i?105:120,h:i?106:121,l:104,c:105}));
  const context={sameContract:true,contract:"MNQH26",previousContract:"MNQH26",VAL:100,VAH:110};
  for (const dailyLimit of [100,300]) {
    const sim=ExamSim.create({inst:"MNQ",maxLoss:dailyLimit,comm:{NQ:2.25,MNQ:0.75}});
    const coach=GoodTraderLegacy.create({key:"i2",sim,bars,instrument:"MNQ",context,dailyLimit});
    for(let i=0;i<=10;i++){sim.tick(bars[i].o,bars[i].m,true);coach.open(i);}
    assert.equal(sim.S.pos.qty,dailyLimit===300?-1:0);
    if(dailyLimit===300){assert.equal(sim.S.pos.sl,250);assert.equal(sim.S.pos.tp,50);}
  }
});

test("legacy C1 bridge derives 2R exits from ATR after opening range confirmation",()=>{
  const start=Date.parse("2026-01-02T14:30:00Z")/60000;
  const bars=Array.from({length:36},(_,i)=>({m:start+i,o:i<30?20000:20004,h:i<30?20001:20005,l:19999,c:i<30?20000:20004}));
  const sim=ExamSim.create({inst:"MNQ",maxLoss:100,comm:{NQ:2.25,MNQ:0.75}});
  const context={sameContract:true,contract:"MNQH26",previousContract:"MNQH26",PDC:19900,atr:200,atrLookback:10};
  const coach=GoodTraderLegacy.create({key:"rr",sim,bars,instrument:"MNQ",context,dailyLimit:100});
  for(let i=0;i<=35;i++){sim.tick(bars[i].o,bars[i].m,true);coach.open(i);}
  assert.equal(sim.S.pos.qty,1);
  assert.equal(sim.S.pos.tp-sim.S.pos.avg,40);
  assert.equal(sim.S.pos.avg-sim.S.pos.sl,20);
});

test("legacy bridge applies New York clock through both daylight offsets without future bars",()=>{
  for(const date of ["2026-01-02T14:30:00Z","2026-07-02T13:30:00Z"]) {
    const start=Date.parse(date)/60000;
    const base=Array.from({length:16},(_,i)=>({m:start+i,o:i?105:120,h:i?106:121,l:104,c:105}));
    const context={sameContract:true,contract:"fixture",previousContract:"fixture",VAL:100,VAH:110};
    const outcomes=[];
    for(const futurePrice of [105,99999]) {
      const bars=base.map((b,i)=>i>10?{...b,o:futurePrice,h:futurePrice,l:futurePrice,c:futurePrice}:b);
      const sim=ExamSim.create({inst:"MNQ",maxLoss:300,comm:{NQ:2.25,MNQ:0.75}});
      const coach=GoodTraderLegacy.create({key:"i2",sim,bars,instrument:"MNQ",context,dailyLimit:300});
      for(let i=0;i<=10;i++){sim.tick(bars[i].o,bars[i].m,true);coach.open(i);}
      outcomes.push(JSON.stringify(sim.S.pos));
    }
    assert.equal(outcomes[0],outcomes[1]);
    assert.equal(JSON.parse(outcomes[0]).qty,-1);
  }
});

test("restored legacy position synchronizes one exit with the correct local minute",()=>{
  const start=Date.parse("2026-01-02T14:30:00Z")/60000;
  const bars=Array.from({length:16},(_,i)=>({m:start+i,o:i?105:120,h:i?106:121,l:104,c:105}));
  const context={sameContract:true,contract:"fixture",previousContract:"fixture",VAL:100,VAH:110};
  const sim=ExamSim.create({inst:"MNQ",maxLoss:300,comm:{NQ:2.25,MNQ:0.75}});
  const coach=GoodTraderLegacy.create({key:"i2",sim,bars,instrument:"MNQ",context,dailyLimit:300});
  for(let i=0;i<=10;i++){sim.tick(bars[i].o,bars[i].m,true);coach.open(i);}
  const nextSim=ExamSim.create({inst:"MNQ",maxLoss:300,comm:{NQ:2.25,MNQ:0.75}});
  Object.assign(nextSim.S,JSON.parse(JSON.stringify(sim.S)));
  const resumed=GoodTraderLegacy.create({key:"i2",sim:nextSim,bars,instrument:"MNQ",context,dailyLimit:300});
  resumed.restore(JSON.parse(JSON.stringify(coach.state)));
  nextSim.tick(250,start+10.5,false);resumed.sync();resumed.sync();
  assert.equal(resumed.state.trades.length,1);
  assert.equal(resumed.state.trades[0].result.t,580.5);
  assert.equal(nextSim.S.pos.qty,0);
});

test("strategy background requires past dated source, matching session and explicit ATR basis",()=>{
  const bars=[{timestamp:Date.parse("2026-01-02T14:30:00Z")}];
  const input={version:1,sessionDate:"2026-01-02",asOf:"2026-01-01",contract:"MNQH26",previousContract:"MNQH26",source:"使用者自有資料",VAL:20000,VAH:20100,PDC:20050,atr:400,atrLookback:10};
  assert.deepEqual(strategyAvailability(validateStrategyContext(input,bars)),{i2:true,hf:true,rr:true});
  assert.equal(strategyAvailability(validateStrategyContext({...input,previousContract:"MNQZ25"},bars)).i2,false);
  assert.throws(()=>validateStrategyContext({...input,asOf:"2026-01-02"},bars),/之前|日前/);
  assert.throws(()=>validateStrategyContext({...input,sessionDate:"2026-01-03"},bars),/相符/);
  assert.throws(()=>validateStrategyContext({...input,atrLookback:9},bars),/十個/);
});

test("original coaches require verified metadata and I2 confirms only completed five-minute bars",()=>{
  assert.equal(legacyValue.evaluate({},[],579).phase,"unavailable");
  assert.equal(legacyRR.evaluate({},[],599).phase,"unavailable");
  const day={sameContract:true,lv:{VAL:100,VAH:110}};
  const bars=Array.from({length:10},(_,i)=>({m:570+i,o:i?105:120,h:i?106:121,l:104,c:105}));
  assert.equal(legacyValue.evaluate(day,bars,578).phase,"waiting");
  const result=legacyValue.evaluate(day,[...bars,{m:580,o:105}],579);
  assert.equal(result.signal.direction,-1);
  assert.equal(result.signal.minute,580);
  assert.equal(result.signal.tp,50);
  assert.equal(result.signal.sl,250);
});

test("paired comparison uses fixed inputs and explicit test runner without model calls",async()=>{
  let calls=0;
  const runner=async(prompt)=>{
    calls++;
    const input=JSON.parse(prompt.split("\n").at(-1));
    assert.equal(input.intervalMinutes,5);
    assert.equal(input.completedBars.length,calls+1);
    return {raw:{action:"wait",confidence:50,reason:"mock"},model:"mock"};
  };
  const result=await compareScenario("opening",runner);
  assert.equal(calls,10);
  assert.equal(result.groups[1].statistics.winRate,null);
  assert.equal(result.groups[0].statistics.trades,4);
  assert.equal(result.groups[1].decisions[0].meta.provider,"injected-test-runner");
  await assert.rejects(()=>compareScenario("opening"),/明確/);
});

test("dataset contract fingerprints OHLC and keeps unknown contract information explicit",async()=>{
  const input={id:"fixture",bars:[{m:570,o:1,h:2,l:1,c:2}],instrument:"MNQ",source:{type:"synthetic"}};
  const contract=globalThis.GoodTraderContracts;
  const a=await contract.dataset(input);
  const b=await contract.dataset({...input,bars:[{...input.bars[0],note:"ignored"}]});
  const c=await contract.dataset({...input,bars:[{...input.bars[0],c:1}]});
  assert.equal(a.hash,b.hash);
  assert.notEqual(a.hash,c.hash);
  assert.equal(a.instrument.contract,null);
  assert.equal(a.instrument.pointValue,2);
  assert.equal(a.timeBasis,"scenario-minute");
  assert.throws(()=>contract.instrument("ES"),/未知/);
});

test("strategy metadata survives validation; unknown executable fields are rejected",()=>{
  const rule={version:1,model:"consecutive-candles",name:"自訂",count:2,tp:10,sl:10};
  const validate=globalThis.GoodTraderStrategy.validate;
  assert.equal(validate(rule).author,"未提供");
  assert.equal(validate({...rule,author:"使用者",revision:"r2"}).revision,"r2");
  assert.throws(()=>validate({...rule,script:"buy()"}),/不支援/);
  assert.throws(()=>validate({...rule,instruments:["ES"]}),/商品/);
});

test("five-minute aggregation excludes partial buckets, gaps and future changes",()=>{
  const bars=Array.from({length:16},(_,i)=>({m:570+i,o:i,h:i+2,l:i-1,c:i+1}));
  const aggregate=globalThis.GoodTraderTimeframe.completedFiveMinuteBars;
  assert.deepEqual(aggregate(bars,4),[]);
  assert.deepEqual(aggregate(bars,5),[{m:570,o:0,h:6,l:-1,c:5}]);
  const before=aggregate(bars,10);
  bars[10]={...bars[10],h:99999};
  assert.deepEqual(aggregate(bars,10),before);
  assert.equal(aggregate(bars.filter(b=>b.m!==572),14).some(b=>b.m===570),false);
  assert.equal(aggregate(bars.slice(1),8).some(b=>b.m===570),false);
});

const header="timestamp,open,high,low,close,symbol";
const rows=["2026-01-02T14:30:00Z,20000,20001,19999,20000,MNQ","2026-01-02T14:31:00Z,20000,20001,19999,20000,MNQ"];
test("CSV validates order, OHLC and explicit timezone",()=>{
  const csv=[header,...rows].join(String.fromCharCode(10));
  assert.equal(parseMarketCSV(csv).bars.length,2);
  assert.throws(()=>parseMarketCSV([header,rows[0],rows[0]].join(String.fromCharCode(10))),/重複/);
  assert.throws(()=>parseMarketCSV(csv.replace("20001","19998")),/OHLC/);
  assert.throws(()=>parseMarketCSV(csv.replaceAll("00Z","00")),/時區/);
});
test("CSV mapping validates original names and rejects duplicate mappings",()=>{
  const csv=["time,o,h,l,c,ticker",...rows].join(String.fromCharCode(10));
  const mapping={timestamp:"time",open:"o",high:"h",low:"l",close:"c",symbol:"ticker"};
  assert.equal(parseMarketCSV(csv,mapping).symbol,"MNQ");
  assert.throws(()=>parseMarketCSV(csv,{...mapping,high:"o"}),/重複/);
});
const snapshot={instrument:"MNQ",price:0,completedBars:[{o:0,h:2,l:-1,c:1},{o:1,h:3,l:0,c:2}],remainingRisk:100,stopPoints:10,confirmationBars:2};
test("AI validates risk before calling the provider",async()=>{
  const result=await decide({...snapshot,remainingRisk:1},()=>assert.fail("provider must not be called"));
  assert.equal(result.decision.action,"wait");
  assert.match(result.decision.reason,/超出/);
});

test("AI input fingerprint uses only the normalized visible snapshot",async()=>{
  const runner=async()=>({raw:{action:"wait",confidence:80,reason:"觀望"}});
  const a=await decide(snapshot,runner);
  const b=await decide({...snapshot,hiddenFuture:[9999],date:"private"},runner);
  const c=await decide({...snapshot,price:1},runner);
  assert.match(a.meta.snapshotHash,/^[a-f0-9]{64}$/);
  assert.equal(a.meta.snapshotHash,b.meta.snapshotHash);
  assert.notEqual(a.meta.snapshotHash,c.meta.snapshotHash);
});
test("AI malformed output and transport failure remain wait",async()=>{
  const invalid=await decide(snapshot,async()=>({raw:{action:"buy"}}));
  assert.equal(invalid.decision.action,"wait");
  const failed=await decide(snapshot,async()=>{throw Error("offline")});
  assert.equal(failed.decision.action,"wait");
  assert.equal(failed.retryable,true);
});
test("API requires a local key and sends strict structured output",async()=>{
  const previous=process.env.OPENAI_API_KEY;
  try {
    delete process.env.OPENAI_API_KEY;
    await assert.rejects(()=>runOpenAI("test",{},{}),/尚未設定/);
    process.env.OPENAI_API_KEY="fixture-local-only";
    const output=await runOpenAI("test",{type:"object"},{model:"fixture",effort:"high"},async(url,options)=>{
      assert.equal(url,"https://api.openai.com/v1/responses");
      const body=JSON.parse(options.body);
      assert.equal(body.store,false);
      assert.equal(body.text.format.strict,true);
      return {ok:true,json:async()=>({status:"completed",output:[{type:"message",content:[{type:"output_text",text:'{"action":"wait"}'}]}]})};
    });
    assert.equal(output.raw.action,"wait");
  } finally {
    if(previous===undefined)delete process.env.OPENAI_API_KEY;else process.env.OPENAI_API_KEY=previous;
  }
});

test("AI rejects impossible OHLC and invalid stop tick before model access",async()=>{
  const forbidden=()=>assert.fail("invalid snapshot reached provider");
  assert.equal((await decide({...snapshot,completedBars:[{o:0,h:-1,l:-2,c:1},snapshot.completedBars[1]]},forbidden)).decision.action,"wait");
  assert.equal((await decide({...snapshot,stopPoints:10.1},forbidden)).decision.action,"wait");
});
test("AI strips unknown bar metadata and records actual provider model",async()=>{
  const input={...snapshot,completedBars:snapshot.completedBars.map(bar=>({...bar,date:"secret-date",instruction:"untrusted"}))};
  const out=await decide(input,async(prompt)=>{
    assert.equal(prompt.includes("secret-date"),false);
    assert.equal(prompt.includes("untrusted"),false);
    return {raw:{action:"wait",confidence:80,reason:"等待"},model:"actual-provider-model"};
  });
  assert.equal(out.meta.model,"actual-provider-model");
  assert.ok(out.meta.configuredModel);
});

test("CSV rejects calendar rollover and accepts valid leap dates",()=>{
  const make=date=>[header,...rows.map(row=>row.replace("2026-01-02",date))].join(String.fromCharCode(10));
  assert.throws(()=>parseMarketCSV(make("2026-02-30")),/日期無效/);
  assert.throws(()=>parseMarketCSV(make("2025-02-29")),/日期無效/);
  assert.equal(parseMarketCSV(make("2024-02-29")).bars.length,2);
});

test("Ollama requests local structured output and rejects unfinished responses",async()=>{
  const {runOllama}=await import("../server/ollama.mjs");
  const result=await runOllama("test",{type:"object"},{model:"local-fixture"},async(url,options)=>{
    assert.equal(url,"http://127.0.0.1:11434/api/chat");
    const request=JSON.parse(options.body);
    assert.equal(request.stream,false);
    assert.deepEqual(request.format,{type:"object"});
    return {ok:true,json:async()=>({done:true,model:"local-fixture",message:{content:'{"action":"wait"}'}})};
  });
  assert.equal(result.raw.action,"wait");
  await assert.rejects(()=>runOllama("test",{}, {model:"local"},async()=>({ok:true,json:async()=>({done:false})})),/未完成/);
});

test("Trade statistics use net profit and all closed trades as denominator",async()=>{
  await import("../public/replay/stats.js");
  const {summarize}=globalThis.GoodTraderStats;
  const stats=summarize([{pnl:10,comm:1},{pnl:1,comm:2},{pnl:2,comm:2}]);
  assert.deepEqual([stats.wins,stats.losses,stats.breakeven],[1,1,1]);
  assert.equal(stats.winRate,1/3);
  assert.equal(stats.total,8);
  assert.equal(summarize([]).winRate,null);
  assert.throws(()=>summarize([{pnl:1,comm:-1}]),/無效/);
});

await import("../public/replay/ladder.js");
const L=globalThis.GoodTraderLadder;
const sid=n=>"00000000-0000-0000-0000-"+String(n).padStart(12,"0");
function ladderRecord(overrides={}) {
  return {type:"good-trader-session",version:1,ended:true,mode:"exam",sessionId:sid(overrides.n ?? 1),parentSessionId:null,
    scenario:"opening",scenarioTitle:"開盤追價練習",attempt:1,repeat:false,instrument:"MNQ",
    dataset:{hash:"b".repeat(64),source:{type:"synthetic"}},simulation:{version:1,quantity:1,dailyLimit:100,commissionPerSide:0.75},
    closed:[{pnl:20,comm:1.5,inst:"MNQ",qty:1}],maxDrawdown:5,dailyLossHit:false,...overrides};
}
function memoryStorage(){const map=new Map();return {getItem:k=>map.has(k)?map.get(k):null,setItem:(k,v)=>map.set(k,String(v)),removeItem:k=>map.delete(k)};}
function openAccount(storage,now){const r=L.currentAccount(storage,now);assert.equal(r.error,null);return r.state.account.id;}
const loss=amount=>[{pnl:-amount,comm:0,inst:"MNQ",qty:1}];

test("ladder accounts start at $50,000 and settled sessions count in the matching mode account",()=>{
  const storage=memoryStorage();
  const accountId=openAccount(storage,"2026-12-08T01:00:00.000Z");
  const state=L.accountStatus(storage,accountId);
  assert.deepEqual([state.equity,state.account.maxDailyLoss,state.blown],[50000,3000,false]);
  for (const mode of ["teach","ai"]) assert.match(L.record(storage,ladderRecord({mode,accountId})).reason,/模式和帳戶不符/);
  assert.equal(L.record(storage,ladderRecord({ended:false,accountId})).saved,false);
  const first=L.record(storage,ladderRecord({accountId}),"2026-12-08T01:00:00.000Z");
  assert.deepEqual([first.added,first.placement.board,first.placement.rank,first.account.equity],[true,"first",1,50018.5]);
  assert.equal(L.record(storage,ladderRecord({accountId}),"2026-12-08T02:00:00.000Z").added,false);
  L.record(storage,ladderRecord({n:2,attempt:2,repeat:true,accountId,closed:loss(10)}),"2026-12-08T03:00:00.000Z");
  const r3=L.record(storage,ladderRecord({n:3,attempt:3,repeat:true,accountId,closed:[{pnl:40,comm:1.5,inst:"MNQ",qty:1}]}),"2026-12-08T04:00:00.000Z");
  assert.deepEqual([r3.placement.rank,r3.placement.total,r3.placement.personalBest],[1,2,true]);
  const {groups}=L.board(L.load(storage).store);
  assert.deepEqual(groups[0].repeat.map(e=>[e.rank,e.net]),[[1,38.5],[2,-10]]);
  assert.equal(groups[0].latestRepeat.net,38.5);
});

test("each session is one trading day: losing $3,000 in one day blows up the account; losses across days do not",()=>{
  const storage=memoryStorage();
  const a=openAccount(storage,"2026-12-08T01:00:00.000Z");
  L.record(storage,ladderRecord({n:1,accountId:a,closed:loss(2000)}),"2026-12-08T01:00:00.000Z");
  const day2=L.record(storage,ladderRecord({n:2,accountId:a,attempt:2,repeat:true,closed:loss(2000)}),"2026-12-08T01:10:00.000Z");
  assert.deepEqual([day2.blownUp,day2.account.equity,day2.account.worstDay,day2.account.tradingDays,day2.account.profit],[false,46000,-2000,2,-4000]);
  const blown=L.record(storage,ladderRecord({n:3,accountId:a,attempt:3,repeat:true,closed:loss(3000)}),"2026-12-08T01:20:00.000Z");
  assert.deepEqual([blown.blownUp,blown.placement],[true,null]);
  const board=L.board(L.load(storage).store);
  assert.deepEqual([board.groups.length,board.blownAccounts.length,board.active.length],[0,1,0]);
  const b=openAccount(storage,"2026-12-08T02:00:00.000Z");
  assert.notEqual(a,b);
  assert.deepEqual([L.accountStatus(storage,b).equity,L.accountStatus(storage,b).tradingDays],[50000,0]);
  assert.equal(L.record(storage,ladderRecord({n:4,accountId:a,attempt:4,repeat:true}),"2026-12-08T03:00:00.000Z").blownUp,true);
  const after=L.board(L.load(storage).store);
  assert.deepEqual([after.groups.length,after.active.length,after.active[0].rank],[0,1,1]);
});

test("live sessions rank with open P&L and blow up the account in real time",()=>{
  const storage=memoryStorage();
  const now="2026-12-08T03:00:00.000Z";
  const a=openAccount(storage,now);
  L.record(storage,ladderRecord({accountId:a,closed:loss(2500)}),"2026-12-08T02:00:00.000Z");
  const live=L.setLive(storage,"slot-a",ladderRecord({n:2,attempt:2,repeat:true,ended:false,closed:[],equity:55,accountId:a}),now);
  assert.deepEqual([live.live,live.placement.board,live.placement.rank,live.account.todayPnl,live.account.todayRoom,live.account.tradingDays],[true,"repeat",1,55,3055,2]);
  L.setLive(storage,"slot-a",ladderRecord({n:2,attempt:2,repeat:true,ended:false,closed:[],equity:-2999,accountId:a}),now);
  assert.equal(L.loadLive(storage,Date.parse(now)).length,1);
  const blown=L.setLive(storage,"slot-a",ladderRecord({n:2,attempt:2,repeat:true,ended:false,closed:[],equity:-3000,accountId:a}),now);
  assert.deepEqual([blown.live,blown.blownUp],[false,true]);
  assert.equal(L.loadLive(storage,Date.parse(now)).length,0);
  assert.equal(L.board(L.load(storage).store).groups.length,0);
  assert.notEqual(openAccount(storage,now),a);
  const b=L.load(storage).store.current[JSON.stringify(["玩家","exam"])];
  L.setLive(storage,"slot-b",ladderRecord({n:5,ended:false,closed:[],equity:1,accountId:b}),"2026-12-07T01:00:00.000Z");
  assert.equal(L.loadLive(storage,Date.parse(now)).length,0);
  L.clearLive(storage,"slot-b");
  assert.equal(storage.getItem(L.LIVE_KEY),null);
});

test("ladder ranking ties, v1 migration, import merge and corrupt storage",()=>{
  const storage=memoryStorage();
  const a=openAccount(storage,"2026-12-08T00:00:00.000Z");
  const base={attempt:2,repeat:true,accountId:a};
  for (const [i,r] of [ladderRecord({...base,n:3,dailyLossHit:true,maxDrawdown:1}),ladderRecord({...base,n:4,maxDrawdown:9}),ladderRecord({...base,n:5,maxDrawdown:2}),ladderRecord({...base,n:6,maxDrawdown:2})].entries())
    L.record(storage,r,"2026-12-08T0"+(5-i)+":00:00.000Z");
  assert.deepEqual(L.board(L.load(storage).store).groups[0].repeat.map(e=>e.sessionId.at(-1)),["6","5","4","3"]);
  const v1=JSON.stringify({type:"good-trader-ladder",version:1,entries:[{...L.entryFromRecord(ladderRecord({accountId:a}),"2026-12-08T01:00:00.000Z").entry,accountId:undefined}]});
  const migrated=L.parseStore(v1);
  assert.deepEqual([migrated.accounts.length,migrated.entries[0].accountId,migrated.accounts[0].player,migrated.accounts[0].lane,migrated.entries[0].lane],[1,migrated.accounts[0].id,"玩家","exam","exam"]);
  const v2={type:"good-trader-ladder",version:2,currentAccountId:a,accounts:[{id:a,createdAt:"2026-12-08T00:00:00.000Z",startingBalance:50000,maxDailyLoss:3000,blownAt:null}],entries:[{...L.entryFromRecord(ladderRecord({accountId:a}),"2026-12-08T01:00:00.000Z",{accountId:a}).entry,lane:undefined}]};
  const fromV2=L.parseStore(JSON.stringify(v2));
  assert.deepEqual([fromV2.accounts[0].player,fromV2.entries[0].lane,fromV2.current[JSON.stringify(["玩家","exam"])]],["玩家","exam",a]);
  const store=L.load(storage).store;
  const merged=L.merge(store,L.parseStore(L.serialize(store)));
  assert.deepEqual([merged.added,merged.duplicates],[0,4]);
  const conflict=L.merge(store,{...store,entries:[{...store.entries[0],net:999}]});
  assert.equal(conflict.conflicts,1);
  assert.throws(()=>L.parseStore(JSON.stringify({...JSON.parse(L.serialize(store)),entries:[{...store.entries[0],accountId:sid(99)}]})),/不存在的帳戶/);
  assert.throws(()=>L.parseStore(JSON.stringify({...JSON.parse(L.serialize(store)),accounts:[{...store.accounts[0],maxDailyLoss:999999}]})),/帳戶資料無效/);
  assert.throws(()=>L.parseStore("{}"),/格式/);
  const bad=memoryStorage();bad.setItem(L.KEY,"not json");
  assert.equal(L.record(bad,ladderRecord({accountId:a})).saved,false);
  assert.equal(bad.getItem(L.KEY),"not json");
});

// 內建 AI 交易員：不看未來、依策略判斷、TP／SL 通過 ai-exits-v1 風控。
import "../public/replay/ai-traders.js";
test("built-in AI traders decide only from completed bars and pass the exit risk check",async()=>{
  await import("../public/replay/scenarios.js"); await import("../public/replay/ai-risk.js");
  const T=globalThis.GoodTraderAITraders;
  assert.deepEqual(Object.keys(T.STRATEGIES),["auto","trend","reversion","breakout"]);
  const bars=GoodTraderSyntheticBars("daily");
  assert.equal(T.decide({strategy:"trend",bars:bars.slice(0,5)}).action,"wait");
  const trend=T.decide({strategy:"trend",bars:bars.slice(0,15),instrument:"MNQ",remainingRisk:100});
  assert.equal(trend.action,"short");
  assert.equal(trend.checks.every(item=>item.ok),true);
  assert.equal(GoodTraderAIRisk.validate(trend,"MNQ",100).ok,true);
  assert.equal(trend.tpPoints,trend.slPoints*2);
  // 改動游標之後的 K 棒（未來資料），判斷不變。
  const future=bars.map((bar,i)=>i>=15?{...bar,o:1,h:2,l:0.5,c:1}:bar);
  assert.deepEqual(T.decide({strategy:"auto",bars:future.slice(0,15)}),T.decide({strategy:"auto",bars:bars.slice(0,15)}));
  const auto=T.decide({strategy:"auto",bars:bars.slice(0,15)});
  assert.equal(auto.regime,"趨勢盤");
  assert.equal(auto.strategy,"trend");
  assert.match(auto.checks[0].label,/盤勢判斷/);
  assert.equal(T.decide({strategy:"breakout",bars:bars.slice(0,20)}).action,"short");
  const unknown=T.decide({strategy:"nope",bars:bars.slice(0,15)});
  assert.equal(unknown.selected,"auto");
  // 盤整：價格偏離均值且最後一根回頭 → 區間反轉。
  const flat=Array.from({length:20},(_,i)=>({m:i,o:100,h:101,l:99,c:100+(i%2?0.5:-0.5)}));
  flat.push({m:20,o:97,h:97.5,l:96,c:97.25});
  const rev=T.decide({strategy:"reversion",bars:flat});
  assert.equal(rev.action,"long");
  assert.equal(GoodTraderAIRisk.validate(rev,"MNQ",100).ok,true);
  assert.equal(T.decide({strategy:"trend",bars:flat}).action,"wait");
});

test("players register a name and every mode has its own labelled account on one ladder",()=>{
  const storage=memoryStorage();
  assert.equal(L.getPlayer(storage),null);
  assert.equal(L.setPlayer(storage,"   ").ok,false);
  assert.equal(L.setPlayer(storage,"<b>x</b>").ok,false);
  assert.equal(L.setPlayer(storage,"x".repeat(17)).ok,false);
  assert.deepEqual(L.setPlayer(storage,"  Jay  "),{ok:true,player:"Jay"});
  assert.equal(L.getPlayer(storage),"Jay");
  const now="2026-12-08T01:00:00.000Z";
  const open=(player,lane)=>{const r=L.currentAccount(storage,{player,lane},now);assert.equal(r.error,null);return r.state;};
  const manual=open("Jay","exam"), coach=open("Jay","teach"), ai=open("Jay","ai-trend"), amy=open("Amy","ai-trend");
  assert.equal(new Set([manual,coach,ai,amy].map(s=>s.account.id)).size,4);
  assert.deepEqual([manual.label,coach.label,ai.label,amy.label],["Jay-手動交易","Jay-教練示範","Jay-AI趨勢跟隨","Amy-AI趨勢跟隨"]);
  assert.equal(open("Jay","ai-trend").account.id,ai.account.id);
  assert.match(L.currentAccount(storage,{player:"Jay",lane:"ai-magic"}).error,/模式/);
  L.record(storage,ladderRecord({n:1,mode:"exam",lane:"exam",accountId:manual.account.id}),now);
  L.record(storage,ladderRecord({n:2,mode:"teach",lane:"teach",accountId:coach.account.id,closed:loss(10)}),now);
  const r=L.record(storage,ladderRecord({n:3,mode:"ai",lane:"ai-trend",accountId:ai.account.id,closed:[{pnl:60,comm:1.5,inst:"MNQ",qty:1}]}),now);
  assert.equal(r.saved,true);
  assert.equal(L.record(storage,ladderRecord({n:4,mode:"ai",lane:"ai-trend",accountId:manual.account.id})).saved,false);
  // 帳戶被刪掉時，用名字＋模式找回或開新帳戶。
  const viaName=L.record(storage,ladderRecord({n:5,mode:"ai",lane:"ai-trend",player:"Amy",accountId:sid(77)}),now);
  assert.equal(viaName.account.account.id,amy.account.id);
  const board=L.board(L.load(storage).store);
  assert.deepEqual(board.active.slice(0,3).map(s=>[s.rank,s.label,s.profit]),[[1,"Jay-AI趨勢跟隨",58.5],[2,"Jay-手動交易",18.5],[3,"Amy-AI趨勢跟隨",18.5]]);
  assert.deepEqual(board.groups[0].first.map(e=>e.lane),["ai-trend","exam","ai-trend","teach"]);
  const roundTrip=L.parseStore(L.serialize(L.load(storage).store));
  assert.equal(roundTrip.accounts.length,4);
  assert.throws(()=>L.parseStore(JSON.stringify({...JSON.parse(L.serialize(roundTrip)),accounts:[{...roundTrip.accounts[0],player:""}]})),/帳戶資料無效/);
});

test("AI trading team: style sets risk, every reviewer speaks, any veto stops the order",async()=>{
  await import("../public/replay/scenarios.js"); await import("../public/replay/ai-risk.js"); await import("../public/replay/ai-desk.js");
  const D=globalThis.GoodTraderAIDesk;
  assert.deepEqual(Object.keys(D.STYLES),["steady","balanced","aggressive"]);
  const bars=GoodTraderSyntheticBars("daily").slice(0,15);
  const run=(style,extra={})=>D.deliberate({style,strategy:"auto",bars,instrument:"MNQ",remainingRisk:100,closed:[],...extra});
  const steady=run("steady"), balanced=run("balanced"), aggressive=run("aggressive");
  for (const r of [steady,balanced,aggressive]) {
    assert.equal(r.action,"short");
    assert.equal(r.discussion.at(-1).role,"交易員");
    assert.deepEqual(r.discussion.map(x=>x.who),["safety","position","market","policy","authorization","tpsl","risk","execution","trader"]);
    assert.equal(GoodTraderAIRisk.validate(r,"MNQ",100).ok,true);
  }
  assert.ok(steady.slPoints<balanced.slPoints && balanced.slPoints<aggressive.slPoints);
  assert.ok(aggressive.tpPoints/aggressive.slPoints>balanced.tpPoints/balanced.slPoints);
  // 部位管理員：穩健型一天一筆就停；積極型虧一筆還能繼續。
  const lost=[{pnl:-20,comm:1.5,why:"止損"}];
  assert.equal(run("steady",{closed:lost}).action,"wait");
  assert.equal(run("balanced",{closed:lost}).discussion.find(x=>x.who==="position").verdict,"veto");
  assert.equal(run("aggressive",{closed:lost}).action,"short");
  assert.equal(run("aggressive",{closed:lost}).discussion[0].role,"複盤教練");
  // 風控主管：今天剩餘額度不夠就否決。
  const vetoed=run("balanced",{remainingRisk:10});
  assert.equal(vetoed.action,"wait");
  assert.equal(vetoed.discussion.find(x=>x.who==="risk").verdict,"veto");
  // 安全守門員：資料不夠不討論下去。
  assert.equal(D.deliberate({style:"aggressive",bars:bars.slice(0,5),closed:[]}).discussion[0].verdict,"veto");
  // 不看未來：只傳已完成 K 棒，結果與後面的行情無關。
  const all=GoodTraderSyntheticBars("daily");
  assert.deepEqual(D.deliberate({style:"aggressive",strategy:"auto",bars:all.slice(0,15),remainingRisk:100,closed:[]}),aggressive);
});
