import assert from 'node:assert/strict';
import {readFile,mkdir} from 'node:fs/promises';
import {Miniflare,convertV4MiniflareOptions} from 'miniflare';
import {chromium} from 'playwright';
const live=process.env.GOOD_TRADER_TEST_URL;
const mf=live?null:new Miniflare(convertV4MiniflareOptions({host:'127.0.0.1',port:0,workers:[{name:'history',modules:true,scriptPath:'dist/server/index.js',compatibilityDate:'2026-05-15',d1Databases:['DB'],bindings:{MARKET_SEED_SECRET:'history-browser-test-secret-only'}}]}));
let browser;
try{
  if(mf){
    const db=await mf.getD1Database('DB');
    for(const sql of(await readFile('drizzle/0000_sad_living_tribunal.sql','utf8')).split('--> statement-breakpoint'))await db.prepare(sql).run();
  }
  const url=live||(await mf.ready).origin;
  console.log('Replay acceptance',url);
  browser=await chromium.launch({headless:true,channel:'chrome',timeout:15000});
  await mkdir('outputs',{recursive:true});
  for(const width of [1440,390]){
    const context=await browser.newContext({viewport:{width,height:width===1440?1000:844},acceptDownloads:true});
    await context.addInitScript(()=>{
      const play=HTMLMediaElement.prototype.play;
      globalThis.fillSounds=[];
      HTMLMediaElement.prototype.play=function(){
        if(this.src.endsWith('/assets/order-filled.mp3'))fillSounds.push(this.src);
        return play.call(this);
      };
    });
    const page=await context.newPage(),errors=[];
    page.setDefaultTimeout(15000);
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url+'/replay/?mode=ai');
    await page.locator('#register').waitFor({state:'visible'});
    assert.match(await page.locator('#instrumentInfo').innerText(),/信心門檻.*每日最多兩筆/);
    assert.match(await page.locator('#coach').innerText(),/第一根完整 5 分 K/);
    assert.equal(await page.locator('#aiEngine option[value=external]').evaluate(option=>option.disabled),true);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#registerMissing').isVisible(),true);
    assert.equal(await page.locator('#play').isDisabled(),true);
    await page.locator('#registerMissing button').click();
    await page.locator('#playerInput').fill('HistoryQA');
    await page.locator('#registerPlayer').click();
    await page.locator('#play').click();
    await page.waitForFunction(()=>document.querySelector('#currentOpen').textContent.includes('第 2 根'),{},{timeout:2000});
    assert.equal(await page.locator('#buy').isDisabled(),true);
    await page.goto(url+'/replay/');
    await page.waitForFunction(()=>document.querySelector('#currentOpen').textContent.includes('第 1 根'));
    assert.match(await page.locator('#state').innerText(),/09:25 ET/);
    const dates=new Set();
    for(let i=0;i<5;i++){
      if(i){
        const before=await page.evaluate(()=>GoodTraderHistorical.date);
        await page.locator('#newHistory').click();
        await page.waitForFunction(previous=>globalThis.GoodTraderHistorical?.date&&GoodTraderHistorical.date!==previous,before);
        await page.waitForFunction(()=>!document.querySelector('#play').disabled);
      }
      const data=await page.evaluate(()=>({date:GoodTraderHistorical.date,contract:GoodTraderHistorical.contract,bars:GoodTraderHistorical.bars.length}));
      assert.equal(data.bars,395);
      assert.equal((await page.locator('main').innerText()).includes(data.date),false);
      dates.add(data.date);
    }
    assert.equal(dates.size,5);
    assert.deepEqual(await page.locator('#speed option').evaluateAll(options=>options.map(o=>Number(o.value))),[1,2,4,10,20,30,60]);
    await page.locator('#speed').selectOption('30');
    await page.locator('#speed').blur();
    await page.keyboard.press(']');
    assert.equal(await page.locator('#speed').inputValue(),'60');
    await page.locator('#play').click();
    await page.waitForFunction(()=>parseInt(document.querySelector('#currentOpen').textContent.match(/\d+/)[0])>115);
    await page.locator('#play').click();
    await page.locator('[aria-label="行情與回放"] [data-timeframe]').selectOption('15');
    assert.match(await page.locator('[aria-label="行情與回放"] [data-ohlc]').innerText(),/ET.*O .*H .*L .*C .*V /);
    await page.locator('[aria-label="行情與回放"] [data-timeframe]').selectOption('1');
    const chart=page.locator('#chart');
    assert.equal(await page.locator('[aria-label="行情與回放"] .chart-tools').evaluate(element=>getComputedStyle(element).display),'flex');
    assert.equal(await chart.evaluate(element=>Array.from(element.getContext('2d').getImageData(1,1,1,1).data).join(',')),'246,248,251,255');
    await page.locator('[aria-label="行情與回放"] [data-layer=levels]').check();
    await page.locator('[aria-label="行情與回放"] [data-layer=levels]').uncheck();
    await chart.hover();
    await page.mouse.wheel(0,-250);
    const rect=await chart.boundingBox();
    await page.mouse.move(rect.x+20,rect.y+80);
    await page.mouse.down();
    await page.mouse.move(rect.x+110,rect.y+80,{steps:5});
    await page.mouse.up();
    await page.locator('[aria-label="行情與回放"] [data-chart-current]').click({timeout:3000});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.screenshot({path:'outputs/'+(live?'live-':'')+'history-replay-'+width+'.png',fullPage:true});
    await page.locator('#finish').click();
    assert.match(await page.locator('#historySource').innerText(),/\d{4}-\d{2}-\d{2}.*NQ/);
    await page.locator('#newHistory').click();
    await page.waitForFunction(()=>!document.querySelector('#play').disabled);
    assert.equal(await page.locator('#speed').inputValue(),'60');
    const audioResponse=await page.request.get(url+'/assets/order-filled.mp3');
    assert.equal(audioResponse.status(),200);
    assert.equal(audioResponse.headers()['content-type'],'audio/mpeg');
    assert.ok((await audioResponse.body()).length>0);
    if(!live){
      const readPosition=()=>page.locator('#position dd').first().innerText();
      await page.locator('#speed').selectOption('10');
      await page.locator('#orderQty').fill('2');
      await page.locator('#orderTp').fill('');
      await page.locator('#orderSl').fill('');
      await page.locator('#play').click();
      await page.locator('#buy').click();
      assert.match(await readPosition(),/多 2 口/);
      assert.equal(await page.locator('#play').getAttribute('aria-pressed'),'false');
      assert.match(await page.locator('#playbackNotice').innerText(),/成交後暫停/);
      const before=await page.evaluate(()=>cursor);
      await page.locator('#play').click();
      await page.locator('#speed').selectOption('20');
      assert.equal(await page.locator('#play').getAttribute('aria-pressed'),'true');
      await page.waitForFunction(at=>cursor>at,before);
      await page.locator('#orderQty').fill('1');
      await page.locator('#buy').click();
      assert.match(await readPosition(),/多 3 口/);
      await page.locator('#sell').click();
      assert.match(await readPosition(),/多 2 口/);
      assert.ok(await page.evaluate(()=>fillSounds.length>=3));
      await page.reload();
      await page.waitForFunction(()=>document.querySelector('#position dd')?.textContent.includes('多 2 口'));
      assert.equal(await page.evaluate(()=>fillSounds.length),0);
      await page.locator('#orderQty').fill('3');
      await page.locator('#sell').click();
      assert.match(await readPosition(),/空 1 口/);
      await page.locator('#flat').click();
      assert.equal(await readPosition(),'空手');
      await page.locator('#finish').click();
      const exported=await page.evaluate(async()=>{
        const {validateRecord}=await import('/results/records.js');
        return validateRecord(await buildSessionRecord()).simulation.quantity;
      });
      assert.equal(exported,'variable');
    }
    const nav=await page.locator('header nav a').allTextContents();
    assert.ok(nav.includes('本機練習紀錄'));
    for(const route of ['/','/help/','/contest/','/settings/']){
      await page.goto(url+route);
      assert.deepEqual(await page.locator('header nav a').allTextContents(),nav);
      assert.doesNotMatch(await page.locator('body').innerText(),/合成/);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,route+' overflow');
      if(route==='/contest/'){
        assert.equal(await page.locator('#speed').count(),0);
        assert.ok(await page.locator('[data-timeframe]').isVisible());
        await page.screenshot({path:'outputs/'+(live?'live-':'')+'contest-'+width+'.png',fullPage:true});
      }
      if(route==='/settings/'&&live)assert.match(await page.locator('#healthStatus').innerText(),/線上版未提供/);
    }
    assert.deepEqual(errors,[]);
    await context.close();
    console.log('PASS',width,'replay, registration, five historical days, chart, sound asset, speed, responsive navigation');
  }
  const pace=await browser.newContext({viewport:{width:1440,height:1000}});
  const page=await pace.newPage();
  await page.addInitScript(()=>{
    localStorage.setItem('goodTrader.player.v1','Pace QA');
    sessionStorage.setItem('goodTrader.import',JSON.stringify({id:'pace-fixture',symbol:'MNQ',bars:Array.from({length:700},(_,i)=>({
      timestamp:Date.parse('2024-02-26T14:30:00Z')+60000*i,open:18000,high:18004,low:17996,close:18000,volume:100
    }))}));
  });
  await page.goto(url+'/replay/?scenario=import');
  await page.waitForFunction(()=>!document.querySelector('#play').disabled);
  await page.locator('#speed').selectOption('60');
  await page.locator('#play').click();
  await page.waitForTimeout(10000);
  await page.locator('#play').click();
  const advanced=await page.evaluate(()=>cursor);
  assert.ok(advanced>=540&&advanced<=660,'60× progressed '+advanced+' bars in 10 seconds');
  console.log('PASS 60× timing',advanced,'bars in 10 seconds');
  if(!live){
    for(const [tp,sl,label] of [['1','','止盈'],['','1','止損']]){
      await page.locator('#orderTp').fill(tp);
      await page.locator('#orderSl').fill(sl);
      await page.locator('#buy').click();
      const previous=await page.evaluate(()=>cursor);
      await page.locator('#play').click();
      await page.waitForFunction(at=>cursor>at&&document.querySelector('#play').getAttribute('aria-pressed')==='false',previous);
      assert.equal(await page.evaluate(()=>cursor),previous+1);
      assert.match(await page.locator('#deskLog').innerText(),new RegExp(label+' 1 @'));
      assert.match(await page.locator('#playbackNotice').innerText(),/成交後暫停/);
    }
    console.log('PASS TP and SL pause at 60× after one advancing bar');
  }
  await pace.close();
}finally{await browser?.close();await mf?.dispose();}
