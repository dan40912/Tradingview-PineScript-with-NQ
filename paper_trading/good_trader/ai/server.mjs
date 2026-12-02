// GOOD TRADER 本機伺服器：提供遊戲頁面，並代替瀏覽器呼叫 Claude（API 金鑰只留在這台電腦的伺服器上）
//
//   node ai/server.mjs            # 用 Claude Sonnet 5.5 判斷（需要 ANTHROPIC_API_KEY 或 `ant auth login`）
//   node ai/server.mjs --mock     # 不呼叫 API，用規則模擬 AI（測試畫面用，不花錢）
//   選項：--port 8765  --effort low|medium|high
//
// 研究用途，不是投資建議。每次請求與回覆都寫進 ai/logs/（可以事後逐筆檢查 AI 為什麼這樣決定）。
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import Anthropic from "@anthropic-ai/sdk";

const here = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(here, "..");                       // paper_trading/good_trader
const require = createRequire(import.meta.url);
const AICoach = require(path.join(ROOT, "ai-coach.js"));
const args = process.argv.slice(2), arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const MOCK = args.includes("--mock"), PORT = Number(arg("--port", 8765)), EFFORT = arg("--effort", "low");
const MODEL = "claude-sonnet-5-5";
const PRICE = { input: 2, output: 10, cacheWrite: 2.5, cacheRead: 0.1 };   // 美元／百萬 token（Claude Sonnet 5.5）
const LOG_DIR = path.join(here, "logs"); fs.mkdirSync(LOG_DIR, { recursive: true });

// ---------- 給 AI 的固定說明（不含任何會變的內容，才能被快取） ----------
const SYSTEM_PROMPT = `你是 GOOD TRADER 的 AI 交易教練，負責 NQ（Nasdaq-100 期貨）日內交易的進場判斷。語氣冷靜、精準：只說看到的數字和規則，不誇大、不保證。

## 你會收到什麼
每次一份 JSON 盤勢快照（只有到現在為止的資料）：
- 價格一律是「相對今天 09:30 開盤價的點數」（開盤＝0）。日期刻意不提供，不要猜是哪一天，也不要用你對歷史行情的記憶。
- levels：前日高低收、前日價值區（VAH／POC／VAL）、夜盤高低、開盤 30 分鐘區間。
- bars_5m_recent、closes_1m_recent、vwap、avg_daily_range_points（前 10 天平均振幅）。
- coaches：三位規則教練現在的判斷（I2 價值區、C1 跳空不回補）與狀態。
- account：今天已實現損益、今日剩餘虧損額度、今天做過的交易。你被詢問時一定是空手。
- limits：止損點數的上下限、止盈相對止損的倍數上下限。

## 這個交易框架的研究結論（2024-01～2026-11 的 NQ 1 分 K，扣每口 $48 成本，逐年前進測試）
- I2 價值區：09:30 開盤在前日價值區外，連續 2 根 5 分 K 收回區內，順著回到區內的方向做。原規則止盈 55 點／止損 145 點，168 筆、勝率 69%，樣本外每筆約 +$225。它的優勢是「回到價值區後通常再走一小段」，適合小目標、寬止損；改成小止損大目標就不賺錢。
- C1 跳空不回補：開盤跳空 ≥ 1/4 平均振幅、前 30 分鐘沒回補，5 分 K 突破開盤區間順勢做；止損約 0.1 × 平均振幅、止盈 2 倍。185 筆、勝率 38%、每筆約 +$87，樣本外兩年都賺，但統計上還不能排除運氣。
- MACD、RSI、VWAP 回測、ICT FVG、支撐壓力首次觸碰、開盤區間突破、破底翻，以及它們的組合：樣本外都不賺錢。只能當背景，不能單獨當進場理由。
- 止損太小（低於平均振幅的 3%）幾乎都被 NQ 的正常波動洗掉。

## 決策原則
1. 預設觀望（wait）。只有在 I2 或 C1 的條件成立、或盤勢和它們描述的情境高度一致時才進場；沒有證據支持的形態不進場。
2. 方向要和你引用的教練條件一致；兩位教練方向相反時觀望。
3. 不追價：價格已經離進場依據很遠、或離 11:59 很近時更保守。
4. 止損放在「這筆想法失效」的位置外，並落在 limits 範圍內；止盈要是今天的波動合理走得到的距離。
5. 今天已經虧損、或剩餘額度放不下止損時，更保守。
6. confidence（0～100）低於 60 一律 wait。

## 輸出
只輸出符合格式的 JSON：
- action：long／short／wait
- confidence：0～100 的整數
- sl_points、tp_points：止損、止盈點數（正數；wait 時也填，寫你會用的距離）
- reason：繁體中文一到兩句（80 字以內），說出依據的條件和關鍵數字，例如「開盤在 VAH 上方 +62，兩根 5 分 K 收回區內，I2 條件成立；止損放在開盤高點外」
- checks：3～6 項你檢查的條件，每項 item（條件名稱）、state（ok 符合／no 不符合／wait 還在等）、note（一句數字說明）`;

