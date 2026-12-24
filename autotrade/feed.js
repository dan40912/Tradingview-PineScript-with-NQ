// 接收外部送來的 1 分K：POST /bar，JSON {key, s:"NQ"|"ES", x:合約, t:毫秒, o,h,l,c,v}
const http = require("http"), crypto = require("crypto");
const hash = (s) => crypto.createHash("sha256").update(String(s)).digest();
function barServer({ port, host, key, onBar, onError = () => {}, onListen = () => {} }) {
    const want = hash(key);
    return http.createServer((req, res) => {
        if (req.method !== "POST" || req.url !== "/bar") { res.writeHead(404); return res.end(); }
        let body = ""; req.on("data", (c) => { body += c; if (body.length > 2000) req.destroy(); });
        req.on("end", async () => {
            try {
                const j = JSON.parse(body); if (!crypto.timingSafeEqual(hash(j.key), want)) { res.writeHead(403); return res.end(); }
                if (!["NQ", "ES"].includes(j.s)) throw new Error("s 只能是 NQ 或 ES");
                const b = { ms: +j.t, o: +j.o, h: +j.h, l: +j.l, c: +j.c, v: +j.v };
                res.writeHead(200); res.end("ok");
                await onBar(j.s, b, String(j.x || "?"));
            } catch (e) { if (!res.headersSent) { res.writeHead(400); res.end(); } onError(e); }
        });
    }).on("error", onError).listen(port, host, onListen);
}
module.exports = { barServer };
