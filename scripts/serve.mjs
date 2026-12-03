import http from "node:http";
import fs from "node:fs/promises";
import path from "node:path";
import { decide, model, effort, promptVersion, provider } from "../server/decide.mjs";

const root = path.resolve(import.meta.dirname, "../public");
const port = Number(process.env.PORT || 8770);
const mock = process.argv.includes("--mock-ai");
const types = {".html":"text/html; charset=utf-8",".css":"text/css; charset=utf-8",".js":"text/javascript; charset=utf-8",".png":"image/png"};
let pending = false;
const json = (res, code, body) => {
  res.writeHead(code, {"content-type":"application/json; charset=utf-8","cache-control":"no-store"});
  res.end(JSON.stringify(body));
};
const server = http.createServer(async (req, res) => {
  try {
    const host = req.headers.host;
    const actualPort = server.address().port;
    if (!["127.0.0.1:" + actualPort, "localhost:" + actualPort].includes(host)) return json(res,403,{error:"只接受本機連線。"});
    const url = new URL(req.url, "http://" + host);
    if (url.pathname === "/api/ai/health") {
      return json(res,200,{provider:mock?"mock":provider,model:mock?"mock":model,effort,promptVersion,ready:true,busy:pending});
    }
    if (url.pathname === "/api/ai/decide" && req.method === "POST") {
      if ((req.headers.origin && req.headers.origin !== "http://" + host) || req.headers["content-type"]?.split(";")[0] !== "application/json") return json(res,403,{error:"請從本機工作台送出 JSON。"});
      if (pending) return json(res,429,{error:"AI 正在處理另一份快照。",retryable:true});
      req.setEncoding("utf8");
      let body = "";
      for await (const chunk of req) {
        body += chunk;
        if (Buffer.byteLength(body) > 100000) return json(res,413,{error:"快照過大。"});
      }
      let input;
      try { input = JSON.parse(body); } catch { return json(res,400,{error:"JSON 格式錯誤。"}); }
      if (!input || typeof input.snapshot !== "object" || !input.snapshot) return json(res,400,{error:"缺少快照。"});
      pending = true;
      try {
        const runner = mock ? async () => ({raw:{action:"wait",confidence:50,reason:"模擬連線測試，觀望。"},cliVersion:"mock"}) : undefined;
        const result = await decide(input.snapshot,runner);
        if (mock) Object.assign(result.meta,{provider:"mock",model:"mock"});
        return json(res,200,result);
      } finally { pending = false; }
    }
    if (!["GET","HEAD"].includes(req.method)) return json(res,405,{error:"不支援的操作。"});
    const name = decodeURIComponent(url.pathname);
    const file = path.resolve(root, "." + (name.endsWith("/") ? name + "index.html" : name));
    if (!file.startsWith(root + path.sep)) return json(res,403,{error:"路徑無效。"});
    const body = await fs.readFile(file);
    res.writeHead(200,{"content-type":types[path.extname(file)] || "application/octet-stream"});
    res.end(req.method === "HEAD" ? undefined : body);
  } catch {
    if (!res.headersSent) json(res,404,{error:"找不到資源。"});
    else res.end();
  }
});
server.listen(port,"127.0.0.1",()=>console.log("Good Trader http://127.0.0.1:" + server.address().port));
