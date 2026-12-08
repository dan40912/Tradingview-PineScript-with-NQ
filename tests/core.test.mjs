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
function ladderRecord(overrides={}) {
  return {type:"good-trader-session",version:1,ended:true,mode:"exam",sessionId:"00000000-0000-0000-0000-00000000000"+(overrides.n ?? 1),parentSessionId:null,
    scenario:"opening",scenarioTitle:"開盤追價練習",attempt:1,repeat:false,instrument:"MNQ",
    dataset:{hash:"b".repeat(64),source:{type:"synthetic"}},simulation:{version:1,quantity:1,dailyLimit:100,commissionPerSide:0.75},
    closed:[{pnl:20,comm:1.5,inst:"MNQ",qty:1}],maxDrawdown:5,dailyLossHit:false,...overrides};
}
function memoryStorage(){const map=new Map();return {getItem:k=>map.has(k)?map.get(k):null,setItem:(k,v)=>map.set(k,String(v)),removeItem:k=>map.delete(k)};}

test("ladder records only settled manual sessions and ranks first attempts apart from repeats",()=>{
  const storage=memoryStorage();
  assert.equal(GoodTraderLadder.record(storage,ladderRecord({mode:"teach"})).saved,false);
  assert.equal(GoodTraderLadder.record(storage,ladderRecord({mode:"ai"})).saved,false);
  assert.equal(GoodTraderLadder.record(storage,ladderRecord({ended:false})).saved,false);
  const first=GoodTraderLadder.record(storage,ladderRecord(),"2026-12-08T01:00:00.000Z");
  assert.deepEqual([first.saved,first.added,first.placement.board,first.placement.rank,first.placement.total],[true,true,"first",1,1]);
  // 同一 session 再結算（例如重載）不重複計分
  assert.equal(GoodTraderLadder.record(storage,ladderRecord(),"2026-12-08T02:00:00.000Z").added,false);
  const r2=GoodTraderLadder.record(storage,ladderRecord({n:2,attempt:2,repeat:true,closed:[{pnl:-10,comm:1.5,inst:"MNQ",qty:1}]}),"2026-12-08T03:00:00.000Z");
  const r3=GoodTraderLadder.record(storage,ladderRecord({n:3,attempt:3,repeat:true,closed:[{pnl:40,comm:1.5,inst:"MNQ",qty:1}]}),"2026-12-08T04:00:00.000Z");
  assert.deepEqual([r2.placement.board,r2.placement.rank],["repeat",1]);
  assert.deepEqual([r3.placement.rank,r3.placement.total,r3.placement.personalBest],[1,2,true]);
  const [group]=GoodTraderLadder.board(GoodTraderLadder.load(storage).entries);
  assert.deepEqual(group.first.map(e=>e.net),[18.5]);
  assert.deepEqual(group.repeat.map(e=>[e.rank,e.net]),[[1,38.5],[2,-11.5]]);
  assert.equal(group.latestRepeat.net,38.5);
});

test("ladder separates risk settings, drops blown-up sessions and breaks ties by drawdown, then time",()=>{
  const storage=memoryStorage();
  GoodTraderLadder.record(storage,ladderRecord({simulation:{version:1,quantity:1,dailyLimit:300,commissionPerSide:0.75}}),"2026-12-08T01:00:00.000Z");
  GoodTraderLadder.record(storage,ladderRecord({n:2}),"2026-12-08T01:00:00.000Z");
  assert.equal(GoodTraderLadder.board(GoodTraderLadder.load(storage).entries).length,2);
  const base={attempt:2,repeat:true};
  const entries=[
    ladderRecord({...base,n:3,dailyLossHit:true,maxDrawdown:1}),ladderRecord({...base,n:4,maxDrawdown:9}),
    ladderRecord({...base,n:5,maxDrawdown:2}),ladderRecord({...base,n:6,maxDrawdown:2})
  ].map((r,i)=>GoodTraderLadder.entryFromRecord(r,"2026-12-08T0"+(5-i)+":00:00.000Z").entry);
  const [group]=GoodTraderLadder.board(entries);
  assert.deepEqual(group.repeat.map(e=>e.sessionId.at(-1)),["6","5","4"]);
  assert.equal(group.blownUp,1);
});

