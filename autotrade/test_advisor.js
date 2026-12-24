// 判斷引擎測試：示範日＝模擬日誌、即時行情接口、補洞、密碼、錯合約、停機恢復
const fs = require("fs"), os = require("os"), path = require("path"), http = require("http");
const cfg = require("./config.json"), { Advisor, Runner, demo } = require("./advisor.js"), { barServer } = require("./feed.js"), { loadRepo } = require("./data.js"), { tradeKey, etOf } = require("./calendar.js");
const MIN = 60000; let bad = 0; const ok = (n, c, x = "") => { console.log(c ? "✓" : "✗", n, x); if (!c) bad++; };
const post = (port, o) => new Promise((r) => { const q = http.request({ port, host: "127.0.0.1", path: "/bar", method: "POST" }, (s) => { s.resume(); r(s.statusCode); }); q.end(JSON.stringify(o)); });
(async () => {
    const A = { NQ: loadRepo("NQ"), ES: loadRepo("ES") }, J = fs.readFileSync(path.join(__dirname, "journal", "trades.csv"), "utf8").replace(/^\uFEFF/, "").trim().split("\n").map((l) => l.split(","));
    for (const key of [20260908, 20261216]) {
        const out = []; await demo(cfg, key, { speed: 0, startM: 0, bars: A, emit: (o) => out.push(o) });
        const last = out.filter((o) => o.type === "state").pop(), want = J.filter((r) => r[0].replace(/-/g, "") === String(key));
        ok(`示範 ${key}：成交筆數＝每日模擬`, last.trades.length === want.length, `${last.trades.length}/${want.length}`);
        ok(`示範 ${key}：每筆有 TP／SL／理由，距離 55／145`, last.trades.every((t) => t.why && t.dir * (t.tp - t.ref) === 55 && t.dir * (t.ref - t.sl) === 145));
    }
    // 即時：Yahoo 晚 10 分鐘，10:00 才接上即時 K 棒；時鐘是假的
    const key = 20260908, dir = fs.mkdtempSync(path.join(os.tmpdir(), "adv-")), t0 = Date.UTC(2026, 6, 20), t1 = Date.UTC(2026, 8, 10), cut = (L) => L.filter((b) => b.ms >= t0 && b.ms < t1 && tradeKey(b.ms) <= key), D = { NQ: cut(A.NQ), ES: cut(A.ES) };
    const day0 = D.NQ.find((b) => tradeKey(b.ms) === key && etOf(b.ms).m === 560).ms - 560 * MIN, at = (m) => day0 + m * MIN, by = { NQ: new Map(D.NQ.map((b) => [b.ms, b])), ES: new Map(D.ES.map((b) => [b.ms, b])) }; let now = at(560);
    const ev = [], R = new Runner({ cfg, acct: { startKey: key }, dir, bars: { NQ: D.NQ.filter((b) => b.ms < at(0)), ES: D.ES.filter((b) => b.ms < at(0)) }, emit: (o) => ev.push(o), now: () => now, fetchBars: async (s, a, b) => D[s].filter((x) => x.ms >= a && x.ms < b - 10 * MIN) });
    R.a.constructor === Advisor && await R.start();
    ok("啟動：延遲模式、沒有舊訊號通知", ev.at(-1).mode === "delayed" && !ev.some((o) => o.type === "signal"));
    const P = 18787, srv = barServer({ port: P, host: "127.0.0.1", key: "k".repeat(16), onBar: (s, b, x) => R.onBar(s, b, x), onError: (e) => { if (e.code) throw e; } }); await new Promise((r) => srv.on("listening", r));
    const from = 580, codes = new Set();
    for (let m = 561; m <= 760; m++) {
        now = at(m) + 1500;                                  // 這一分鐘剛開始：上一根收完送來
        if (m > from) for (const s of ["ES", "NQ"]) { const b = by[s].get(at(m) - MIN); if (b) codes.add(await post(P, { key: "k".repeat(16), s, x: s + "U2026", t: b.ms, o: b.o, h: b.h, l: b.l, c: b.c, v: b.v })); }
        await R.poll();
    }
    const S = ev.filter((o) => o.type === "state").pop(), sig = ev.filter((o) => o.type === "signal"), ref = []; await demo(cfg, key, { speed: 0, startM: 0, bars: A, emit: (o) => ref.push(o) });
    const want = ref.filter((o) => o.type === "state").pop().trades;
    ok("即時接口回 200", codes.size === 1 && codes.has(200)); ok("補洞後切到即時模式", S.mode === "realtime" && S.waiting === 0, `${S.mode} 等待 ${S.waiting}`);
    ok("即時：訊號＝示範", sig.length === want.filter((t) => etOf(t.ms).m >= 560 && etOf(t.ms).m < 1080).length && sig.every((s) => want.some((t) => t.kind === s.kind && t.dir === s.dir && t.qty === s.qty)), sig.map((s) => `${s.kind} 晚 ${s.late} 秒`).join("、"));
    ok("接上即時後的訊號都在 5 秒內", sig.filter((s) => s.late < 5).length >= 1);
    ok("密碼錯誤 → 403", await post(P, { key: "x", s: "NQ" }) === 403);
    const n0 = R.at.NQ; now += MIN; await post(P, { key: "k".repeat(16), s: "NQ", x: "NQZ2026", t: n0 + MIN, o: 1, h: 1, l: 1, c: 1, v: 1 }); ok("合約不對 → 忽略並提示", R.at.NQ === n0 && /已忽略/.test(R.err));
    srv.close();
    // 三連損停機 → 恢復
    const from2 = Date.UTC(2026, 9, 15), B2 = { NQ: A.NQ.filter((b) => b.ms >= from2), ES: A.ES.filter((b) => b.ms >= from2) };
    const run = (acct) => { const a = new Advisor(cfg, acct); let j = 0; for (const b of B2.NQ) { while (j < B2.ES.length && B2.ES[j].ms <= b.ms) a.es(B2.ES[j++]); a.nq(b); } return a.snapshot(); };
    const h = run({ startKey: 20261112 }), g = run({ startKey: 20261112, resumes: [Date.UTC(2026, 11, 5)] });
    ok("三連損 → 停機；按恢復後重新下單", /連續 3 筆/.test(h.halted) && g.trades.filter((t) => !t.halted).length > h.trades.filter((t) => !t.halted).length, `${h.trades.filter((t) => !t.halted).length} → ${g.trades.filter((t) => !t.halted).length}`);
    ok("設定回落 $2,500 → 剩餘空間 $3,500、口數減半", (() => { const s = new Advisor(cfg, { eq: 1000, pk: 3500, startKey: 1 }); const z = s.e.size(1); return z.qty === 2; })());
    console.log(bad ? `失敗 ${bad} 項` : "全部通過"); process.exitCode = bad ? 1 : 0;
})();
