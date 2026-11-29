// Usage: node e2e_test.js --trace off
// Optional: add --playthrough and set REPLAY_SHOTS to an existing or new output directory.
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const files = {
  "/":["看盤考試.html","text/html"],
  "/engine.js":["engine.js","text/javascript"],
  "/days.json":["days.json","application/json"],
};
const srv = http.createServer((req,res) => {
  const name = new URL(req.url,"http://localhost").pathname;
  if (name === "/favicon.ico") { res.writeHead(204); res.end(); return; }
  const item = files[name];
  if (!item) { res.writeHead(404); res.end(); return; }
  res.writeHead(200,{"Content-Type":item[1]+"; charset=utf-8"});
  res.end(fs.readFileSync(path.join(__dirname,item[0])));
});
const errors = [];
const visible = (p,s) => p.locator(s).waitFor({state:"visible"});
const text = (p,s) => p.locator(s).innerText();
const advance = (p,n=1) => p.click('[data-step="'+n+'"]');
async function launchPage(browser,viewport = { width:1440,height:980 },options = {}) {
  const page = await browser.newPage({viewport,deviceScaleFactor:2,colorScheme:"dark",...options});
  page.on("pageerror",e => errors.push(e.message));
  page.on("console",m => { if (m.type() === "error") errors.push(m.text()); });
  return page;
}
async function open(page,url,date = "2024-08-22", extras = "") {
  await page.goto(url + "?date=" + date + extras);
  await page.waitForFunction(() => !document.querySelector("#btnPlay").disabled);
  assert.equal(await page.title(),"看盤考試");
  assert.ok(await page.getByText("真實歷史行情", {exact:false}).isVisible());
  assert.match(await text(page,"#dayTag"),new RegExp(date + ".*NQ"));
  assert.equal(await text(page,"#clock"),"09:25 ET");
}
async function dragStop(page) {
  const canvas = page.locator("#cv");
  const box = await canvas.boundingBox();
  const point = await canvas.evaluate(el => {
    const ctx = el.getContext("2d");
    const color = getComputedStyle(document.documentElement).getPropertyValue("--down").trim();
    const rgb = color.slice(1).match(/../g).map(c => parseInt(c,16));
    const scale = devicePixelRatio;
    for (let y = 14; y < el.clientHeight - 60; y++) {
      let hits = 0;
      for (let x = 160; x < el.clientWidth - 100; x++) {
        const data = ctx.getImageData(x*scale,y*scale,1,1).data;
        if (rgb.every((v,i) => Math.abs(data[i]-v) < 15) && data[3] > 160) hits++;
      }
      if (hits > (el.clientWidth-260)*0.32) return { x:el.clientWidth-90,y };
    }
    return null;
  });
  assert.ok(point,"SL line located by rendered pixels");
  await page.mouse.move(box.x+point.x,box.y+point.y);
  await page.mouse.down();
  await page.mouse.move(box.x+point.x,box.y+point.y-16,{steps:5});
  assert.match(await text(page,"#hover"),/止損.*含成本/);
  await page.mouse.up();
  assert.match(await text(page,"#log"),/SL 調整至/);
}
async function functional(browser,url) {
  const p = await launchPage(browser);
  await open(p,url);
  assert.equal(await p.locator("[data-chk]").count(),0);
  assert.equal(await p.inputValue("#dailyLimit"),"3000");
  await p.selectOption("#speed","1");
  await p.keyboard.press("Space");
  await p.waitForFunction(() => document.querySelector("#clock").textContent !== "09:25 ET");
  await p.keyboard.press("Space");
  await p.selectOption("#instrument","NQ");
  await p.selectOption("#orderType","limit");
  await p.fill("#orderPrice","19996");
  await p.click("#buy");
  assert.match(await text(p,"#pending"),/19,996.00/);
  await advance(p);
  assert.match(await text(p,"#positions"),/NQ 做多 ×1.*19,992.25/);
  await dragStop(p);
  await p.selectOption("#instrument","MNQ");
  await p.click("#reverse");
  await advance(p);
  assert.match(await text(p,"#positions"),/NQ 做空 ×1/);
  await p.selectOption("#orderType","market");
  await p.selectOption("#instrument","NQ");
  await p.fill("#qty","75");
  await p.fill("#tp","");
  await p.fill("#sl","");
  await p.click("#sell");
  await p.selectOption("#orderType","limit");
  await p.fill("#orderPrice","19000");
  await p.click("#buy");
  await advance(p,5);
  await visible(p,"#lockBanner");
  assert.match(await text(p,"#lockBanner"),/−\$3,000.*全部平倉/);
  assert.match(await text(p,"#positions"),/目前空手/);
  assert.equal(await text(p,"#pending"),"");
  assert.ok(await p.isDisabled("#buy"));
  await p.click("#btnEnd");
  await visible(p,"#reviewCard");
  assert.match(await text(p,"#review"),/2024-08-22.*自由交易/);
  assert.ok(await p.locator("#review table").first().locator("tbody tr").count() >= 3);
  await p.fill("#note","端到端驗收：NQ 限價、拖曳、反手、每日停損");
  await p.click("#btnSave");
  await p.waitForFunction(() => document.querySelector("#saveMsg").textContent.includes("已存"));
  assert.match(await text(p,"#journal"),/端到端驗收/);
  await p.click("#btnReplay");
  assert.equal(await text(p,"#clock"),"09:25 ET");
  assert.equal(await p.isVisible("#lockBanner"),false);
  await p.close();

  const quiz = await launchPage(browser);
  await open(quiz,url,"2024-08-22","&mode=quiz");
  await quiz.click("#btnNextSig");
  assert.match(await text(quiz,"#signal"),/這個訊號你會怎麼做/);
  await quiz.click('[data-answer="-1"]');
  assert.match(await text(quiz,"#signal"),/答對.*1\/1[\s\S]*止盈/);
  assert.equal(await text(quiz,"#clock"),"10:09 ET");
  await quiz.close();

  const mobile = await launchPage(browser,{width:400,height:860},{isMobile:true,hasTouch:true,colorScheme:"light"});
  await open(mobile,url);
  const width = () => mobile.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.equal(await width(),0);
  await mobile.click("#drawerOpen");
  await visible(mobile,"#buy");
  assert.equal(await width(),0);
  await mobile.click("#drawerClose");
  assert.equal(await mobile.isVisible("#buy"),false);
  await mobile.click("#btnSettings");
  await mobile.check('[name="hideDate"]');
  await mobile.click('[value="save"]');
  assert.match(await text(mobile,"#dayTag"),/日期隱藏中/);
  await mobile.selectOption("#mode","blind");
  assert.equal(await mobile.isVisible("#signal"),false);
  await mobile.click("#btnEnd");
  assert.match(await text(mobile,"#dayTag"),/2024-08-22/);
  assert.match(await text(mobile,"#review"),/v18 當天全部訊號/);
  assert.equal(await width(),0);
  await mobile.close();

  const challenge = await launchPage(browser);
  await challenge.goto(url + "?mode=challenge");
  await challenge.waitForFunction(() => !document.querySelector("#btnPlay").disabled);
  await challenge.selectOption("#instrument","NQ");
  await challenge.click("#buy");
  await advance(challenge);
  const tag = await text(challenge,"#dayTag");
  const now = await text(challenge,"#clock");
  const held = await text(challenge,"#positions");
  await challenge.reload();
  await challenge.waitForFunction(() => !document.querySelector("#btnPlay").disabled);
  assert.equal(await text(challenge,"#dayTag"),tag);
  assert.equal(await text(challenge,"#clock"),now);
  assert.equal(await text(challenge,"#positions"),held);
  await challenge.click("#btnEnd");
  if (await challenge.isVisible("#btnChallengeNext")) {
    await challenge.click("#btnChallengeNext");
    assert.notEqual(await text(challenge,"#dayTag"),tag);
  }
  await challenge.close();
  console.log("E2E passed: title, dated history, immediate play, NQ limit fill, SL drag, reverse, $3,000 lock, review, journal, quiz, blind, date reveal, challenge resume and 400 px mobile (0 px overflow).");
}
async function playthrough(browser,url,dir) {
  const p = await launchPage(browser);
  fs.mkdirSync(dir,{recursive:true});
  const shot = (name,fullPage=false) => p.screenshot({path:path.join(dir,name+".png"),fullPage,animations:"disabled"});
  await open(p,url);
  await p.selectOption("#instrument","NQ");
  await shot("01-open");
  await p.fill("#tp","5");
  await p.fill("#sl","35");
  await p.click("#sell");
  await advance(p);
  assert.match(await text(p,"#log"),/止盈/);
  await shot("02-independent-trade");
  await p.click("#btnNextSig");
  await visible(p,"#btnFollow");
  assert.match(await text(p,"#signal"),/前日高假突破/);
  await shot("03-signal");
  await p.click("#btnFollow");
  await advance(p);
  assert.match(await text(p,"#positions"),/NQ 做空/);
  await shot("04-plan-fill");
  await p.click("#btnNextSig");
  await visible(p,"#btnFollow");
  assert.match(await text(p,"#signal"),/I2 回價值區/);
  await p.click("#btnFollow");
  await advance(p);
  await shot("05-i2");
  await p.click("#btnEnd");
  await visible(p,"#reviewCard");
  const rows = await p.locator("#review table").first().locator("tbody tr").allTextContents();
  assert.equal(rows.length,3);
  const result = (await text(p,"#review")).match(/成績.*淨損益[^\n]+/)?.[0];
  await shot("06-review",true);
  console.log("Playthrough:",result,rows.map(r => r.match(/[+−]\$[0-9,.]+/)?.[0] ?? r).join(", "));
  await p.close();
}
(async () => {
  const browser = await chromium.launch();
  try {
    const url = "http://127.0.0.1:" + srv.address().port + "/";
    if (process.argv.includes("--playthrough")) await playthrough(browser,url,process.env.REPLAY_SHOTS ?? "screenshots");
    else await functional(browser,url);
    assert.deepEqual(errors,[]);
    console.log("Console and browser errors: 0");
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode=1; }).finally(() => srv.close());
srv.listen(0,"127.0.0.1");
