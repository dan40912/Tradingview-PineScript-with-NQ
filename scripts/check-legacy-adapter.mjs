import { createRequire } from "node:module";
import path from "node:path";
import assert from "node:assert/strict";
import "../public/replay/sim.js";
const engine=globalThis.ExamSim;
const original=path.resolve(process.argv[2] || "C:/Users/dan40/Documents/GitHub/GOOD-TRADER-handoff/paper_trading/good_trader");
const requireOriginal=createRequire(path.join(original,"coach_selftest.js"));
const {runCoach,days}=requireOriginal("./coach_selftest.js");
const requireHere=createRequire(import.meta.url);
globalThis.ExamSim=engine;
globalThis.ValueCoach=requireHere("../research/vendor/value-coach.cjs");
globalThis.RRCoach=requireHere("../research/vendor/rr-coach.cjs");
globalThis.AutoCoach=requireHere("../research/vendor/auto-coach.cjs");
await import("../public/replay/legacy-adapter.js");
const clock=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
const fields=t=>[t.inst,t.side,t.qty,t.t,t.entry,t.sl,t.tp,t.result?.exit,t.result?.net];
for(const key of ["i2","hf","rr"]) {
  let matched=0,eligible=0;
  for(const day of days) {
    const context={sameContract:day.sameContract,contract:"fixture-contract",previousContract:"fixture-contract",...day.lv,atr:day.atr,atrLookback:10};
    if(!GoodTraderLegacy.available(context)[key]) continue;
    eligible++;
    const noon=Date.parse(day.td+"T12:00:00Z");
    const parts=Object.fromEntries(clock.formatToParts(new Date(noon)).map(p=>[p.type,p.value]));
    const midnight=noon/60000-Number(parts.hour)*60-Number(parts.minute);
    const bars=engine.decode(day).filter(b=>b.m>=0 && b.m<1440).map(b=>({...b,m:midnight+b.m}));
    const sim=engine.create({inst:"NQ",maxLoss:3000,comm:{NQ:2.25,MNQ:0.75}});
    const coach=GoodTraderLegacy.create({key,sim,bars,instrument:"NQ",context,dailyLimit:3000});
    let index=bars.findIndex(b=>b.m-midnight>=570);
    sim.tick(bars[index-1].c,bars[index-1].m+.999,true);
    for(;index<bars.length && bars[index].m-midnight<=AutoCoach.RULES[key].exitMinute+1;index++) {
      const b=bars[index];sim.tick(b.o,b.m,true);coach.open(index);
      for(const point of engine.barPath(b,30).slice(1)){sim.tick(point.p,b.m+point.f*.999,false);coach.sync();}
      coach.close(index);
    }
    const mine=coach.state.trades.concat(coach.state.trade && !coach.state.trade.result?[coach.state.trade]:[]);
    const refState=runCoach(day,key);
    const expected=refState.trades.concat(refState.trade && !refState.trade.result?[refState.trade]:[]);
    assert.deepEqual(mine.map(fields),expected.map(fields),key+" "+day.td+" adapter mismatch");
    for(let i=0;i<mine.length;i++) if(mine[i].result && expected[i].result) assert.ok(Math.abs(mine[i].result.t-expected[i].result.t)<1e-7,"exit minute mismatch");
    matched+=mine.length;
  }
  console.log(key+": "+matched+" trades matched across "+eligible+" eligible sample days");
}
