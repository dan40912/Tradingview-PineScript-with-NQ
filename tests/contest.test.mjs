import test from 'node:test';
import assert from 'node:assert/strict';
import {initialState,newRound,mutate,advance,view,replay,board,RULES} from '../worker/core.js';
import {traderStep} from '../contest/server/traders.mjs';
import {createEngine,completeBar} from '../contest/server/engine.mjs';
import {recompute} from '../shared/recompute.js';
const secret='unit-test-only-not-a-production-secret';
async function setup(lanes=['exam']){
  const state=initialState();state.round=await newRound(secret,Date.parse('2026-12-08T12:00:00Z'));state.round.startsAt=10000;
  mutate(state,'alice',{type:'nickname',nickname:'Alice'},1);
  const ids=lanes.map(lane=>{const{accountId}=mutate(state,'alice',{type:'account.join',lane},2);mutate(state,'alice',{type:'round.join',accountId,roundId:state.round.id,instrument:'MNQ'},3);return accountId;});
  advance(state,10000);return{state,ids};
}
test('unique names, six lanes, ownership, manual-order ban and no private identity leakage',async()=>{
  const {state,ids}=await setup(['exam','teach','ai-trend']);
  assert.throws(()=>mutate(state,'bob',{type:'nickname',nickname:'ALICE'},4),/已被使用/);
  assert.throws(()=>mutate(state,'bob',{type:'nickname',nickname:'<bad>'},4),/名字/);
  mutate(state,'bob',{type:'nickname',nickname:'Bob'},5);
  assert.throws(()=>mutate(state,'bob',{type:'position.flatten',accountId:ids[0],clientOrderId:'x'},6),/不可操作/);
  for(const accountId of ids.slice(1))assert.throws(()=>mutate(state,'alice',{type:'position.flatten',accountId,clientOrderId:'x'},6),/教練/);
  const publicView=view(state,null);assert.equal(publicView.accounts.length,0);assert.equal(publicView.me,null);assert.equal(JSON.stringify(publicView).includes('userId'),false);assert.equal(publicView.round.bars.length,0);assert.equal(Object.keys(publicView.lanes).length,6);
});
test('orders are idempotent, validated, use the shared simulator and survive serialization',async()=>{
  const{state,ids:[id]}=await setup();
  const message={type:'order.place',accountId:id,clientOrderId:'unique-order',side:1,orderType:'MKT',qty:1,tpPoints:10,slPoints:10};
  const direct=createEngine('MNQ');const bar=state.round.bars[0];direct.tick(bar.o,bar.m,true);direct.place(1,'MKT',1,0,10,10);
  assert.equal(mutate(state,'alice',message,10001).ok,true);
  assert.equal(mutate(state,'alice',message,10002).duplicate,true);
  assert.equal(state.round.entries[id].sim.fills.length,1);
  completeBar(direct,bar);advance(state,12000);
  assert.deepEqual(state.round.entries[id].sim.fills,direct.S.fills);
  const restored=JSON.parse(JSON.stringify(state));advance(state,18000);advance(restored,18000);assert.deepEqual(restored,state);
});
test('offline catch-up matches continuous progression including AI, decisions and end flatten',async()=>{
  const{state}=await setup(['teach','ai-auto','ai-trend','ai-reversion','ai-breakout']);
  const batch=JSON.parse(JSON.stringify(state));
  for(let i=1;i<=RULES.bars;i++)advance(state,10000+i*RULES.intervalMs);
  advance(batch,10000+RULES.bars*RULES.intervalMs);
  const clean=s=>JSON.parse(JSON.stringify(s).replace(/"id":"[a-f0-9-]{36}","bar"/g,'"id":"decision","bar"'));
  assert.deepEqual(clean(batch),clean(state));
  for(const e of Object.values(state.round.entries)){assert.equal(e.sim.pos.qty,0);assert.equal(e.settled,true);assert.ok(e.decisions.length>0);}
  assert.equal(replay(state).marketHash.length,64);
  assert.ok(recompute(replay(state)).every(r=>r.pass));
  assert.equal(board(state).length,5);
});
test('future data does not change AI or teaching decisions',async()=>{
  const{state}=await setup();const bars=state.round.bars;
  for(const lane of ['teach','ai-auto','ai-trend','ai-reversion','ai-breakout']){
    const a=createEngine('MNQ'),b=createEngine('MNQ');a.tick(bars[20].o,590,true);b.tick(bars[20].o,590,true);
    const altered=bars.map((bar,i)=>i>=20?{...bar,o:1,h:1,l:1,c:1}:bar);
    assert.deepEqual(traderStep(lane,a,bars.slice(0,20),590),traderStep(lane,b,altered.slice(0,20),590));
  }
});
test('daily loss blows only the affected lane, and a fresh account starts at zero',async()=>{
  const{state,ids}=await setup(['exam','teach']);const[id]=ids;
  const entry=state.round.entries[id];entry.sim.realized=-3001;advance(state,12000);
  assert.ok(state.accounts[id].blownAt);assert.equal(board(state).some(a=>a.id===id),false);assert.equal(board(state).some(a=>a.id===ids[1]),true);
  const fresh=mutate(state,'alice',{type:'account.join',lane:'exam'},12001).accountId;
  assert.notEqual(fresh,id);assert.equal(state.accounts[fresh].profit,0);assert.equal(state.accounts[fresh].tradingDays,0);
});
test('each round has a separate daily loss allowance while total profit carries over',async()=>{
  const{state,ids:[id]}=await setup();
  for(let n=0;n<2;n++){
    if(n){state.round=await newRound(secret,20000);state.round.startsAt=10000;mutate(state,'alice',{type:'round.join',accountId:id,roundId:state.round.id,instrument:'MNQ'},3);}
    state.round.entries[id].sim.realized=-2000;
    advance(state,10000+RULES.bars*RULES.intervalMs);
    assert.equal(state.accounts[id].blownAt,null);
  }
  assert.equal(state.accounts[id].profit,-4000);assert.equal(state.accounts[id].tradingDays,2);
});
