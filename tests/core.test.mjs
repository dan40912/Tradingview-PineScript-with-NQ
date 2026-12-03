import test from "node:test";
import assert from "node:assert/strict";
import { parseMarketCSV } from "../public/data/market-csv.js";
import { decide } from "../server/decide.mjs";
import { runOpenAI } from "../server/openai-api.mjs";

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