const DECISION_SCHEMA = {
  type: "object",
  properties: {
    action: { type: "string", enum: ["long", "short", "wait"] },
    confidence: { type: "integer" },
    sl_points: { type: "number" },
    tp_points: { type: "number" },
    reason: { type: "string" },
    checks: { type: "array", items: { type: "object", properties: { item: { type: "string" }, state: { type: "string", enum: ["ok", "no", "wait"] }, note: { type: "string" } }, required: ["item", "state", "note"], additionalProperties: false } },
  },
  required: ["action", "confidence", "sl_points", "tp_points", "reason", "checks"],
  additionalProperties: false,
};

const client = MOCK ? null : new Anthropic();   // 金鑰從環境變數或 `ant auth login` 讀取，不寫在程式裡

// ---------- 呼叫 Claude ----------
async function askClaude(snapshot) {
  const t0 = Date.now();
  const response = await client.beta.messages.create({
    model: MODEL,
    max_tokens: 4000,
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default",                        // 被安全分類器擋下時，伺服器端自動改用相容模型重跑
    output_config: { effort: EFFORT, format: { type: "json_schema", schema: DECISION_SCHEMA } },
    system: [{ type: "text", text: SYSTEM_PROMPT, cache_control: { type: "ephemeral" } }],
    messages: [{ role: "user", content: JSON.stringify(snapshot) }],
  });
  const u = response.usage || {};
  const cost = ((u.input_tokens || 0) * PRICE.input + (u.output_tokens || 0) * PRICE.output + (u.cache_creation_input_tokens || 0) * PRICE.cacheWrite + (u.cache_read_input_tokens || 0) * PRICE.cacheRead) / 1e6;
  const meta = { model: response.model, latency_ms: Date.now() - t0, usage: u, cost_usd: Math.round(cost * 10000) / 10000, stop_reason: response.stop_reason };
  if (response.stop_reason === "refusal") return { raw: null, meta, error: "AI 拒絕回答（" + (response.stop_details?.category ?? "未分類") + "）" };
  if (response.stop_reason === "max_tokens") return { raw: null, meta, error: "AI 回覆被截斷" };
  const text = response.content.find(b => b.type === "text");
  try { return { raw: JSON.parse(text.text), meta }; }
  catch { return { raw: null, meta, error: "AI 回覆格式不對" }; }
}

