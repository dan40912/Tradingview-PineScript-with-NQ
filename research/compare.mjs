import "../public/replay/sim.js";
import "../public/replay/stats.js";
import "../public/replay/scenarios.js";
import "../public/replay/timeframe.js";
import "../public/replay/contracts.js";
import { decide } from "../server/decide.mjs";
import { mkdir, writeFile } from "node:fs/promises";
import { pathToFileURL } from "node:url";

export async function compareScenario(id, aiRunner) {
  if (typeof aiRunner !== "function") throw Error("比較工具需要明確提供測試 runner。");
  const bars=GoodTraderSyntheticBars(id);
  const dataset=await GoodTraderContracts.dataset({id:"synthetic-"+id+"-v1",bars,instrument:"MNQ",source:{type:"synthetic",version:1}});
  const groups=[];
  for (const mode of ["teach","ai"]) {
    const sim=ExamSim.create({inst:"MNQ",maxLoss:100,comm:{NQ:2.25,MNQ:0.75}});
    const decisions=[];
    sim.tick(bars[0].o,bars[0].m,true);
    for (let cursor=1;cursor<bars.length;cursor++) {
      for (const point of ExamSim.barPath(bars[cursor-1],30).slice(1)) sim.tick(point.p,bars[cursor-1].m+point.f*0.999,false);
      sim.tick(bars[cursor].o,bars[cursor].m,true);
      if (sim.S.locked || sim.S.pos.qty || sim.S.orders.length) continue;
      if(mode==="ai" && (sim.S.closed.length>=2 || sim.S.closed.some(t=>t.pnl-t.comm<0))) continue;
      const remainingRisk=Math.max(0,100+Math.min(0,sim.dayPnl()));
      let side=0;
      let tp=10,sl=10;
      if (mode==="teach" && cursor>=2) {
        const prior=bars.slice(cursor-2,cursor);
        side=prior.every(b=>b.c>b.o)?1:prior.every(b=>b.c<b.o)?-1:0;
      } else if (mode==="ai" && bars[cursor].m%5===0) {
        const completed=GoodTraderTimeframe.completedFiveMinuteBars(bars,cursor);
        if (completed.length<2) continue;
        const relative=bar=>Object.fromEntries(["o","h","l","c"].map(key=>[key,bar[key]-bars[0].o]));
        const result=await decide({instrument:"MNQ",price:bars[cursor].o-bars[0].o,intervalMinutes:5,completedBars:completed.slice(-30).map(relative),remainingRisk,stopPoints:10,confirmationBars:2},aiRunner);
        result.meta.provider="injected-test-runner";
        decisions.push({cursor,...result});
        side=result.decision.action==="long"?1:result.decision.action==="short"?-1:0;
        if(side){tp=result.decision.tpPoints;sl=result.decision.slPoints;}
      }
      if (side && remainingRisk>=sl*2+1.5) sim.place(side,"MKT",1,null,tp,sl);
    }
    for (const point of ExamSim.barPath(bars.at(-1),30).slice(1)) sim.tick(point.p,bars.at(-1).m+point.f*0.999,false);
    sim.flatten("練習結算");sim.cancelAll();
    groups.push({mode,statistics:GoodTraderStats.summarize(sim.S.closed),closed:sim.S.closed,decisions});
  }
  return {scenario:id,dataset,settings:{instrument:"MNQ",quantity:1,tp:10,sl:10,dailyLimit:100,commissionPerSide:0.75,pathSteps:30},groups};
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const mock=process.argv.includes("--mock");
  if (!mock) {
    console.log("本工具目前只執行合成情境 mock 流程：node research/compare.mjs --mock。正式研究須另登記資料與執行預算。");
  } else {
    const runner=async()=>({raw:{action:"wait",confidence:50,reason:"mock 流程驗證，不代表模型判斷。"},model:"mock"});
    const results=[];
    for (const id of Object.keys(GoodTraderScenarios)) results.push(await compareScenario(id,runner));
    const report={version:1,kind:"synthetic-mock-functional-check",marketPerformance:false,preregistration:"research/README.md",results};
    await mkdir(".private/research",{recursive:true});
    const file=".private/research/compare-"+Date.now()+".json";
    await writeFile(file,JSON.stringify(report,null,2),{flag:"wx"});
    for (const result of results) for (const group of result.groups) console.log(JSON.stringify({scenario:result.scenario,mode:group.mode,...group.statistics,judgments:group.decisions.length}));
    console.log("功能驗證；不是市場勝率。結果："+file);
  }
}
