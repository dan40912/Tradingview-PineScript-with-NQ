// 即時自動交易。用法：
//   node autotrade/live.js              依環境變數 MODE：paper（預設）｜demo（Tradovate 模擬）｜live（真錢）
//   node autotrade/live.js --resume     停機後人工確認，恢復下單（先關掉正在跑的程式）
const fs = require("fs"), path = require("path"), http = require("http"), crypto = require("crypto");
const cfg = require("./config.json"), { Bot } = require("./bot.js"), { loadRepo, yahooFront, mergeBars } = require("./data.js"), { Tradovate } = require("./broker_tradovate.js");
const MODE = process.env.MODE || "paper", DIR = path.join(__dirname, "state", MODE), CACHE = path.join(__dirname, "state");
const die = (s) => { console.error(s); process.exit(1); };

if (process.argv.includes("--resume")) {
    const f = path.join(DIR, "state.json"); if (!fs.existsSync(f)) die("沒有狀態檔");
    const s = JSON.parse(fs.readFileSync(f)); console.log("原本停機原因：", s.halted || "（沒有停機）");
    if (/^已達標/.test(s.halted)) { Object.assign(s, { eq: 0, pk: 0 }); console.log("已達標：損益和最高點歸零，開始新的一輪。請先確認出金後帳戶的回撤上限還是 $" + cfg.accountCushion); }
    Object.assign(s, { halted: "", streak: 0, cum10: 0 }); fs.writeFileSync(f, JSON.stringify(s, null, 1)); console.log("已恢復"); process.exit(0);
}
const KEY = process.env.FEED_KEY || die("請設定 FEED_KEY（自己取一串 16 字以上的密碼，TradingView 指標裡填同一串）");
if (KEY.length < 16) die("FEED_KEY 至少 16 個字");
if (!["paper", "demo", "live"].includes(MODE)) die("MODE 只能是 paper、demo、live");
if (MODE === "live" && process.env.LIVE_CONFIRM !== "YES_REAL_MONEY") die("真錢模式要另外設定 LIVE_CONFIRM=YES_REAL_MONEY。目前規則還沒通過驗收（見 autotrade/README.md）。");

async function notify(line) {
    console.log(line);
    if (process.env.NOTIFY_URL) fetch(process.env.NOTIFY_URL, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: line, text: line }), signal: AbortSignal.timeout(8000) }).catch(() => {});
}
const cacheFile = (s) => path.join(CACHE, `bars_${s}.csv`);
const readCache = (s) => (fs.existsSync(cacheFile(s)) ? fs.readFileSync(cacheFile(s), "utf8").trim().split("\n").filter(Boolean).map((l) => { const [ms, o, h, lo, c, v] = l.split(",").map(Number); return { ms, o, h, l: lo, c, v }; }) : []);

(async () => {
    fs.mkdirSync(DIR, { recursive: true });
    let broker = null;
    if (MODE !== "paper") {
        const E = process.env, need = ["TRADOVATE_USER", "TRADOVATE_PASS", "TRADOVATE_CID", "TRADOVATE_SECRET"].filter((k) => !E[k]);
        if (need.length) die("缺少環境變數：" + need.join("、"));
        broker = new Tradovate(MODE, { name: E.TRADOVATE_USER, password: E.TRADOVATE_PASS, appId: E.TRADOVATE_APP || "nq-plan", appVersion: "1.0", cid: +E.TRADOVATE_CID, sec: E.TRADOVATE_SECRET });
        console.log(`Tradovate ${MODE} 帳戶：`, await broker.init(E.TRADOVATE_ACCOUNT));
    }
    const bot = new Bot({ cfg, broker, stateDir: DIR, notify }), hist = {};
    const since = Date.now() - 45 * 864e5;
    for (const s of ["NQ", "ES"]) {
        let h = mergeBars(loadRepo(s), readCache(s)).filter((b) => b.ms >= since);
        const from = Math.max(h.length ? h[h.length - 1].ms + 60000 : 0, Date.now() - 28 * 864e5);
        // 快取中間可能有斷線的洞，所以最近 5 天一律用 Yahoo 補
        try { h = mergeBars(h, await yahooFront(s, Math.min(from, Date.now() - 5 * 864e5), Date.now())); } catch (e) { console.error(`${s} Yahoo 補資料失敗：${e.message}`); }
        hist[s] = h;
    }
    if (hist.NQ.length < 15000) die("歷史資料不足 15 個交易日，先執行 node autotrade/fetch_yahoo.js");
    bot.warm(hist.NQ, hist.ES);
    const L = bot.e.levels();
    bot.say(`啟動（${MODE}）｜資料到 ${new Date(bot.last.NQ).toISOString()}｜VAL ${L.val} POC ${L.poc} VAH ${L.vah}｜波動 ${L.vol.toFixed(1)} 倍${bot.e.halted ? "｜⛔ 停機中：" + bot.e.halted : ""}`);

    const eq = (a) => { const x = crypto.createHash("sha256").update(String(a)).digest(), y = crypto.createHash("sha256").update(KEY).digest(); return crypto.timingSafeEqual(x, y); };
    http.createServer((req, res) => {
        if (req.method !== "POST" || req.url !== "/bar") { res.writeHead(404); return res.end(); }
        let body = ""; req.on("data", (c) => { body += c; if (body.length > 2000) req.destroy(); });
        req.on("end", async () => {
            try {
                const j = JSON.parse(body); if (!eq(j.key)) { res.writeHead(403); return res.end(); }
                if (!["NQ", "ES"].includes(j.s)) throw new Error("s 只能是 NQ 或 ES");
                const b = { ms: +j.t, o: +j.o, h: +j.h, l: +j.l, c: +j.c, v: +j.v }, isNew = b.ms > bot.last[j.s];
                res.writeHead(200); res.end("ok");
                await bot.onBar(j.s, b, String(j.x || "?"));
                if (isNew) fs.appendFileSync(cacheFile(j.s), [b.ms, b.o, b.h, b.l, b.c, b.v].join(",") + "\n");
                if (j.s === "NQ") setTimeout(() => bot.drain(true).catch((e) => bot.say("❌ " + e.message)), 4000);   // ES 4 秒內沒到就不等（當作沒確認）
            } catch (e) { if (!res.headersSent) { res.writeHead(400); res.end(); } console.error("K 棒錯誤：", e.message); }
        });
    }).listen(cfg.port, () => console.log(`等待 K 棒：POST http://<你的主機>:${cfg.port}/bar`));
    let quiet = false;
    setInterval(() => {
        bot.tick();
        const { etOf } = require("./calendar.js"), m = etOf(Date.now()).m, wd = new Date(Date.now() - 5 * 36e5).getUTCDay();
        const late = Date.now() - bot.last.NQ > 5 * 60000 && m >= 575 && m <= 750 && wd >= 1 && wd <= 5;
        if (late && !quiet) bot.say("⚠️ 超過 5 分鐘沒收到 K 棒，檢查 TradingView 快訊和主機連線（休市日可忽略）");
        quiet = late;
    }, 5000);
})().catch((e) => die("啟動失敗：" + e.message));
