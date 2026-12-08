import test from 'node:test';
import assert from 'node:assert/strict';
import {historicalDays,decodeDay,historyDataset,historyCatalog} from '../worker/history.js';
import {newRound} from '../worker/core.js';
test('original historical prices, volume and New York DST remain exact',async()=>{
  assert.equal(historicalDays.length,120);
  assert.equal(historyCatalog()[0].date,'2026-11-19');
  const day=await historyDataset('2024-02-26');
  assert.deepEqual(day.bars[0],{timestamp:Date.parse('2024-02-26T14:30:00Z'),open:18017.25,high:18038.5,low:18009.75,close:18033,volume:5598});
  const summer=await historyDataset('2024-06-28');assert.equal(summer.bars[0].timestamp,Date.parse('2024-06-28T13:30:00Z'));
  const latest=await historyDataset('2026-11-19');assert.equal(latest.bars[0].open,27663.75);assert.equal(latest.contract,'NQZ26');
  for(const day of historicalDays){const bars=decodeDay(day);assert.equal(bars.length,390);for(let i=0;i<bars.length;i++){assert.ok(bars[i].h>=Math.max(bars[i].o,bars[i].c));assert.ok(bars[i].l<=Math.min(bars[i].o,bars[i].c));if(i)assert.equal(bars[i].m-bars[i-1].m,1);}}
  assert.equal(await historyDataset('1900-01-01'),null);
});
test('contest bars come from the original historical day with no invented prices',async()=>{
  const r=await newRound('test-history-secret',Date.now());assert.equal(r.market.type,'historical');
  const original=historicalDays.find(d=>d.td===r.market.tradingDate);
  assert.deepEqual(r.bars,decodeDay(original).slice(0,120));assert.equal(r.market.contract,original.contract);
});
