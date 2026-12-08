import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { Miniflare, convertV4MiniflareOptions } from 'miniflare';
import { initialState, newRound, RULES } from '../worker/core.js';
test('D1 Worker: concurrent users, privacy, authorization, duplicate orders, shared ranking and archive',async()=>{
  const mf=new Miniflare(convertV4MiniflareOptions({workers:[{name:'contest',modules:true,scriptPath:'dist/server/index.js',compatibilityDate:'2026-05-15',d1Databases:['DB'],bindings:{MARKET_SEED_SECRET:'runtime-test-only-32-character-secret'}}]}));
  try{
    const db=await mf.getD1Database('DB');
    for(const sql of(await readFile('drizzle/0000_sad_living_tribunal.sql','utf8')).split('--> statement-breakpoint'))await db.prepare(sql).run();
    const state=initialState();state.round=await newRound('test-secret',Date.now());state.round.startsAt=Date.now()+60000;
    await db.prepare('INSERT INTO contest_state VALUES(1,0,?)').bind(JSON.stringify(state)).run();
    const call=async(user,input)=>{
      const res=await mf.dispatchFetch('http://localhost'+(input?'/api/command':'/api/state'),{...(input?{method:'POST',body:JSON.stringify(input)}:{}),headers:{Origin:'http://localhost','Content-Type':'application/json',...(user?{'oai-authenticated-user-id':user}:{})}});
      return{status:res.status,data:await res.json()};
    };
    const catalog=await (await mf.dispatchFetch('http://localhost/api/history/catalog')).json();assert.equal(catalog.length,120);
    const historical=await (await mf.dispatchFetch('http://localhost/api/history/day?date=2026-11-19')).json();assert.equal(historical.bars[0].open,27663.75);assert.equal(historical.bars.length,390);assert.equal(historical.source.type,'historical');
    assert.equal((await call(null,{type:'nickname',nickname:'Anonymous'})).status,401);
    const names=await Promise.all(Array.from({length:10},(_,i)=>call('user-'+i,{type:'nickname',nickname:'Player'+i})));
    assert.ok(names.every(r=>r.status===200),JSON.stringify(names.filter(r=>r.status!==200)));
    assert.equal((await call('user-1',{type:'nickname',nickname:'PLAYER0'})).status,400);
    const a=await call('user-0',{type:'account.join',lane:'exam'}),id=a.data.result.accountId;
    await call('user-0',{type:'round.join',accountId:id,roundId:a.data.round.id,instrument:'MNQ'});
    const coach=await call('user-0',{type:'account.join',lane:'teach'}),coachId=coach.data.result.accountId;
    await call('user-0',{type:'round.join',accountId:coachId,roundId:coach.data.round.id,instrument:'MNQ'});
    let stored=JSON.parse((await db.prepare('SELECT data FROM contest_state').first()).data);
    const queuedRound=stored.round.id;delete stored.round.market;for(const e of Object.values(stored.round.entries))e.sim.last=20000;
    await db.prepare('UPDATE contest_state SET data=?').bind(JSON.stringify(stored)).run();
    const upgraded=await call('user-0');assert.equal(upgraded.data.round.id,queuedRound);assert.equal(upgraded.data.round.market.type,'historical');assert.equal(upgraded.data.accounts.find(a=>a.id===id).dayPnl,0);assert.ok(upgraded.data.accounts.find(a=>a.id===coachId));
    stored=JSON.parse((await db.prepare('SELECT data FROM contest_state').first()).data);stored.round.startsAt=Date.now()-100;
    await db.prepare('UPDATE contest_state SET data=?').bind(JSON.stringify(stored)).run();
    const input={type:'order.place',accountId:id,clientOrderId:'one-order',side:1,orderType:'MKT',qty:1,tpPoints:10,slPoints:10};
    assert.equal((await call('user-1',input)).status,400);
    assert.equal((await call('user-0',{...input,accountId:coachId})).status,400);
    const placed=await call('user-0',input);assert.equal(placed.status,200);
    const dupe=await call('user-0',input);assert.equal(dupe.data.result.duplicate,true);assert.equal(dupe.data.accounts.find(a=>a.id===id).fills.length,1);
    const fifty=await Promise.all(Array.from({length:50},()=>call(null)));
    assert.ok(fifty.every(r=>r.status===200));assert.ok(fifty.every(r=>JSON.stringify(r.data.leaderboard)===JSON.stringify(fifty[0].data.leaderboard)));
    assert.ok(fifty.every(r=>r.data.accounts.length===0));assert.ok(!JSON.stringify(fifty[0].data).includes('user-0'));
    assert.equal(fifty[0].data.round.bars.length,0);assert.ok(!JSON.stringify(fifty[0].data).includes('marketHash'));
    stored=JSON.parse((await db.prepare('SELECT data FROM contest_state').first()).data);const roundId=stored.round.id;stored.round.startsAt=Date.now()-RULES.bars*RULES.intervalMs-1000;
    await db.prepare('UPDATE contest_state SET data=?').bind(JSON.stringify(stored)).run();
    const finished=await call('user-0');assert.equal(finished.data.round.status,'finished');assert.equal(finished.data.accounts.find(a=>a.id===id).position.qty,0);
    const archive=await mf.dispatchFetch('http://localhost/api/rounds/'+roundId+'/replay');assert.equal(archive.status,200);const audit=await archive.json();assert.equal(audit.bars.length,120);assert.ok(audit.entries[coachId].decisions.length>0);
    console.log('PASS: 50 concurrent readers; shared D1 ranking; immutable replay; no future bars or private identity');
  }finally{await mf.dispose();}
});
