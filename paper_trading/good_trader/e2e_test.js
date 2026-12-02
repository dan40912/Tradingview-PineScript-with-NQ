// 端到端測試：在真的瀏覽器裡跑考試模式和教學模式。
// 執行：node e2e_test.js（需要 Playwright）。設 SHOTS=資料夾 會另外存截圖。
"use strict";
const { chromium } = require("playwright");
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
const ROOT = __dirname, SHOTS = process.env.SHOTS;
const decisions = import("./ai/decide.mjs");
const TYPES = { ".json": "application/json", ".js": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8", ".png": "image/png", ".mp3": "audio/mpeg" };
const TRADE_DAY = "2024-08-22";   // I2 做空、止盈的那天（見 coach_selftest.js）

const srv = http.createServer(async (req, res) => {
  if (req.url === "/api/ai/health" || req.url === "/api/ai/decide") {
    const { decide } = await decisions;
    let response = { ok: true, mock: true, model: "mock" };
    if (req.url.endsWith("/decide")) {
      let body = "";
      for await (const chunk of req) body += chunk;
      response = await decide(JSON.parse(body).snapshot, { mock: true });
    }
    res.writeHead(200, { "content-type": "application/json" });
    return res.end(JSON.stringify(response));
  }
  const file = path.join(ROOT, decodeURIComponent(req.url.split("?")[0]));
  if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" }); res.end(fs.readFileSync(file));
});

(async () => {
  await new Promise(ok => srv.listen(0, ok));
  const url = `http://127.0.0.1:${srv.address().port}/${encodeURIComponent("看盤考試.html")}`;
  const browser = await chromium.launch();
  const errors = [];
  const shot = async (page, name) => { if (SHOTS) await page.screenshot({ path: path.join(SHOTS, name + ".png"), fullPage: true }); };

  for (const [device, viewport] of [["desktop", { width: 1440, height: 1000 }], ["phone", { width: 390, height: 844 }]]) {
    const context = await browser.newContext({ viewport });
    const page = await context.newPage();
    page.on("pageerror", e => errors.push(device + ": " + e.message));
    page.on("console", m => { if (m.type() === "error" && !/\/api\/ai\//.test(m.location().url || "")) errors.push(device + ": " + m.text()); });   // 沒開 AI 伺服器時 /api/ai/health 404 是正常的
    await page.goto(url);
    await page.waitForFunction(() => !document.querySelector("#go").disabled);
    assert.deepStrictEqual(await page.locator(".mode-card b").allTextContents(), ["手動", "教學", "全 AI"]);
    assert.equal(await page.locator("#gate").evaluate(el => el.scrollWidth > el.clientWidth), false, device + " 開局不能橫向溢出");
    await shot(page, device + "-modes");
    await page.click("#go");

    // 考試模式：自己下市價單，有部位
    await page.evaluate(() => window.__exam.advance(5));
    await page.click(device === "phone" ? "#mBuy" : "#tBuy");
    assert.strictEqual(await page.evaluate(() => window.__exam.sim.S.pos.qty), 1, "考試模式應能下單");
    // 有自己的部位時不能交給教練
    await page.click("#modeSeg [data-mode=teach]");
    assert.match(await page.textContent("#riskNotice"), /先平掉部位/);
    assert.strictEqual(await page.evaluate(() => JSON.parse(localStorage.getItem("rogueExam.run")).mode), "exam");
    await shot(page, device + "-exam");

    // 教學模式：教練自己下單，使用者的下單按鈕關閉
    await page.evaluate(() => { window.__exam.sim.flatten("測試平倉"); });
    await page.click("#modeSeg [data-mode=teach]");
    await page.evaluate(td => window.__exam.load(td), TRADE_DAY);
    assert.ok(await page.isHidden("#ticketPane"), "自動模式隱藏下單面板");
    assert.ok(await page.isVisible("#coachPane"), "自動模式顯示教練");
    // 口數由使用者決定：3 口 MNQ
    assert.ok(await page.$eval("[data-strat=hf]", b => b.classList.contains("on")), "預設策略是高頻");
    await page.click("[data-strat=i2]");
    await page.click("[data-cinst=MNQ]");
    await page.fill("#coachQty", "3"); await page.dispatchEvent("#coachQty", "change");
    assert.ok((await page.$$("#coachLog .agent")).length >= 1, "教練紀錄有人像");
    for (let i = 0; i < 15 && !(await page.evaluate(() => !!window.__exam.coach.state.trade)); i++) await page.evaluate(() => window.__exam.coachNext());
    const trade = await page.evaluate(() => window.__exam.coach.state.trade);
    assert.ok(trade, "教練應在這天進場");
    assert.deepStrictEqual([trade.inst, trade.qty, trade.side, trade.entry, trade.tp, trade.sl], ["MNQ", 3, -1, 19904.5, 19849.5, 20049.5]);
    assert.ok(await page.isDisabled("#coachQty"), "進場後口數鎖定");
    assert.match(await page.textContent("#coachTrade"), /進場原因/);
    await page.click(device === "phone" ? "#mBuy" : "#coachNext");   // 快轉到出場
    const result = await page.evaluate(() => window.__exam.coach.state.trade.result);
    assert.strictEqual(result.why, "止盈");
    assert.strictEqual(Math.round(result.net * 100) / 100, 325.5);   // 55 點 × $2 × 3 − 手續費 $4.5
    await shot(page, device + "-teach");

    // 存檔後重新整理，教練紀錄還在
    const logLength = await page.evaluate(() => window.__exam.coach.state.log.length);
    await page.evaluate(() => document.querySelector("#saveLeave").click());
    await page.reload();
    await page.waitForSelector("#resumeRun:visible");
    await page.click("#resumeRun");
    assert.strictEqual(await page.evaluate(() => window.__exam.coach.state.log.length), logLength, "續玩後教練紀錄應保留");
    assert.strictEqual(await page.evaluate(() => window.__exam.day.td), TRADE_DAY);

    // 收手：自動交易日也計入挑戰（權益含當天損益）
    await page.click("#bEnd");
    await page.waitForSelector("#dEnd[open]");
    assert.match(await page.textContent("#endBody"), /達標日/);
    const day = await page.evaluate(() => JSON.parse(localStorage.getItem("rogueExam.hist"))[0]);
    assert.strictEqual(day.coach, true);
    assert.strictEqual(day.mode, "teach");
    assert.strictEqual(day.strategy, "i2");
    assert.strictEqual(day.closedTrades[0].mode, "teach");
    assert.strictEqual(await page.textContent("#aEq"), "$" + (50000 + day.pnl).toLocaleString("en-US", { minimumFractionDigits: 2 }));
    // 高頻策略：2025-08-14 一天 4 筆，每筆止盈 20 點、止損 100 點
    await page.click("#eStay");
    await page.click("[data-strat=hf]");
    await page.evaluate(() => window.__exam.load("2025-08-14"));
    for (let i = 0; i < 30 && !(await page.evaluate(() => window.__exam.coach.state.log.some(l => /今天的交易結束|今天共 \d+ 筆/.test(l.text)))); i++) await page.evaluate(() => window.__exam.coachNext());
    const hf = await page.evaluate(() => window.__exam.coach.state.trades.map(t => ({ t: t.t, tp: Math.abs(t.tp - t.entry), sl: Math.abs(t.sl - t.entry), why: t.result.why })));
    assert.deepStrictEqual(hf.map(t => t.t), [580, 610, 630, 665], "高頻：4 筆進場時間");
    assert.ok(hf.every(t => t.tp === 20 && t.sl === 100 && t.why === "止盈"), "高頻：TP 20／SL 100、全部止盈");
    assert.ok(await page.isDisabled("[data-strat=i2]"), "下過單後策略鎖定");
    assert.match(await page.textContent("#coachRules"), /一天最多 5 筆/);
    await shot(page, device + "-hf");
    // 高 RR（實驗）：2024-08-08 跳空不回補、突破開盤區間；停損＝平均振幅 10%、止盈 2 倍
    await page.evaluate(() => window.__exam.load("2024-08-08"));
    await page.click("[data-strat=rr]");
    for (let i = 0; i < 20 && !(await page.evaluate(() => window.__exam.coach.state.trades.some(t => t.result))); i++) await page.evaluate(() => window.__exam.coachNext());
    const rr = await page.evaluate(() => window.__exam.coach.state.trades[0]);
    assert.deepStrictEqual([rr.t, rr.side, rr.entry, rr.sl, rr.tp, rr.result.why], [605, 1, 18276.25, 18227.25, 18374.25, "止盈"], "高 RR：跳空不回補 2R 止盈");
    assert.ok(Math.abs((rr.tp - rr.entry) - 2 * (rr.entry - rr.sl)) <= 0.25, "高 RR：止盈＝止損 2 倍");
    assert.match(await page.textContent("#coachRules"), /t 值 0\.67/);
    await shot(page, device + "-rr");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    assert.ok(overflow <= 0, device + " 不應有橫向捲動：" + overflow);
    await page.evaluate(() => window.__exam.load("2024-08-22"));
    await page.click('#modeSeg [data-mode=ai]');
    assert.equal(await page.locator("#coachStrat").isHidden(), true);
    await page.waitForFunction(() => document.querySelector("#aiStatus").textContent.includes("模擬 AI"));
    for (let i = 0; i < 80; i++) {
      await page.waitForFunction(() => !window.__exam.aiPending);
      if (await page.evaluate(() => !!window.__exam.coach.state.trade)) break;
      await page.evaluate(() => window.__exam.coachNext());
    }
    const aiTrade = await page.evaluate(() => window.__exam.coach.state.trade);
    assert.deepStrictEqual([aiTrade.rule, aiTrade.t, aiTrade.side], ["ai", 640, -1]);
    assert.match(await page.textContent("#aiLatest"), /模擬/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth), false, device + " 全 AI 不能橫向溢出");
    await shot(page, device + "-full-ai");

    await page.click("#bEnd");
    await page.waitForSelector("#dEnd[open]");
    const aiDay = await page.evaluate(() => JSON.parse(localStorage.getItem("rogueExam.hist"))[0]);
    assert.equal(aiDay.mode, "ai");
    assert.equal(aiDay.closedTrades[0].mode, "ai");
    assert.equal(aiDay.closedTrades[0].aiProvider, "mock");
    await page.click("#eReview");
    assert.match(await page.textContent("#reviewTitle"), /全 AI/);
    assert.match(await page.textContent("#reviewFills"), /全 AI/);

    console.log(device + "：三模式入口、手動下單、教學穩健／高頻 4 筆／高 RR 2R、mock 全 AI 10:40 做空、存檔與複盤標籤通過");
    await context.close();
  }
  // 前進測試紀錄頁
  {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    page.on("pageerror", e => errors.push("forward: " + e.message));
    await page.goto(url.replace(encodeURIComponent("看盤考試.html"), "forward.html"));
    await page.waitForSelector(".fw-day");
    const j = JSON.parse(fs.readFileSync(path.join(ROOT, "forward", "journal.json"), "utf8"));
    const n = j.entries.filter(e => e.strategy === "i2" && e.forward).flatMap(e => e.trades).length;
    assert.match(await page.textContent("#stats"), new RegExp("交易筆數" + n));
    await page.click("#strat [data-s=hf]");
    await shot(page, "forward");
    console.log("前進測試紀錄頁：穩健 " + n + " 筆實盤紀錄正常顯示，可切換高頻");
    await page.close();
  }
  await browser.close(); srv.close();
  if (errors.length) { console.error("頁面錯誤：", errors); process.exit(1); }
  console.log("沒有頁面錯誤");
})().catch(e => { console.error(e); srv.close(); process.exit(1); });
