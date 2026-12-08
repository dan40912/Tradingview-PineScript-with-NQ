import test from 'node:test';
import assert from 'node:assert/strict';
import {historicalDays,decodeDay,historyDataset,choosePracticeDay} from '../worker/history.js';
import {newRound,view,initialState} from '../worker/core.js';
test('original historical prices, volume and New York DST remain exact',async()=>{
  assert.equal(historicalDays.length,120);
  const picked=[];for(let i=0;i<5;i++)picked.push(choosePracticeDay('history',picked));assert.equal(new Set(picked).size,5);
  const day=await historyDataset('2024-02-26');
  assert.deepEqual(day.bars[0],{timestamp:Date.parse('2024-02-26T14:30:00Z'),open:18017.25,high:18038.5,low:18009.75,close:18033,volume:5598});
  const summer=await historyDataset('2024-06-28');assert.equal(summer.bars[0].timestamp,Date.parse('2024-06-28T13:30:00Z'));
  const latest=await historyDataset('2026-11-19');assert.equal(latest.bars[0].open,27663.75);assert.equal(latest.contract,'NQZ26');
  for(const day of historicalDays){const bars=decodeDay(day);assert.equal(bars.length,540);for(let i=0;i<bars.length;i++){assert.ok(bars[i].h>=Math.max(bars[i].o,bars[i].c));assert.ok(bars[i].l<=Math.min(bars[i].o,bars[i].c));if(i)assert.equal(bars[i].m-bars[i-1].m,1);}}
  assert.equal(await historyDataset('1900-01-01'),null);
});
test('contest bars come from the original historical day with no invented prices',async()=>{
  const r=await newRound('test-history-secret',Date.now());assert.equal(r.market.type,'historical');
  const state={...initialState(),round:r};
  assert.equal(view(state,null).round.market.tradingDate,undefined);
  assert.deepEqual(view(state,null).round.bars,[]);
  assert.equal(view(state,null).round.open,null);
  r.status='live';r.bar=3;
  const a=view(state,'visitor-a').round,b=view(state,'visitor-b').round;
  assert.deepEqual(a,b);assert.equal(a.bars.length,3);
  assert.equal(a.bars[0].m,Date.UTC(2000,0,3,14,30)/60000);
  assert.equal(a.market.contract,undefined);
  r.status='finished';
  assert.equal(view(state,null).round.market.tradingDate,r.market.tradingDate);
  const original=historicalDays.find(d=>d.td===r.market.tradingDate);
  assert.deepEqual(r.bars,decodeDay(original).slice(150,270));assert.equal(r.market.contract,original.contract);
});

test('chart only aggregates complete contiguous 5m and 15m candles and preserves volume',async()=>{
  await import('../public/chart/chart.js');
  const {series}=globalThis.GoodTraderChart;
  const real=decodeDay(historicalDays[0]).slice(150,165);
  assert.equal(series(real.slice(0,14),15).length,0);
  assert.equal(series(real.slice(1),5).length,2);
  assert.equal(series(real,15)[0].v,real.reduce((sum,b)=>sum+b.v,0));
  assert.equal(series(real,15)[0].c,real.at(-1).c);
});
