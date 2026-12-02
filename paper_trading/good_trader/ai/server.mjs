// GOOD TRADER 本機紙上回放，用已登入的 Codex CLI 產生模型判斷。
//
//   node ai/server.mjs            # GPT-6 Luna，推理強度 high
//   node ai/server.mjs --mock     # 不呼叫 API，用規則模擬 AI（測試畫面用，不花錢）
//   選項：--port 8765  --effort low|medium|high（預設 high）
//
// 研究用途，不是投資建議。每次請求與回覆都寫進 ai/logs/（可以事後逐筆檢查 AI 為什麼這樣決定）。
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { DEFAULT_EFFORT, MODEL, PROMPT_VERSION, decide } from "./decide.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(here, "..");                       // paper_trading/good_trader
const args = process.argv.slice(2), arg = (name, dflt) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : dflt; };
const MOCK = args.includes("--mock"), PORT = Number(arg("--port", 8765)), EFFORT = arg("--effort", DEFAULT_EFFORT);
if (!["low", "medium", "high"].includes(EFFORT)) throw new Error("--effort 需為 low、medium 或 high");
const LOG_DIR = path.join(here, "logs"); fs.mkdirSync(LOG_DIR, { recursive: true });

// ---------- HTTP ----------
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png", ".mp3": "audio/mpeg" };
const send = (res, code, body, type = "application/json") => { res.writeHead(code, { "content-type": type, "cache-control": "no-store" }); res.end(typeof body === "string" || Buffer.isBuffer(body) ? body : JSON.stringify(body)); };
const logLine = obj => fs.appendFileSync(path.join(LOG_DIR, "decisions-" + new Date().toISOString().slice(0, 10) + ".jsonl"), JSON.stringify(obj) + "\n");

let pending = false;
const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  const host = req.headers.host, port = server.address().port;
  if (host !== "127.0.0.1:" + port && host !== "localhost:" + port) return send(res, 403, { error: "只接受本機連線" });
  if (url.pathname === "/api/ai/health") return send(res, 200, {
    ok: true, mock: MOCK, model: MOCK ? "mock" : MODEL, effort: EFFORT, provider: MOCK ? "mock" : "codex-cli",
    prompt_version: MOCK ? null : PROMPT_VERSION
  });
  if (url.pathname === "/api/ai/decide" && req.method === "POST") {
    if ((req.headers.origin && req.headers.origin !== "http://" + host) ||
        req.headers["content-type"]?.split(";")[0].trim() !== "application/json") {
      return send(res, 403, { error: "需由本機遊戲送出 JSON" });
    }
    req.setEncoding("utf8");
    let body = ""; for await (const chunk of req) { body += chunk; if (body.length > 200000) return send(res, 413, { error: "資料太大" }); }
    let input; try { input = JSON.parse(body); } catch { return send(res, 400, { error: "JSON 格式不對" }); }
    const snapshot = input?.snapshot;
    if (!snapshot || typeof snapshot !== "object" || Array.isArray(snapshot)) return send(res, 400, { error: "缺少 snapshot" });
    if (pending) return send(res, 429, { error: "本機 CLI 正在處理另一份快照" });
    pending = true;
    try {
      const out = await decide(snapshot, { mock: MOCK, effort: EFFORT }), decision = out.decision;
      logLine({ at: new Date().toISOString(), key: input.key, snapshot, raw: out.raw, decision, meta: out.meta });
      return send(res, 200, { decision, meta: out.meta });
    } catch (error) {
      console.error("本機 AI 判斷或寫入日誌失敗", error.code || error.name);
      return send(res, 502, { error: "本機 AI 判斷或寫入日誌失敗" });
    } finally {
      pending = false;
    }
  }
  // 靜態檔案（只限 good_trader 資料夾）
  let rel = decodeURIComponent(url.pathname); if (rel === "/") { res.writeHead(302, { location: "/" + encodeURIComponent("看盤考試.html") }); return res.end(); }
  const file = path.resolve(ROOT, "." + rel);
  if (!file.startsWith(ROOT + path.sep) || file.startsWith(path.join(ROOT, "ai") + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return send(res, 404, "not found", "text/plain");
  send(res, 200, fs.readFileSync(file), TYPES[path.extname(file)] || "application/octet-stream");
});
server.listen(PORT, "127.0.0.1", () => console.log(`GOOD TRADER：http://127.0.0.1:${PORT}/　AI ${MOCK ? "模擬模式（不呼叫 API）" : "Codex CLI " + MODEL + "，effort " + EFFORT}`));
