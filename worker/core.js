import '../public/replay/sim.js';
import {historicalDays,decodeDay,priceLevels} from './history.js';
import '../public/replay/ai-traders.js';
import '../public/replay/ai-risk.js';
import { createEngine, completeBar, order } from '../contest/server/engine.mjs';
import { traderStep } from '../contest/server/traders.mjs';
import { LANES, cleanPlayer, accountLabel, compareAccounts } from '../shared/contest-rules.js';
export { LANES };
export const RULES={startBalance:50000,dailyLoss:3000,bars:120,intervalMs:2000,lateJoinBars:10,schedule:['21:00','22:00'],timeZone:'Asia/Taipei',simVersion:'good-trader-sim-v1',aiVersion:'ai-traders-v1'};
export const initialState=()=>({version:1,users:{},accounts:{},round:null});
export function nextStart(now){
  const local=new Date(now+8*3600000).toISOString().slice(0,10);
  const options=[0,1].flatMap(day=>RULES.schedule.map(time=>Date.parse(new Date(Date.parse(local+'T00:00:00Z')+day*86400000).toISOString().slice(0,10)+'T'+time+':00+08:00')));
  return Math.min(...options.filter(t=>t>now));
}
export async function newRound(secret,now){
  const id=crypto.randomUUID();
  const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  const bytes=new Uint8Array(await crypto.subtle.sign('HMAC',key,new TextEncoder().encode(id)));
  const index=new DataView(bytes.buffer).getUint32(0,true)%historicalDays.length;
  const day=historicalDays[index];
  const bars=decodeDay(day).slice(day.bars.findIndex(b=>b[0]>=570)).slice(0,RULES.bars);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(bars))))).map(b=>b.toString(16).padStart(2,'0')).join('');
  return{id,levels:priceLevels(day),startsAt:nextStart(now),status:'scheduled',bar:0,bars,marketHash:hash,market:{type:'historical',version:'original-nq-rth-v1',tradingDate:day.td,contract:day.contract,source:day.src,underlyingSymbol:'NQ'},entries:{}};
}
function restore(entry){const sim=createEngine(entry.instrument);Object.assign(sim.S,entry.sim);entry.sim=sim.S;return sim;}
export function advance(state,now){
  const r=state.round;if(!r||now<r.startsAt||r.status==='finished')return false;
  const target=Math.min(RULES.bars,Math.floor((now-r.startsAt)/RULES.intervalMs));
  let changed=r.status!=='live';r.status='live';
  const engines=new Map(Object.entries(r.entries).map(([id,e])=>[id,restore(e)]));
  while(r.bar<target){
    for(const sim of engines.values())completeBar(sim,r.bars[r.bar]);
    r.bar++;changed=true;
    for(const [id,sim]of engines){
      const e=r.entries[id],a=state.accounts[id];
      if(r.bar===RULES.bars){sim.cancelAll();sim.flatten('場次結束');}
      else{
        const current=r.bars[r.bar];sim.tick(current.o,current.m,true);
        const d=traderStep(a.lane,sim,r.bars.slice(0,r.bar),current.m);
        if(d)e.decisions.push({id:crypto.randomUUID(),bar:r.bar,...d});
      }
      if(sim.S.locked&&!a.blownAt){a.blownAt=now;a.blownReason=sim.S.lockReason;}
      if(r.bar===RULES.bars&&!e.settled){a.profit+=sim.dayPnl();a.tradingDays++;e.settled=true;}
    }
  }
  if(r.bar===RULES.bars)r.status='finished';
  return changed;
}
function requireUser(state,id){if(!id)throw Error('請先使用 ChatGPT 登入');return state.users[id]||=( {nickname:null,rate:[]} );}
export function mutate(state,id,input,now){
  const user=requireUser(state,id);
  user.rate=user.rate.filter(t=>now-t<60000);if(user.rate.length>=120)throw Error('操作太頻繁，請稍後');user.rate.push(now);
  if(input.type==='nickname'){
    const name=cleanPlayer(input.nickname);if(!name)throw Error('名字需要 1～16 字，不能含 <> 或控制字元');
    const key=name.toLocaleLowerCase('en-US');
    if(Object.entries(state.users).some(([other,u])=>other!==id&&u.nickname?.toLocaleLowerCase('en-US')===key))throw Error('名字已被使用');
    user.nickname=name;return {nickname:name};
  }
  if(!user.nickname)throw Error('請先登記名字');
  if(input.type==='account.join'){
    if(!Object.hasOwn(LANES,input.lane))throw Error('模式無效');
    let a=Object.values(state.accounts).find(a=>a.userId===id&&a.lane===input.lane&&!a.blownAt);
    if(!a){a={id:crypto.randomUUID(),userId:id,lane:input.lane,profit:0,tradingDays:0,createdAt:now,blownAt:null};state.accounts[a.id]=a;}
    return {accountId:a.id};
  }
  const a=state.accounts[input.accountId];
  if(!a||a.userId!==id||a.blownAt)throw Error('帳戶不可操作');
  const r=state.round;
  if(input.type==='round.join'){
    if(input.roundId!==r?.id||r.status==='finished'||r.bar>=RULES.lateJoinBars)throw Error('報名已截止');
    if(!['NQ','MNQ'].includes(input.instrument))throw Error('商品無效');
    if(!r.entries[a.id]){
      const sim=createEngine(input.instrument);sim.tick(r.bars[r.bar].o,r.bars[r.bar].m,true);
      r.entries[a.id]={instrument:input.instrument,joinedBar:r.bar,sim:sim.S,decisions:[],commands:[],settled:false};
    }
    return{accountId:a.id};
  }
  const e=r?.entries[a.id];
  if(!e||r.status!=='live')throw Error('帳戶未參賽或場次未開');
  if(a.lane!=='exam')throw Error('這個帳戶由教練／AI 操作');
  if(typeof input.clientOrderId!=='string'||!/^[a-zA-Z0-9-]{1,80}$/.test(input.clientOrderId))throw Error('委託識別碼無效');
  const duplicate=e.commands.find(c=>c.clientOrderId===input.clientOrderId);if(duplicate)return{...duplicate.result,duplicate:true};
  const sim=restore(e);let result;
  try{
    if(input.type==='order.place')order(sim,input);
    else if(input.type==='order.cancel')sim.cancelAll();
    else if(input.type==='position.flatten'){sim.cancelAll();sim.flatten('手動平倉');}
    else throw Error('未知操作');
    result={ok:true};
  }catch(error){result={ok:false,error:error.message};}
  e.commands.push({...input,bar:r.bar,receivedAt:now,result});
  if(sim.S.locked&&!a.blownAt){a.blownAt=now;a.blownReason=sim.S.lockReason;}
  return result;
}
export function board(state){
  return Object.values(state.accounts).filter(a=>!a.blownAt).map(a=>{
    const entry=state.round?.entries[a.id];
    const live=entry&&!entry.settled?restore(entry).dayPnl():0;
    return{id:a.id,lane:a.lane,label:accountLabel({player:state.users[a.userId].nickname,lane:a.lane}),profit:Math.round((a.profit+live)*100)/100,tradingDays:a.tradingDays+(entry&&!entry.settled?1:0),createdAt:a.createdAt};
  }).sort(compareAccounts).map((a,i)=>({...a,rank:i+1}));
}
export function view(state,id){
  const r=state.round,user=state.users[id];
  const masked=r?.market?.type==='historical'&&r.status!=='finished';
  const shift=masked?r.bars[0].m-Date.UTC(2000,0,3,14,30)/60000:0;
  const completed=r?.bars.slice(0,r.bar).map(bar=>({...bar,m:bar.m-shift}));
  return{serverTime:Date.now(),rules:RULES,lanes:LANES,me:id?{nickname:user?.nickname||null}:null,leaderboard:board(state),round:r?{id:r.id,status:r.status,startsAt:r.startsAt,market:masked?{type:'historical'}:r.market||{type:'synthetic'},levels:r.levels,bar:r.bar,total:RULES.bars,bars:completed,open:r.status==='live'?r.bars[r.bar].o:null}:null,accounts:id?Object.values(state.accounts).filter(a=>a.userId===id).map(a=>{
    const e=r?.entries[a.id];
    return{id:a.id,lane:a.lane,blownAt:a.blownAt,profit:a.profit,tradingDays:a.tradingDays,...(e?{instrument:e.instrument,position:{...e.sim.pos,t:Number.isFinite(e.sim.pos.t)?e.sim.pos.t-shift:e.sim.pos.t},orders:e.sim.orders.map(order=>({...order,t:Number.isFinite(order.t)?order.t-shift:order.t})),fills:e.sim.fills.map(fill=>({...fill,t:fill.t-shift})),dayPnl:restore(e).dayPnl(),decisions:e.decisions}:{} )};
  }):[]};
}
export function replay(state){
  const r=state.round;if(!r||r.status!=='finished')throw Error('場次尚未結束');
  return{id:r.id,marketHash:r.marketHash,market:r.market||{type:'synthetic'},bars:r.bars,rules:RULES,entries:Object.fromEntries(Object.entries(r.entries).map(([id,e])=>[id,{lane:state.accounts[id].lane,instrument:e.instrument,joinedBar:e.joinedBar,commands:e.commands,decisions:e.decisions,fills:e.sim.fills,net:e.sim.realized-e.sim.commPaid}]))};
}
