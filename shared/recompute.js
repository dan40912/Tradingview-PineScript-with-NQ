import {createEngine,completeBar,order} from '../contest/server/engine.mjs';
import {traderStep} from '../contest/server/traders.mjs';
export function recompute(record){
  if(!record||!Array.isArray(record.bars)||record.bars.length!==120||!record.entries||record.rules?.aiVersion!=='ai-traders-v1'||record.rules?.simVersion!=='good-trader-sim-v1')throw Error('場次版本或格式無效');
  const results=[];
  for(const [id,e]of Object.entries(record.entries)){
    if(!Number.isInteger(e.joinedBar)||e.joinedBar<0||e.joinedBar>=record.bars.length||!Array.isArray(e.commands))throw Error('帳戶格式無效');
    const sim=createEngine(e.instrument),first=record.bars[e.joinedBar];sim.tick(first.o,first.m,true);
    for(let i=e.joinedBar;i<record.bars.length;i++){
      if(i>e.joinedBar){const bar=record.bars[i];sim.tick(bar.o,bar.m,true);traderStep(e.lane,sim,record.bars.slice(0,i),bar.m);}
      for(const c of e.commands.filter(c=>c.bar===i&&c.result.ok)){
        if(c.type==='order.place')order(sim,c);
        else if(c.type==='order.cancel')sim.cancelAll();
        else if(c.type==='position.flatten'){sim.cancelAll();sim.flatten('手動平倉');}
      }
      completeBar(sim,record.bars[i]);
    }
    sim.cancelAll();sim.flatten('場次結束');
    const net=sim.dayPnl();results.push({id,net,reported:e.net,pass:Math.abs(net-e.net)<1e-8&&JSON.stringify(sim.S.fills)===JSON.stringify(e.fills)});
  }
  return results;
}
