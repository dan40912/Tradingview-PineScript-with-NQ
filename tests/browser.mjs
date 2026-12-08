import assert from 'node:assert/strict';
import {mkdir,readFile} from 'node:fs/promises';
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {chromium} from 'playwright';

const live=process.env.GOOD_TRADER_TEST_URL;
const mf=live?null:new Miniflare(convertV4MiniflareOptions({
  host:'127.0.0.1',port:0,workers:[{name:'review',modules:true,scriptPath:'dist/server/index.js',
    compatibilityDate:'2026-05-15',d1Databases:['DB'],bindings:{MARKET_SEED_SECRET:'review-browser-test-only'}}]
}));
let browser;
try {
  if(mf){
    const db=await mf.getD1Database('DB');
    for(const sql of(await readFile('drizzle/0000_sad_living_tribunal.sql','utf8')).split('--> statement-breakpoint'))await db.prepare(sql).run();
  }
  const url=live||(await mf.ready).origin;
  browser=await chromium.launch({headless:true,channel:'chrome'});
  await mkdir('outputs',{recursive:true});
  for(const [width,height] of [[1440,900],[390,844]]){
    const context=await browser.newContext({viewport:{width,height},acceptDownloads:true});
    const page=await context.newPage();
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',message=>{if(message.type()==='error')errors.push(message.text()+" "+message.location().url);});
    await page.addInitScript(()=>{
      localStorage.setItem('goodTrader.player.v1','Review QA');
      globalThis.reviewArrows=0;
      const fill=CanvasRenderingContext2D.prototype.fill;
      CanvasRenderingContext2D.prototype.fill=function(...args){
        if(this.canvas.id==='reviewChart')reviewArrows++;
        return fill.apply(this,args);
      };
    });
    await page.goto(url+'/replay/?instrument=MNQ');
    await page.waitForFunction(()=>!document.getElementById('buy').disabled);
    const day=await page.evaluate(()=>GoodTraderHistorical.date);
    assert.match(await page.locator('#instrumentInfo').innerText(),/3000/);
    for(let i=0;i<2;i++){
      await page.locator('#orderType').selectOption('LMT');
      await page.locator('#orderPrice').fill(String(await page.evaluate(()=>sim.S.last-500)));
      await page.locator('#buy').click();
      await page.locator('#cancelOrders').click();
    }
    assert.equal(await page.evaluate(()=>cursor),0);
    for(let i=0;i<3;i++){
      await page.locator('#orderType').selectOption('MKT');
      await page.locator(i===2?'#sell':'#buy').click();
      await page.locator('#advance').click();
      if(await page.evaluate(()=>sim.S.pos.qty))await page.locator('#flat').click();
      await page.evaluate(()=>{for(let i=0;i<4;i++)document.getElementById('advance').click();});
    }
    await page.locator('#finish').click();
    await page.waitForFunction(()=>document.getElementById('reviewEquity')?.textContent!=='—');
    assert.match(await page.locator('#reviewDate').innerText(),new RegExp(day+' · NQ'));
    assert.equal(await page.locator('#nextDay').innerText(),'下一天');
    assert.equal(await page.locator('#review .panel').count(),4);
    const desk=await page.locator('.desk').boundingBox(),review=await page.locator('#review').boundingBox();
    assert.ok(Math.abs(desk.x-review.x)<1&&Math.abs(desk.width-review.width)<1,'review aligns with desk');
    assert.equal(await page.locator('#trades tr').count(),3);
    assert.equal(await page.getByRole('button',{name:'從這筆進場前重練',exact:true}).count(),3);
    assert.equal(await page.locator('#trades button:disabled').count(),0);
    await page.waitForFunction(()=>reviewArrows>=6);
    assert.match(await page.locator('#reviewFocus').innerText(),/整日行情.+540 根.+3 筆/);
    const overview=await page.locator('#reviewChart').evaluate(canvas=>canvas.toDataURL());
    const net=await page.locator('#trades [data-net]').evaluateAll(cells=>cells.reduce((sum,cell)=>sum+Number(cell.dataset.net),0));
    const expected=await page.evaluate(amount=>money(amount),net);
    assert.equal(await page.locator('#summary').innerText(),expected);
    assert.match(await page.locator('#ladderStatus').innerText(),/本場/);
    assert.ok((await page.locator('#ladderStatus').innerText()).includes(expected));
    assert.doesNotMatch(await page.locator('#ladderStatus').innerText(),/還能|本場再虧/);
    assert.doesNotMatch(await page.locator('#review').innerText(),/本局尚未綁定/);
    assert.equal(await page.locator('#assessment li').count(),3);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.equal(await page.locator('#trades tr').first().evaluate(row=>getComputedStyle(row).display),width===390?'grid':'table-row');
    const prefix=(live?'live-':'')+'review-'+width;
    await page.screenshot({path:'outputs/'+prefix+'-viewport.png'});
    await page.locator('#review').screenshot({path:'outputs/'+prefix+'.png'});
    const second=page.locator('#trades tr').nth(1);
    await second.getByRole('button',{name:'看進場',exact:true}).click();
    assert.equal(await second.getAttribute('aria-current'),'true');
    assert.match(await page.locator('#reviewFocus').innerText(),/第 2 筆 · 進場/);
    assert.notEqual(await page.locator('#reviewChart').evaluate(canvas=>canvas.toDataURL()),overview);
    await page.locator('#reviewChartPanel').screenshot({path:'outputs/'+prefix+'-focus.png'});
    await second.getByRole('button',{name:'看出場',exact:true}).click();
    assert.match(await page.locator('#reviewFocus').innerText(),/第 2 筆 · 出場/);
    await page.getByRole('button',{name:'整日行情',exact:true}).click();
    assert.match(await page.locator('#reviewFocus').innerText(),/整日行情.+540 根/);
    await page.locator('#reflection').fill('下一次先確認止損');
    await page.locator('#save').click();
    const download=page.waitForEvent('download');
    await page.getByRole('button',{name:'匯出本局紀錄',exact:true}).click();
    const file=await (await download).path();
    const exported=JSON.parse(await readFile(file,'utf8'));
    assert.equal(exported.version,1);
    assert.equal(exported.closed.length,3);
    assert.equal(exported.reflection,'下一次先確認止損');
    await page.reload();
    await page.waitForFunction(()=>document.getElementById('trades').rows.length===3);
    const previousSession=exported.sessionId;
    page.once('dialog',dialog=>dialog.accept());
    await page.locator('#trades tr').nth(1).getByRole('button',{name:'從這筆進場前重練',exact:true}).click();
    await page.waitForFunction(id=>typeof parentSessionId!=='undefined'&&parentSessionId===id&&!ended,previousSession);
    assert.equal(await page.evaluate(()=>sim.S.pos.qty),0);
    assert.equal(await page.evaluate(()=>sim.S.closed.length),1);
    assert.equal(await page.evaluate(()=>attempt>1),true);
    await page.locator('#finish').click();
    await page.locator('#nextDay').click();
    await page.waitForFunction(old=>globalThis.GoodTraderHistorical?.date&&GoodTraderHistorical.date!==old,day);
    assert.deepEqual(errors,[]);
    console.log('PASS V1–V7',width+'×'+height,'review cards, shared candles, focus, three unique retry actions, reconciled P&L, export and next day');
    await context.close();
  }
}finally{
  await browser?.close();
  await mf?.dispose();
}
