import assert from 'node:assert/strict';
import {readFile,mkdir} from 'node:fs/promises';
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {chromium} from 'playwright';
const mf=new Miniflare(convertV4MiniflareOptions({host:'127.0.0.1',port:0,workers:[{name:'history',modules:true,scriptPath:'dist/server/index.js',compatibilityDate:'2026-05-15',d1Databases:['DB'],bindings:{MARKET_SEED_SECRET:'history-browser-test-secret-only'}}]}));
let browser;
try{
  const db=await mf.getD1Database('DB');for(const sql of(await readFile('drizzle/0000_sad_living_tribunal.sql','utf8')).split('--> statement-breakpoint'))await db.prepare(sql).run();
  const url=(await mf.ready).origin;console.log('Historical preview',url);
  browser=await chromium.launch({headless:true,channel:'chrome',timeout:15000});
  await mkdir('outputs',{recursive:true});
  for(const width of[1440,390]){
    const context=await browser.newContext({viewport:{width,height:1000},acceptDownloads:true});
    await context.addInitScript(()=>localStorage.setItem('goodTrader.player.v1','HistoryQA'));
    const page=await context.newPage(),errors=[];page.setDefaultTimeout(15000);page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url+'/replay/');await page.waitForFunction(()=>globalThis.GoodTraderHistorical&&document.querySelector('#currentOpen').textContent.includes('27663.75'));
    assert.match(await page.locator('#historySource').innerText(),/2026-11-19.*NQZ26/);assert.match(await page.locator('#currentOpen').textContent(),/27663.75/);
    assert.equal(await page.locator('#historyDay option').count(),120);
    await page.evaluate(()=>{for(let i=0;i<90;i++)document.getElementById('advance').click();});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.screenshot({path:`outputs/history-replay-${width}.png`,fullPage:true});
    await page.locator('#finish').click();
    const downloadPromise=page.waitForEvent('download');await page.getByRole('button',{name:'匯出本局紀錄'}).click();const download=await downloadPromise;
    const exportPath=`outputs/history-session-${width}.json`;await download.saveAs(exportPath);const record=JSON.parse(await readFile(exportPath,'utf8'));
    assert.equal(record.dataset.source.type,'historical');assert.equal(record.dataset.source.tradingDate,'2026-11-19');assert.equal(record.dataset.instrument.contract,'NQZ26');assert.equal(record.dataset.barCount,390);assert.equal(record.ended,true);
    await page.locator('#historyDay').selectOption('2024-02-26');await page.waitForFunction(()=>globalThis.GoodTraderHistorical?.date==='2024-02-26'&&document.querySelector('#currentOpen').textContent.includes('18017.25'));
    assert.match(await page.locator('#currentOpen').textContent(),/18017.25/);
    await page.locator('.mode-tabs [data-mode=ai]').click();await page.waitForFunction(()=>document.querySelector('#mode').value==='ai'&&globalThis.GoodTraderHistorical?.date==='2024-02-26');
    await page.waitForFunction(()=>document.querySelector('#advance').disabled===false);
    await page.evaluate(()=>{for(let i=0;i<70;i++)document.getElementById('advance').click();});
    assert.ok(await page.evaluate(()=>aiDecisions.length>0));
    assert.equal(await page.locator('#buy').isDisabled(),true);
    assert.deepEqual(errors,[]);await context.close();
    console.log('PASS historical replay',width,'default real prices, date switch, AI decisions, export provenance, no errors or overflow');
  }
}finally{await browser?.close();await mf.dispose();}
