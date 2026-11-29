// 端到端：在真的瀏覽器裡玩一天。node exam/e2e.js（輸出截圖到 exam/shots/）
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path");
const ROOT = __dirname, OUT = path.join(ROOT, "shots"); fs.mkdirSync(OUT, { recursive: true });
const srv = http.createServer((req, res) => {
  let p = decodeURIComponent(req.url.split("?")[0]);
  if (p === "/") { res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    return res.end('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"></head><body>' + fs.readFileSync(path.join(ROOT, "看盤考試.html"), "utf8") + "</body></html>"); }
  const f = path.join(ROOT, p); if (!fs.existsSync(f)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": f.endsWith(".json") ? "application/json" : "text/javascript" }); res.end(fs.readFileSync(f));
}).listen(8766);
const log = (...a) => console.log(...a);
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 980 }, deviceScaleFactor: +(process.env.DSF || 1) });
  const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => m.type() === "error" && errors.push(m.text()));
  await page.addInitScript(() => { let s = 7; Math.random = () => (s = (s * 16807) % 2147483647) / 2147483647; try { localStorage.clear(); } catch (e) {} });
  await page.goto("http://localhost:8766/");
  await page.waitForFunction(() => window.__exam && window.__exam.day);
  const st = () => page.evaluate(() => { const s = window.__exam.sim.S; return { last: s.last, pos: s.pos, orders: s.orders.length, closed: s.closed.length, realized: s.realized, locked: s.locked, inst: s.inst, day: window.__exam.day.td }; });
  log("day:", (await st()).day, "title:", await page.title(), "| real-data label:", await page.textContent(".real"));
  log("header date:", await page.textContent("#dDate"), await page.textContent("#dSub"));
  await page.screenshot({ path: path.join(OUT, "1_start.png") });
  // 到開盤、播放幾秒
  await page.click("#bOpen"); await page.click("#bPlay"); await page.waitForTimeout(2500); await page.click("#bPlay");
  log("after play:", await page.textContent("#clock"), JSON.stringify(await st()));
  // 1) 帶 TP/SL 市價買 2 口
  await page.selectOption("#hBr", "40/20"); await page.selectOption("#hQty", "2"); await page.click("#hBuyMkt");
  let s1 = await st(); log("buy mkt 2:", JSON.stringify(s1.pos));
  // 2) 拖曳 SL 到更近
  const y = await page.evaluate(p => window.__exam.G.yOf(p), s1.pos.sl);
  const box = await page.locator("#cv").boundingBox();
  await page.mouse.move(box.x + 300, box.y + y); await page.mouse.down(); await page.mouse.move(box.x + 300, box.y + y - 40, { steps: 6 }); await page.mouse.up();
  log("SL dragged:", s1.pos.sl, "→", (await st()).pos.sl);
  await page.screenshot({ path: path.join(OUT, "2_position.png") });
  // 3) 右鍵在現價下方掛 Buy Limit
  const ly = await page.evaluate(() => window.__exam.G.yOf(window.__exam.sim.S.last - 30));
  await page.mouse.click(box.x + 400, box.y + ly, { button: "right" });
  log("menu:", (await page.textContent("#menu")).replace(/\s+/g, " "));
  await page.click("#menu [data-mi='0']"); log("orders after right-click:", (await st()).orders);
  // 拖曳委託線
  const op = await page.evaluate(() => window.__exam.sim.S.orders[0].price);
  const oy = await page.evaluate(p => window.__exam.G.yOf(p), op);
  await page.mouse.move(box.x + 200, box.y + oy); await page.mouse.down(); await page.mouse.move(box.x + 200, box.y + oy + 25, { steps: 5 }); await page.mouse.up();
  log("order moved:", op, "→", await page.evaluate(() => window.__exam.sim.S.orders[0]?.price));
  await page.screenshot({ path: path.join(OUT, "3_orders.png") });
  // 4) 播放到部位出場
  for (let k = 0; k < 40 && (await st()).pos.qty; k++) await page.evaluate(() => window.__exam.advance(3));
  s1 = await st(); log("after exit:", JSON.stringify({ pos: s1.pos.qty, closed: s1.closed, realized: s1.realized, orders: s1.orders }));
  await page.click("#pCxl");
  // 5) 換 MNQ、用單據下限價單
  await page.click("[data-inst='MNQ']"); log("inst:", (await st()).inst);
  await page.click("[data-ot='LMT']"); await page.fill("#tPx", String((await st()).last - 5)); await page.fill("#tQty", "3"); await page.click("#tBuy");
  log("ticket limit:", JSON.stringify(await page.evaluate(() => window.__exam.sim.S.orders.map(o => [o.side, o.type, o.qty, o.price]))));
  for (let k = 0; k < 60 && !(await st()).pos.qty; k++) await page.evaluate(() => window.__exam.advance(1));
  log("limit filled:", JSON.stringify((await st()).pos));
  await page.click("[data-tab='pos']"); await page.screenshot({ path: path.join(OUT, "4_mnq.png") });
  await page.click("#hExit");
  // 6) RSI/MACD/5m
  await page.click("[data-ind='rsi']"); await page.click("[data-ind='macd']"); await page.click("[data-tf='5']");
  await page.screenshot({ path: path.join(OUT, "5_indicators.png") });
  // 7) 每日最大停損：設 300，NQ 5 口
  await page.click("#bSet"); await page.fill("#sLoss", "300"); await page.click("#setOk");
  await page.click("[data-inst='NQ']"); await page.selectOption("#hBr", "none"); await page.selectOption("#hQty", "5"); await page.click("#hBuyMkt");
  for (let k = 0; k < 120 && !(await st()).locked; k++) await page.evaluate(() => window.__exam.advance(1));
  s1 = await st(); log("locked:", s1.locked, "pos:", s1.pos.qty, "orders:", s1.orders, "| text:", await page.textContent("#lockText"));
  log("buy disabled after lock:", await page.isDisabled("#hBuyMkt"));
  await page.click("[data-tab='closed']"); await page.screenshot({ path: path.join(OUT, "6_locked.png") });
  // 8) 結束今天
  await page.click("#bEnd"); await page.waitForSelector("#dEnd[open]");
  log("end card:", (await page.textContent("#endBody")).replace(/\s+/g, " ").slice(0, 220));
  await page.screenshot({ path: path.join(OUT, "7_end.png") });
  await page.click("#eStay"); await page.click("[data-tab='hist']");
  log("history:", (await page.textContent("#tbl")).replace(/\s+/g, " ").slice(0, 160));
  // 手機
  const mob = await browser.newPage({ viewport: { width: 400, height: 860 } });
  mob.on("pageerror", e => errors.push("mobile: " + e.message));
  await mob.goto("http://localhost:8766/"); await mob.waitForFunction(() => window.__exam && window.__exam.day);
  log("phone overflow px:", await mob.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth));
  await mob.screenshot({ path: path.join(OUT, "8_phone.png"), fullPage: true });
  log("errors:", errors.length ? errors : "none");
  await browser.close(); srv.close();
})().catch(e => { console.error(e); srv.close(); process.exit(1); });
