import { initialState, newRound, advance, mutate, view, replay } from './core.js';
import {choosePracticeDay,historyDataset} from './history.js';
import { assets } from './assets.generated.js';
const headers={'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers});
const fields={nickname:['type','nickname'],'account.join':['type','lane'],'round.join':['type','accountId','roundId','instrument'],'order.place':['type','accountId','clientOrderId','side','orderType','qty','price','tpPoints','slPoints'],'order.cancel':['type','accountId','clientOrderId'],'position.flatten':['type','accountId','clientOrderId']};
export async function processState(db,env,id,input,now=Date.now()){
  await db.prepare('INSERT OR IGNORE INTO contest_state(id,revision,data) VALUES(1,0,?)').bind(JSON.stringify(initialState())).run();
  for(let attempt=0;attempt<64;attempt++){
    const row=await db.prepare('SELECT revision,data FROM contest_state WHERE id=1').first();
    const state=JSON.parse(row.data);let changed=false,archive=null;
    if(state.round&&!state.round.market&&state.round.status==='scheduled'&&Object.values(state.round.entries).every(e=>!e.sim.fills.length&&!e.sim.pos.qty&&!e.sim.orders.length)){const old=state.round;state.round=await newRound(env.MARKET_SEED_SECRET,now);state.round.id=old.id;state.round.startsAt=old.startsAt;state.round.entries=old.entries;for(const entry of Object.values(state.round.entries)){entry.sim.last=state.round.bars[0].o;entry.sim.t=state.round.bars[0].m;}changed=true;}
    if(!state.round){state.round=await newRound(env.MARKET_SEED_SECRET,now);changed=true;}
    else if(state.round.status==='finished'){
      state.lastRoundId=state.round.id;state.round=await newRound(env.MARKET_SEED_SECRET,now);changed=true;
    }
    if(advance(state,now)){changed=true;if(state.round.status==='finished')archive=replay(state);}
    let result,error;
    if(input){try{result=mutate(state,id,input,now);}catch(e){error=e.message;}changed=true;}
    if(!changed)return {state,result,error};
    state.writeToken=crypto.randomUUID();
    const data=JSON.stringify(state);
    if(new TextEncoder().encode(data).length>1800000)throw Error('本賽季資料容量已達上限，暫停新增交易');
    const statements=[db.prepare('UPDATE contest_state SET revision=revision+1,data=? WHERE id=1 AND revision=?').bind(data,row.revision)];
    if(archive)statements.push(db.prepare("INSERT OR IGNORE INTO round_archives(id,data) SELECT ?,? WHERE EXISTS(SELECT 1 FROM contest_state WHERE id=1 AND json_extract(data,'$.writeToken')=?)").bind(archive.id,JSON.stringify(archive),state.writeToken));
    const results=await db.batch(statements);
    if(results[0].meta.changes===1)return {state,result,error};
    await new Promise(resolve=>setTimeout(resolve,5+Math.random()*35));
  }
  throw Error('多人操作忙碌中，請重試');
}
export default {async fetch(request,env){
  const url=new URL(request.url);
  try{
    if(url.pathname.startsWith('/api/')){
      if(!env.DB||!env.MARKET_SEED_SECRET)return json({error:'服務尚未設定完成'},503);
      const db=env.DB.withSession?env.DB.withSession('first-primary'):env.DB;
      const id=request.headers.get('oai-authenticated-user-id');
      if(url.pathname==='/api/history/practice'&&request.method==='GET'){
        const scenario=url.searchParams.get('scenario'),requestedStart=url.searchParams.get('start');
        const start=['default','early','open'].includes(requestedStart)?requestedStart:'default';
        const exclusions=(url.searchParams.get('exclude')||'').slice(0,1320).split(',');
        const date=choosePracticeDay(scenario,exclusions);
        return json(await historyDataset(date,start));
      }
      if(url.pathname==='/api/health'){await db.prepare('SELECT 1').first();return json({ok:true,storage:'D1',refreshMs:1000});}
      if(request.method==='POST'){
        if(request.headers.get('Origin')!==url.origin||request.headers.get('Content-Type')?.split(';')[0]!=='application/json')return json({error:'請從本站送出 JSON 操作'},403);
        if(!id)return json({error:'請先登入'},401);
        if(url.pathname!=='/api/command')return json({error:'API 不存在'},404);
        if(Number(request.headers.get('Content-Length')||0)>8192)return json({error:'請求過大'},413);
        const text=await request.text();if(text.length>8192)return json({error:'請求過大'},413);
        const input=JSON.parse(text);
        if(!input||!fields[input.type]||Object.keys(input).some(k=>!fields[input.type].includes(k)))return json({error:'操作格式無效'},400);
        const result=await processState(db,env,id,input);
        return result.error?json({error:result.error},400):result.result?.ok===false?json({error:result.result.error},400):json({result:result.result,...view(result.state,id)});
      }
      if(request.method!=='GET')return json({error:'方法不支援'},405);
      const archive=url.pathname.match(/^\/api\/rounds\/([a-f0-9-]{36})\/replay$/i);
      if(archive){
        const row=await db.prepare('SELECT data FROM round_archives WHERE id=?').bind(archive[1]).first();
        return row?json(JSON.parse(row.data)):json({error:'場次尚未結束或不存在'},404);
      }
      const decisions=url.pathname.match(/^\/api\/accounts\/([a-f0-9-]{36})\/decisions$/i);
      if(decisions){
        const roundId=url.searchParams.get('round');
        if(roundId){const saved=await db.prepare('SELECT data FROM round_archives WHERE id=?').bind(roundId).first();if(saved){const entry=JSON.parse(saved.data).entries[decisions[1]];return entry?json(entry.decisions):json({error:'帳戶不存在'},404);}}
        const {state}=await processState(db,env,id,null),account=state.accounts[decisions[1]],entry=state.round.entries[decisions[1]];
        if(!entry||roundId&&state.round.id!==roundId)return json({error:'找不到場次紀錄'},404);
        if(state.round.status!=='finished'&&account?.userId!==id)return json({error:'比賽進行中只有帳戶擁有者可看'},403);
        return json(entry.decisions);
      }
      if(url.pathname==='/api/state'){
        const result=await processState(db,env,id,null);
        return json({...view(result.state,id),lastRoundId:result.state.lastRoundId||null});
      }
      return json({error:'API 不存在'},404);
    }
    if(!['GET','HEAD'].includes(request.method))return new Response('Method not allowed',{status:405});
    let name=decodeURIComponent(url.pathname);if(name.endsWith('/'))name+='index.html';
    const asset=assets[name];
    if(!asset)return new Response('找不到頁面',{status:404});
    const bytes=Uint8Array.from(atob(asset.data),c=>c.charCodeAt(0));
    return new Response(request.method==='HEAD'?null:bytes,{headers:{'Content-Type':asset.type,'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'}});
  }catch(error){console.error('Contest request failed',error.name);return json({error:error.message==='多人操作忙碌中，請重試'?error.message:'服務暫時無法處理，請稍後重試'},503);}
}};