// 模擬 AI（--mock）：照規則教練的訊號做，用來測畫面與流程，不花錢
function mockDecision(s) {
  const lim = AICoach.limits(s.avg_daily_range_points), c = s.coaches || {};
  const pick = c.c1 && c.c1.signal ? ["C1 跳空不回補", c.c1] : c.i2 && c.i2.signal ? ["I2 價值區", c.i2] : null;
  if (!pick) return { action: "wait", confidence: 30, sl_points: lim.slMin, tp_points: lim.slMin * 2, reason: "（模擬）I2、C1 條件都還沒成立，觀望。", checks: [{ item: "I2 價值區", state: c.i2 && c.i2.direction ? "wait" : "no", note: c.i2 ? c.i2.title : "—" }, { item: "C1 跳空不回補", state: "wait", note: c.c1 ? c.c1.title : "—" }] };
  const sl = Math.min(lim.slMax, Math.max(lim.slMin, Math.round(0.1 * (s.avg_daily_range_points || 300))));
  return { action: pick[1].signal.direction > 0 ? "long" : "short", confidence: 70, sl_points: sl, tp_points: sl * 2, reason: "（模擬）" + pick[0] + "條件成立：" + pick[1].title + "。", checks: [{ item: pick[0], state: "ok", note: pick[1].title }, { item: "止損在範圍內", state: "ok", note: sl + " 點" }] };
}

// ---------- HTTP ----------
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png", ".mp3": "audio/mpeg" };
const send = (res, code, body, type = "application/json") => { res.writeHead(code, { "content-type": type, "cache-control": "no-store" }); res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body)); };
const logLine = obj => fs.appendFileSync(path.join(LOG_DIR, "decisions-" + new Date().toISOString().slice(0, 10) + ".jsonl"), JSON.stringify(obj) + "\n");

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  if (url.pathname === "/api/ai/health") return send(res, 200, { ok: true, mock: MOCK, model: MOCK ? "mock" : MODEL, effort: EFFORT });
  if (url.pathname === "/api/ai/decide" && req.method === "POST") {
    let body = ""; for await (const chunk of req) { body += chunk; if (body.length > 200000) return send(res, 413, { error: "資料太大" }); }
    let input; try { input = JSON.parse(body); } catch { return send(res, 400, { error: "JSON 格式不對" }); }
    const snapshot = input.snapshot; if (!snapshot) return send(res, 400, { error: "缺少 snapshot" });
    try {
      const out = MOCK ? { raw: mockDecision(snapshot), meta: { model: "mock", latency_ms: 0, cost_usd: 0 } } : await askClaude(snapshot);
      const decision = out.raw ? AICoach.clampDecision(out.raw, snapshot.avg_daily_range_points) : { ...AICoach.clampDecision({ action: "wait" }, snapshot.avg_daily_range_points), reason: out.error, error: out.error };
      logLine({ at: new Date().toISOString(), key: input.key, snapshot, raw: out.raw, decision, meta: out.meta });
      return send(res, 200, { decision, meta: out.meta });
    } catch (error) {
      const noCreds = !(error instanceof Anthropic.APIError) && /authentication method/i.test(String(error && error.message));   // SDK 在本機就找不到任何憑證
      const msg = noCreds ? "沒有設定 API 金鑰：請設 ANTHROPIC_API_KEY 或執行 ant auth login" : error instanceof Anthropic.AuthenticationError ? "API 金鑰無效" : error instanceof Anthropic.RateLimitError ? "API 速率限制，稍後再試" : error instanceof Anthropic.APIError ? "API 錯誤 " + error.status : "伺服器錯誤";
      logLine({ at: new Date().toISOString(), key: input.key, error: msg, detail: String(error && error.message) });
      return send(res, 502, { error: msg });
    }
  }
  // 靜態檔案（只限 good_trader 資料夾）
  let rel = decodeURIComponent(url.pathname); if (rel === "/") { res.writeHead(302, { location: "/" + encodeURIComponent("看盤考試.html") }); return res.end(); }
  const file = path.resolve(ROOT, "." + rel);
  if (!file.startsWith(ROOT + path.sep) || file.startsWith(path.join(ROOT, "ai") + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return send(res, 404, "not found", "text/plain");
  send(res, 200, fs.readFileSync(file), TYPES[path.extname(file)] || "application/octet-stream");
});
server.listen(PORT, "127.0.0.1", () => console.log(`GOOD TRADER：http://127.0.0.1:${PORT}/　AI ${MOCK ? "模擬模式（不呼叫 API）" : MODEL + "，effort " + EFFORT}`));
