// 即時流程測試：假的 Tradovate 伺服器＋歷史 K 棒，驗證下單內容、時間平倉、重開機、停機、各種不送單條件。
const http = require("http"), fs = require("fs"), os = require("os"), path = require("path"), assert = require("assert");
const { Bot } = require("./bot.js"), { Tradovate } = require("./broker_tradovate.js"), { loadRepo } = require("./data.js"), { tradeKey, etOf, dash } = require("./calendar.js"), { replay } = require("./replay.js");
const cfg = require("./config.json"), NQ = loadRepo("NQ"), ES = loadRepo("ES"), MIN = 60000;

// 假券商：記下 OSO，用 K 棒模擬 TP／SL 成交
const S = { pos: 0, orders: [], oso: [], liq: 0, fail: false, n: 1 };
const srv = http.createServer((q, r) => { let b = ""; q.on("data", (c) => (b += c)); q.on("end", () => {
    const j = b ? JSON.parse(b) : {}, u = q.url.replace("/v1", ""), send = (o, c = 200) => { r.writeHead(c); r.end(JSON.stringify(o)); };
    if (u === "/auth/accesstokenrequest") return send({ accessToken: "T", expirationTime: new Date(Date.now() + 90 * MIN).toISOString() });
    if (q.headers.authorization !== "Bearer T") return send({}, 401);
    if (u === "/account/list") return send([{ id: 7, name: "DEMO7", active: true }]);
    if (u.startsWith("/contract/find")) return send({ id: 99, name: u.split("=")[1] });
    if (u === "/position/list") return send([{ accountId: 7, contractId: 99, netPos: S.pos }]);
    if (u === "/order/list") return send(S.orders);
    if (u === "/order/placeoso") {
        if (S.fail) return send({ failureReason: "RiskCheck", failureText: "保證金不足" });
        S.oso.push(j); S.pos = (j.action === "Buy" ? 1 : -1) * j.orderQty;
        S.orders = [1, 2].map((k) => ({ id: S.n + k, accountId: 7, contractId: 99, ordStatus: "Working" })); S.n += 3; return send({ orderId: S.n });
    }
    if (u === "/order/liquidateposition") { S.pos = 0; S.liq++; return send({ orderId: 1 }); }
    if (u === "/order/cancelorder") { S.orders = S.orders.filter((o) => o.id !== j.orderId); return send({}); }
    send({}, 404);
}); });
const bracketHit = (b) => { const o = S.oso[S.oso.length - 1]; if (!S.pos) return; const L = S.pos > 0; if (L ? b.l <= o.bracket2.stopPrice || b.h >= o.bracket1.price : b.h >= o.bracket2.stopPrice || b.l <= o.bracket1.price) { S.pos = 0; S.orders = []; } };

