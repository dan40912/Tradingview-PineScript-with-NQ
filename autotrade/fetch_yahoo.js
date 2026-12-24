// 補資料：從 repo 最後一根接到現在，寫成 data/{NQ,ES}_1m_yahoo_auto_<起>-<迄>.csv.gz
// 用法：node autotrade/fetch_yahoo.js
const path = require("path");
const { loadRepo, yahooFront, writeCsvGz, DATA } = require("./data.js");
const { tradeKey, frontContract } = require("./calendar.js");
(async () => {
    for (const sym of ["NQ", "ES"]) {
        const have = loadRepo(sym), from = have[have.length - 1].ms + 60000;
        const bars = (await yahooFront(sym, from, Date.now())).filter((b) => b.ms >= from);
        if (!bars.length) { console.log(sym, "沒有新資料"); continue; }
        const a = tradeKey(bars[0].ms), z = tradeKey(bars[bars.length - 1].ms);
        const f = path.join(DATA, `${sym}_1m_yahoo_auto_${a}-${z}_${bars[bars.length - 1].ms / 60000}.csv.gz`);
        writeCsvGz(f, bars, sym);
        const by = {}; for (const b of bars) by[b.contract] = (by[b.contract] || 0) + 1;
        console.log(sym, new Date(bars[0].ms).toISOString(), "→", new Date(bars[bars.length - 1].ms).toISOString(), bars.length, "根", by, path.basename(f), frontContract(z));
    }
})().catch((e) => { console.error("抓資料失敗：" + e.message); process.exit(1); });
