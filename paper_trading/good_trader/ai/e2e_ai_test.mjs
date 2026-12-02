// AI 判斷模式端到端測試：啟動本機伺服器（模擬 AI，不呼叫 API），在瀏覽器裡讓 AI 教練跑一天
// 執行：node ai/e2e_ai_test.mjs   （在 paper_trading/good_trader 資料夾；需要 Playwright）
import { spawn } from "node:child_process";
import { createRequire } from "node:module";
import path from "node:path";
import fs from "node:fs";
import assert from "node:assert";
import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
const PORT = 8799, BASE = `http://127.0.0.1:${PORT}`;

const server = spawn(process.execPath, [path.join(here, "server.mjs"), "--mock", "--port", String(PORT)], { stdio: ["ignore", "pipe", "inherit"] });
const stopAll = code => { server.kill(); process.exit(code); };
try {
  for (let i = 0; i < 50; i++) { try { if ((await fetch(BASE + "/api/ai/health")).ok) break; } catch {} await new Promise(r => setTimeout(r, 100)); }
  const health = await (await fetch(BASE + "/api/ai/health")).json();
  assert.strictEqual(health.mock, true);

  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = []; page.on("pageerror", e => errors.push(e.message));
  await page.goto(BASE + "/");
  await page.waitForFunction(() => !document.querySelector("#go").disabled);
  await page.locator('.mode-card:has(input[value="ai"])').click(); await page.click("#go");
  assert.ok(await page.isHidden("#coachStrat"));
  assert.ok(await page.isVisible("#aiBar"));
  await page.evaluate(() => window.__exam.load("2024-08-22"));   // I2 在 10:40 做空的那天
  await page.waitForFunction(() => /模擬 AI/.test(document.querySelector("#aiStatus").textContent));
  // 一步一步快轉；遇到 AI 判斷會停下來等回覆
  for (let i = 0; i < 80; i++) {
    await page.waitForFunction(() => !window.__exam.aiPending);
    if (await page.evaluate(() => !!window.__exam.coach.state.trade)) break;
    await page.evaluate(() => window.__exam.coachNext());
  }
  const st = await page.evaluate(() => ({ trade: window.__exam.coach.state.trades[0] || window.__exam.coach.state.trade, log: window.__exam.coach.state.log.map(l => l.text), n: Object.keys(window.__exam.aiDecisions["2024-08-22"] || {}).length }));
  assert.ok(st.trade, "AI 應該在這天進場");
  assert.strictEqual(st.trade.t, 640); assert.strictEqual(st.trade.side, -1); assert.strictEqual(st.trade.entry, 19904.5);
  const sl = Math.abs(st.trade.sl - st.trade.entry), tp = Math.abs(st.trade.tp - st.trade.entry);
  assert.ok(Math.abs(tp - 2 * sl) <= 0.25, "模擬 AI：止盈＝止損 2 倍");
  assert.ok(st.n >= 10, "09:35～10:40 每根 5 分 K 都問過 AI：" + st.n);
  assert.ok(st.log.some(t => t.startsWith("AI 判斷：做空")), "紀錄裡有 AI 的判斷");
  assert.match(await page.textContent("#coachChecks"), /I2 價值區/);
  await page.screenshot({ path: process.env.SHOT || path.join(here, "logs", "ai-e2e.png"), fullPage: true });
  const logFile = path.join(here, "logs", "decisions-" + new Date().toISOString().slice(0, 10) + ".jsonl");
  const lines = fs.readFileSync(logFile, "utf8").trim().split("\n").map(JSON.parse).filter(x => x.key && x.key.startsWith("2024-08-22"));
  assert.ok(lines.length >= st.n, "每次判斷都寫進紀錄檔");
  assert.ok(!JSON.stringify(lines.at(-1).snapshot).includes("2024"), "送給 AI 的資料不含日期");
  await page.evaluate(() => {
    for (const key of ["run", "snapshot"]) {
      const value = JSON.parse(localStorage.getItem("rogueExam." + key));
      value.mode = "teach";
      delete value.coachStrategy;
      localStorage.setItem("rogueExam." + key, JSON.stringify(value));
    }
    localStorage.setItem("rogueExam.coachStrategy", JSON.stringify("ai"));
  });
  await page.reload();
  await page.waitForSelector("#resumeRun:visible");
  assert.match(await page.textContent("#resumeSummary"), /全 AI/);
  await page.click("#resumeRun");
  const restored = await page.evaluate(() => ({
    run: JSON.parse(localStorage.getItem("rogueExam.run")),
    snapshot: JSON.parse(localStorage.getItem("rogueExam.snapshot")),
    trade: window.__exam.coach.state.trade
  }));
  assert.equal(restored.run.mode, "ai");
  assert.equal(restored.snapshot.mode, "ai");
  assert.equal(restored.trade.t, 640);
  assert.equal(restored.trade.rule, "ai");
  console.log("舊版教學＋AI 存檔轉為全 AI，保留進場與教練狀態");

  console.log(`AI 模式（模擬）：問了 ${st.n} 次，10:40 做空 @ 19,904.50，止損 ${sl} 點、止盈 ${tp} 點；紀錄檔 ${lines.length} 行；送出的資料不含日期`);
  await browser.close();
  if (errors.length) { console.error("頁面錯誤：", errors); stopAll(1); }
  stopAll(0);
} catch (e) { console.error(e); stopAll(1); }
