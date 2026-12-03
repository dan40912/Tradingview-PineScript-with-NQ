import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { chromium } from "playwright";
import { readFile, mkdir } from "node:fs/promises";

const server = spawn(process.execPath,["scripts/serve.mjs","--mock-ai"],{
  cwd:process.cwd(),env:{...process.env,PORT:"0"},stdio:["ignore","pipe","inherit"]
});
let browser;
try {
  const ready = await Promise.race([
    once(server.stdout,"data"),
    once(server,"exit").then(()=>{throw Error("Test server exited");}),
    new Promise((_,reject)=>setTimeout(()=>reject(Error("Server startup timeout")),10000).unref())
  ]);
  const origin = String(ready[0]).trim().split(" ").at(-1);
  assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
  browser=await chromium.launch();
  await mkdir("artifacts",{recursive:true});
  for (const width of [1440,390]) {
    const context=await browser.newContext({viewport:{width,height:900}});
    const page=await context.newPage();
    const errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    await page.goto(origin);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    assert.equal(await page.locator(".portrait").count(),9);
    await page.getByRole("link",{name:"建立我的交易計畫"}).click();
    await page.locator("#next").click();
    await page.locator("#next").click();
    await page.locator('[name="conditions"]').fill("等待兩根確認後再進場");
    await page.locator("#next").click();
    await page.locator("#next").click();
    assert.match(await page.locator("#prompt").inputValue(),/風控主管/);
    await page.goto(origin+"/replay/");
    await page.locator("details").first().locator("summary").click();
    const importedRule={version:1,model:"consecutive-candles",name:"來源測試",count:2,tp:10,sl:10,author:"使用者",source:"自建",license:"自用",revision:"r2",instruments:["MNQ"]};
    await page.locator("#importRule").setInputFiles({name:"rule.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(importedRule))});
    await page.locator("#confirmRule").waitFor();
    assert.equal(await page.locator("#rule_author").inputValue(),"Good Trader");
    await page.locator("#confirmRule").click();
    assert.equal(await page.locator("#rule_author").inputValue(),"使用者");
    assert.equal(await page.locator("#visibleBars tr").count(),0);
    await page.locator("#buy").click();
    await page.locator("#advance").click();
    assert.equal(await page.locator("#visibleBars tr").count(),1);
    const before=await page.locator("#state").innerText();
    await page.reload();
    assert.equal(await page.locator("#state").innerText(),before);
    await page.locator("#finish").click();
    assert.equal(await page.locator("#assessment li").count(),4);
    await page.getByRole("button",{name:"回看進場"}).first().click();
    assert.match(await page.locator("#review").innerText(),/結算後回看/);
    await page.locator("#reflection").fill("先確認失效點");
    await page.locator("#planFromReview").click();
    assert.equal(await page.locator('[name="improvement"]').inputValue(),"先確認失效點");
    await page.goto(origin+"/replay/?mode=ai");
    await page.locator("#aiConsent").check();
    for (let i=0;i<9;i++) await page.locator("#advance").click();
    assert.equal(await page.locator("#aiReview li").count(),0);
    await page.locator("#advance").click();
    await page.getByText(/mock · mock · 模擬連線/).waitFor();
    const evidence=await page.evaluate(()=>JSON.parse(localStorage.getItem("goodTrader.practice.v1.ai")));
    assert.match(evidence.sessionId,/^[a-f0-9-]{36}$/);
    assert.equal(evidence.aiDecisions[0].sessionId,evidence.sessionId);
    assert.match(evidence.aiDecisions[0].id,/^[a-f0-9-]{36}$/);
    assert.match(evidence.aiDecisions[0].meta.snapshotHash,/^[a-f0-9]{64}$/);
    await page.reload();
    assert.equal(await page.evaluate(()=>JSON.parse(localStorage.getItem("goodTrader.practice.v1.ai")).sessionId),evidence.sessionId);
    await page.locator("#finish").click();
    assert.match(await page.locator("#aiReview").innerText(),/mock／mock/);
    const exported=page.waitForEvent("download");
    await page.getByRole("button",{name:"匯出本局紀錄"}).click();
    const download=await exported;
    const record=JSON.parse(await readFile(await download.path(),"utf8"));
    assert.equal(record.sessionId,evidence.sessionId);
    assert.match(record.dataset.hash,/^[a-f0-9]{64}$/);
    assert.equal(record.dataset.barCount,60);
    assert.equal(record.dataset.instrument.contract,null);
    assert.equal(record.dataset.source.type,"synthetic");
    await page.goto(origin+"/results/");
    await page.locator("#records").setInputFiles({name:"ai-session.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(record))});
    await page.getByText(/已載入 1 個場次/).waitFor();
    assert.match(await page.locator("#results").innerText(),/mock／mock/);
    assert.match(await page.locator("#results").innerText(),/資料不足/);
    await page.locator("#records").setInputFiles({name:"duplicate.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(record))});
    await page.getByText(/重複場次只計一次/).waitFor();
    assert.equal(await page.locator("tbody tr").count(),1);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    await page.screenshot({path:"artifacts/results-"+width+".png",fullPage:true});
    await page.goto(origin+"/data/");
    const csv="timestamp,open,high,low,close,symbol\n"+Array.from({length:16},(_,i)=>new Date(Date.parse("2026-01-02T14:30:00Z")+i*60000).toISOString()+","+(i?19990:20000)+",20001,19989,19990,MNQ").join("\n");
    await page.locator("#file").setInputFiles({name:"own.csv",mimeType:"text/csv",buffer:Buffer.from(csv)});
    await page.locator("#preview").waitFor();
    const background={version:1,sessionDate:"2026-01-02",asOf:"2026-01-01",contract:"MNQH26",previousContract:"MNQH26",source:"自有",VAL:19900,VAH:19995};
    await page.locator("#strategyContext").setInputFiles({name:"context.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(background))});
    await page.getByText(/格式通過；使用者自述/).waitFor();
    await page.locator("#useData").click();
    await page.waitForURL("**/replay/?scenario=import");
    assert.equal(await page.evaluate(()=>JSON.parse(sessionStorage.getItem("goodTrader.import")).strategyContext.sameContract),true);
    await page.goto(origin+"/replay/?scenario=import&mode=teach&coach=i2&risk=300");
    for(let i=0;i<10;i++) await page.locator("#advance").click();
    assert.match(await page.locator("#state").innerText(),/部位 -1/);
    assert.equal(await page.locator("#coachStrategy").isDisabled(),true);
    const legacyState=await page.locator("#state").innerText();
    await page.reload();
    assert.equal(await page.locator("#state").innerText(),legacyState);
    await mkdir("artifacts",{recursive:true});
    await page.screenshot({path:"artifacts/legacy-teaching-"+width+".png",fullPage:true});
    await page.locator("#finish").click();
    assert.equal(await page.locator("#trades li").count(),1);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    assert.deepEqual(errors,[]);
    console.log(width+"px homepage, plan, replay, restore, review and AI passed");
    await context.close();
  }
} finally {
  await browser?.close();
  server.kill();
}
