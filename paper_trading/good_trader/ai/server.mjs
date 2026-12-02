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
import { Anthropic, MODEL, decide } from "./decide.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(here, "..");                       // paper_trading/good_trader
const require = createRequire(import.meta.url);
const AICoach = require(path.join(ROOT, "ai-coach.js"));
const args = process.argv.slice(2), arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const MOCK = args.includes("--mock"), PORT = Number(arg("--port", 8765)), EFFORT = arg("--effort", "low");
const LOG_DIR = path.join(here, "logs"); fs.mkdirSync(LOG_DIR, { recursive: true });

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
      const out = await decide(snapshot, { mock: MOCK, effort: EFFORT }), decision = out.decision;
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