test("ladder import validates, de-duplicates, keeps existing on conflict and refuses corrupt storage",()=>{
  const a=GoodTraderLadder.entryFromRecord(ladderRecord(),"2026-12-08T01:00:00.000Z").entry;
  const b=GoodTraderLadder.entryFromRecord(ladderRecord({n:2,attempt:2,repeat:true}),"2026-12-08T02:00:00.000Z").entry;
  const merged=GoodTraderLadder.merge([a],GoodTraderLadder.parseStore(GoodTraderLadder.serialize([a,b,])));
  assert.deepEqual([merged.added,merged.duplicates,merged.entries.length],[1,1,2]);
  const conflict=GoodTraderLadder.merge([a],[{...a,net:999}]);
  assert.deepEqual([conflict.conflicts,conflict.entries[0].net],[1,18.5]);
  assert.throws(()=>GoodTraderLadder.parseStore(JSON.stringify({type:"good-trader-ladder",version:1,entries:[{...a,repeat:true}]})),/首次／重練/);
  assert.throws(()=>GoodTraderLadder.parseStore(JSON.stringify({type:"good-trader-ladder",version:1,entries:[{...a,wins:3}]})),/筆數/);
  assert.throws(()=>GoodTraderLadder.parseStore("{}"),/格式/);
  const storage=memoryStorage();storage.setItem(GoodTraderLadder.KEY,"not json");
  const result=GoodTraderLadder.record(storage,ladderRecord());
  assert.equal(result.saved,false);
  assert.equal(storage.getItem(GoodTraderLadder.KEY),"not json");
});

test("live ladder ranks in-progress sessions with open P&L and removes them on blow-up",()=>{
  const storage=memoryStorage();
  GoodTraderLadder.record(storage,ladderRecord({attempt:1}),"2026-12-08T01:00:00.000Z");
  GoodTraderLadder.record(storage,ladderRecord({n:2,attempt:2,repeat:true}),"2026-12-08T02:00:00.000Z");
  const now="2026-12-08T03:00:00.000Z";
  const live=GoodTraderLadder.setLive(storage,"slot-a",ladderRecord({n:3,attempt:3,repeat:true,ended:false,closed:[],equity:55}),now);
  assert.deepEqual([live.live,live.placement.board,live.placement.rank,live.placement.total],[true,"repeat",1,2]);
  const [group]=GoodTraderLadder.board(GoodTraderLadder.load(storage).entries,GoodTraderLadder.loadLive(storage,Date.parse(now)));
  assert.deepEqual([group.live,group.repeat[0].live,group.repeat[0].net],[1,true,55]);
  assert.equal(group.latestRepeat.sessionId.at(-1),"2");
  // 重新整理同一欄位只保留一筆
  GoodTraderLadder.setLive(storage,"slot-a",ladderRecord({n:3,attempt:3,repeat:true,ended:false,closed:[],equity:-5}),now);
  assert.equal(GoodTraderLadder.loadLive(storage,Date.parse(now)).length,1);
  // 爆倉：立即移出
  const blown=GoodTraderLadder.setLive(storage,"slot-a",ladderRecord({n:3,attempt:3,repeat:true,ended:false,closed:[],equity:-100,dailyLossHit:true}),now);
  assert.deepEqual([blown.live,blown.blownUp],[false,true]);
  assert.equal(GoodTraderLadder.loadLive(storage,Date.parse(now)).length,0);
  // 結算後的爆倉場次保存但不排名
  const settled=GoodTraderLadder.record(storage,ladderRecord({n:3,attempt:3,repeat:true,dailyLossHit:true}),now);
  assert.deepEqual([settled.saved,settled.blownUp,settled.placement],[true,true,null]);
  const [after]=GoodTraderLadder.board(GoodTraderLadder.load(storage).entries);
  assert.deepEqual([after.repeat.length,after.blownUp],[1,1]);
  // 過期的進行中紀錄不顯示；已結算的 session 不重複
  GoodTraderLadder.setLive(storage,"slot-b",ladderRecord({n:4,attempt:4,repeat:true,ended:false,closed:[],equity:1}),"2026-12-07T01:00:00.000Z");
  assert.equal(GoodTraderLadder.loadLive(storage,Date.parse(now)).length,0);
  GoodTraderLadder.clearLive(storage,"slot-b");
  assert.equal(storage.getItem(GoodTraderLadder.LIVE_KEY),null);
});
