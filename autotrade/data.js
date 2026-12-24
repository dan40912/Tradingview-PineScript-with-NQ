// 1 分K 資料：讀 data/*.csv.gz、從 Yahoo 補資料。
const fs = require("fs"), path = require("path"), zlib = require("zlib");
const { etOf, tradeKey, rollKey, frontContract } = require("./calendar.js");
const DATA = path.join(__dirname, "..", "data");

function readCsvGz(file) {
    const L = zlib.gunzipSync(fs.readFileSync(file)).toString("utf8").replace(/^\uFEFF/, "").split("\n");
    const H = L[0].trim().split(","), c = (n) => H.indexOf(n), [T, O, Hi, Lo, C, V] = ["timestamp_utc", "open", "high", "low", "close", "volume"].map(c);
    const out = [];
    for (let k = 1; k < L.length; k++) {
        if (!L[k]) continue;
        const f = L[k].split(",");
        out.push({ ms: Date.parse(f[T]), o: +f[O], h: +f[Hi], l: +f[Lo], c: +f[C], v: +f[V] });
    }
    return out;
}
// 後面的檔案不覆蓋前面的（主檔優先）
function mergeBars(...lists) {
    const m = new Map();
    for (const L of lists) for (const b of L) if (!m.has(b.ms)) m.set(b.ms, b);
    return [...m.values()].sort((a, b) => a.ms - b.ms);
}
function loadRepo(sym, since = 0) {          // since：只讀結束日在這之後的檔案（檔名有起訖日），省啟動時間
    const from = since ? +new Date(since - 864e5).toISOString().slice(0, 10).replace(/-/g, "") : 0;
    const files = fs.readdirSync(DATA).filter((f) => f.startsWith(sym + "_1m_") && f.endsWith(".csv.gz") && +(/\d{8}-(\d{8})/.exec(f) || [0, 99999999])[1] >= from);
    files.sort((a, b) => (a.includes("continuous") ? 0 : 1) - (b.includes("continuous") ? 0 : 1) || a.localeCompare(b));
    return mergeBars(...files.map((f) => readCsvGz(path.join(DATA, f))));
}

async function yahoo(symbol, from, to) {   // from／to 毫秒；1 分K 只有最近 30 天，每次最多 7 天
    const out = [];
    for (let a = from; a < to; a += 6 * 864e5) {
        const b = Math.min(to, a + 6 * 864e5);
        const u = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(symbol)}?interval=1m&period1=${Math.floor(a / 1000)}&period2=${Math.floor(b / 1000)}&includePrePost=true`;
        const r = await fetch(u, { headers: { "User-Agent": "Mozilla/5.0" }, signal: AbortSignal.timeout(20000) });
        if (!r.ok) throw new Error(`Yahoo ${symbol} HTTP ${r.status}`);
        const x = (await r.json()).chart.result[0], q = x.indicators.quote[0];
        (x.timestamp || []).forEach((t, i) => {
            if (t % 60 || [q.open, q.high, q.low, q.close].some((s) => s[i] == null)) return;   // 不是整分鐘＝還沒走完
            out.push({ ms: t * 1000, o: q.open[i], h: q.high[i], l: q.low[i], c: q.close[i], v: q.volume[i] || 0 });
        });
    }
    // 最後一根可能還沒走完；Yahoo 延遲約 10 分鐘
    return mergeBars(out).filter((b) => b.ms < Date.now() - 12 * 60000);
}
// 依交易日取當時的主力合約；已下市的合約用連續代號補
async function yahooFront(sym, from, to) {
    const parts = [];
    let a = from;
    while (a < to) {
        const con = frontContract(tradeKey(a));
        let b = a;
        while (b < to && frontContract(tradeKey(b)) === con) b += 3600000;
        b = Math.min(b, to);
        let bars;
        try { bars = await yahoo(`${sym}${con}.CME`, a, b); if (!bars.length) throw new Error("empty"); }
        catch (e) {
            const cont = await yahoo(`${sym}=F`, a, b);
            // 連續代號會提早換到下一個合約：和下一個合約價格完全相同的部分不要
            const next = new Map((await yahoo(`${sym}${frontContract(rollKey(tradeKey(b)))}.CME`, a, b)).map((x) => [x.ms, x]));
            const tail = cont.map((x) => { const y = next.get(x.ms); return !!y && y.c === x.c && y.o === x.o; });
            let cut = cont.length;
            while (cut > 0 && tail[cut - 1]) cut--;
            bars = cont.slice(0, cut);
            // 換月前最後幾小時缺的部分：用下一個合約扣掉最近 60 分鐘的價差中位數接上（source＝S）
            const sp = bars.filter((x) => next.has(x.ms)).slice(-60).map((x) => next.get(x.ms).c - x.c).sort((p, q) => p - q);
            if (sp.length && cut < cont.length) {
                const d = Math.round(sp[sp.length >> 1] * 4) / 4, last = bars[bars.length - 1].ms;
                console.log(`${sym}${con}：${new Date(last).toISOString()} 之後用下一個合約 − ${d} 點接上`);
                for (const x of next.values()) if (x.ms > last) bars.push({ ...x, o: x.o - d, h: x.h - d, l: x.l - d, c: x.c - d, source: "S" });
            }
        }
        parts.push(bars.map((x) => ({ ...x, contract: sym + con })));
        a = b;
    }
    return mergeBars(...parts);
}
function writeCsvGz(file, bars, sym) {
    const tp = (ms) => new Date(ms + 288e5).toISOString().slice(0, 19) + "+08:00";
    const rows = bars.map((b) => {
        const e = etOf(b.ms), k = String(tradeKey(b.ms));
        return [tp(b.ms), new Date(b.ms).toISOString().slice(0, 19) + "Z", b.o, b.h, b.l, b.c, b.v, b.contract || sym, `${k.slice(0, 4)}-${k.slice(4, 6)}-${k.slice(6)}`, e.m >= 570 && e.m <= 959 ? 1 : 0, 0, "normal", b.source || "Y"].join(",");
    });
    fs.writeFileSync(file, zlib.gzipSync("timestamp_taipei,timestamp_utc,open,high,low,close,volume,contract,trade_date,is_rth,is_contract_switch,day_quality,source\n" + rows.join("\n") + "\n"));
}
module.exports = { DATA, readCsvGz, mergeBars, loadRepo, yahoo, yahooFront, writeCsvGz };