(async () => {
    await new Promise((k) => srv.listen(0, k)); const url = `http://127.0.0.1:${srv.address().port}/v1`;
    async function run(from, to, o = {}) {
        Object.assign(S, { pos: 0, orders: [], oso: [], liq: 0, fail: !!o.fail });
        const dir = o.dir || fs.mkdtempSync(path.join(os.tmpdir(), "bot-")); let t = 0;
        if (o.state) fs.writeFileSync(path.join(dir, "state.json"), JSON.stringify(o.state)); if (o.stop) fs.writeFileSync(path.join(dir, "STOP"), "");
        const mk = async () => { const br = new Tradovate("demo", {}, url); await br.init(); return new Bot({ cfg, broker: o.paper ? null : br, stateDir: dir, now: () => t }); };
        const warm = (bot, end) => { const f = (A) => A.filter((b) => b.ms < end && b.ms > end - 45 * 864e5); bot.warm(f(NQ), f(ES)); };
        const inR = (b) => { const k = tradeKey(b.ms); return k >= from && k <= to; }, nq = NQ.filter(inR), es = new Map(ES.filter(inR).map((b) => [b.ms, b]));
        let bot = await mk(); warm(bot, nq[0].ms);
        for (const b of nq) {
            if (o.restartAt && dash(tradeKey(b.ms)) + etOf(b.ms).m === o.restartAt) { bot = await mk(); warm(bot, b.ms); }
            t = b.ms + MIN + (o.lag || 1) * 1000; if (S.pos && S.oso.length) bracketHit(b);
            await bot.onBar("NQ", b, o.contract); if (es.has(b.ms)) await bot.onBar("ES", es.get(b.ms)); else await bot.drain(true);
            t += 20000; await bot.tick(); await bot.tick();
        }
        return { log: fs.readFileSync(path.join(dir, "log.txt"), "utf8"), st: JSON.parse(fs.readFileSync(path.join(dir, "state.json"))), S: { ...S } };
    }
    const T = []; const ok = (n, c, x = "") => { T.push(!!c); console.log(c ? "✓" : "✗", n, x); };

    // 1) 即時流程和模擬的進場相同（9 月）
    const sim = []; replay(cfg, NQ.filter((b) => b.ms > Date.UTC(2026, 6, 1) && tradeKey(b.ms) <= 20260930), ES.filter((b) => b.ms > Date.UTC(2026, 6, 1) && tradeKey(b.ms) <= 20260930), { decision: (d) => d.take && d.key >= 20260901 && sim.push(d) }, { startKey: 20260901 });
    let r = await run(20260901, 20260930);
    ok("9 月：即時流程送出的單數＝模擬", r.S.oso.length === sim.length, `${r.S.oso.length}/${sim.length}`);
    ok("方向、口數相同；參考價差 ≤ 5 點", r.S.oso.every((o, i) => o.action === (sim[i].dir === 1 ? "Buy" : "Sell") && o.orderQty === sim[i].qty && Math.abs(o.bracket1.price - sim[i].tp) <= 5));
    ok("每張單都有 TP＋SL，距離 55／145", r.S.oso.every((o) => { const s = o.action === "Buy" ? 1 : -1; return Math.abs(s * (o.bracket1.price - o.bracket2.stopPrice) - 200) < 1e-9 && o.isAutomated === true; }));
    ok("合約代號：9/15 前 MNQU6、之後 MNQZ6", r.S.oso[0].symbol === "MNQU6" && r.S.oso.at(-1).symbol === "MNQZ6");
    ok("時間到的單有主動平倉，最後空手沒有殘單", r.S.liq === 3 && r.S.pos === 0 && !r.S.orders.length && !r.st.position, `平倉 ${r.S.liq} 次`);
    // 2) 持倉中重開機仍會到時間平倉（9/23 前低多 10:55 進、12:29 時間到）
    r = await run(20260923, 20260923, { restartAt: "2026-09-23690" });
    ok("持倉中重開機 → 沒有重複下單、時間到仍平倉", r.S.oso.length === 2 && r.S.liq === 1 && r.S.pos === 0);
    // 紙上模式：不碰券商，只送下單票
    r = await run(20260908, 20260908, { paper: true }); ok("紙上模式 → 3 張下單票、沒有送單", (r.log.match(/下單票/g) || []).length === 3 && !r.S.oso.length);
    r = await run(20260908, 20260908, { state: { position: null, streak: 0, cum10: 0, halted: "", eq: -2500, pk: 0 } }); ok("回撤超過緩衝 1/3 → 口數減半", r.S.oso.length === 3 && r.S.oso[0].orderQty <= 3, "口數 " + r.S.oso.map((o) => o.orderQty));
    r = await run(20260908, 20260908, { state: { position: null, streak: 0, cum10: 0, halted: "", eq: -5700, pk: 0 } }); ok("緩衝快用完 → 不送單", !r.S.oso.length && /緩衝快用完/.test(r.log));
    r = await run(20260908, 20260908, { state: { position: null, streak: 0, cum10: 0, halted: "", eq: 8990, pk: 8990 } }); ok("賺到 $9,000 → 停止下單", r.S.oso.length >= 1 && r.S.oso.length < 3 && /停機：已達標/.test(r.log) && /^已達標/.test(r.st.halted), "送出 " + r.S.oso.length);
    // 3) 不送單的情況
    r = await run(20260908, 20260908, { lag: 60 }); ok("行情延遲 60 秒 → 不送單", !r.S.oso.length && /訊號晚了/.test(r.log));
    r = await run(20260908, 20260908, { stop: true }); ok("有 STOP 檔 → 不送單", !r.S.oso.length && /STOP/.test(r.log));
    r = await run(20260908, 20260908, { state: { position: null, streak: 3, cum10: -8844, halted: "連續 3 筆止損" } }); ok("停機狀態重開後仍有效", !r.S.oso.length && /已停機/.test(r.log));
    r = await run(20260908, 20260908, { contract: "NQ1!" }); ok("圖表不是主力合約 → 不送單", !r.S.oso.length && /主力/.test(r.log));
    r = await run(20260908, 20260908, { contract: "NQU2026" }); ok("主力合約 NQU2026 → 正常送單", r.S.oso.length === 3);
    r = await run(20260908, 20260908, { fail: true }); ok("券商拒單 → 記錄、不重送", !r.S.oso.length && /保證金不足/.test(r.log));
    // 4) 三連損停機（11/19～12/01）
    r = await run(20261119, 20261204, { state: { position: null, streak: 0, cum10: 0, halted: "" } });
    ok("連續 3 筆止損 → 停機，12/03、12/04 不送單", /停機：連續 3 筆止損/.test(r.log) && r.S.oso.length === 4 && !!r.st.halted, `送出 ${r.S.oso.length}`);
    srv.close(); console.log(T.every(Boolean) ? "全部通過" : "有失敗"); process.exit(T.every(Boolean) ? 0 : 1);
})();
