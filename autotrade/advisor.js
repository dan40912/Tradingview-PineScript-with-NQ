// 判斷引擎：只給判斷和下單票，不送單。桌面 App 和命令列共用，每次更新輸出一行 JSON。
//   node autotrade/advisor.js --once                     算一次就結束（可排程）
//   node autotrade/advisor.js --watch [--feed 8787]      每分鐘更新；--feed 另外在本機收即時 1 分K（密碼用環境變數 FEED_KEY）
//   node autotrade/advisor.js --demo 20261216 [--speed 8] 用歷史某一天示範
//   共用：--dir 資料夾（快取）、--account '{"startKey":20261224,"eq":0,"pk":0,"base":4,"resumes":[]}'
const fs = require("fs"), path = require("path");
const { Engine, PaperBroker, n0, n2 } = require("./engine.js");
const { loadRepo, yahooFront, mergeBars } = require("./data.js"), { barServer } = require("./feed.js");
const { etOf, tradeKey, hhmm, frontContract } = require("./calendar.js");
const MIN = 60000, SYM = ["NQ", "ES"];

class Advisor {
    constructor(cfg, acct = {}) {
        this.cfg = { ...cfg, baseContracts: acct.base || cfg.baseContracts };
        this.e = new Engine(this.cfg); this.p = new PaperBroker(this.e);
        Object.assign(this.e, { startKey: acct.startKey || 0, eq: acct.eq || 0, pk: Math.max(acct.pk || 0, acct.eq || 0) });
        this.start = { eq: this.e.eq }; this.resumes = [...(acct.resumes || [])].sort((a, b) => a - b);
        this.today = { key: 0, plan: "", open: NaN, log: [] }; this.trades = []; this.last = null; this.b5 = [];
    }
    es(b) { this.e.closeBar("ES", b); }
    // 一根收完的 NQ 1 分K：先結算持倉，再更新指標，再判斷下一分鐘。回傳這一分鐘的新訊號
    nq(b) {
        while (this.resumes.length && this.resumes[0] <= b.ms) { this.resumes.shift(); Object.assign(this.e, { halted: "", streak: 0, cum10: 0 }); }
        const k = tradeKey(b.ms); if (k !== this.today.key) this.today = { key: k, plan: "", open: NaN, log: [] };
        const done = this.p.onBar(b); this.e.closeBar("NQ", b); this.last = b;
        const g = b.ms - b.ms % (5 * MIN), x = this.b5[this.b5.length - 1];          // 最近 3 小時 5 分K，給 AI 第二意見用
        if (x && x[0] === g) { x[2] = Math.max(x[2], b.h); x[3] = Math.min(x[3], b.l); x[4] = b.c; } else { this.b5.push([g, b.o, b.h, b.l, b.c]); if (this.b5.length > 36) this.b5.shift(); }
        for (const d of done) if (d.key >= this.e.startKey) this.trades.push(d);
        if (etOf(b.ms).m === 570) { this.today.open = b.o; this.today.plan = this.e.dayPlan(b.o); }
        const ds = this.e.openBar(b.ms + MIN, b.c);
        for (const d of ds) { if (d.take) this.p.fill(d, d.ref); this.today.log.push(d); }
        return { signals: ds.filter((d) => d.take && !d.halted && d.key >= this.e.startKey), done };
    }

    // 六個點現在的狀態：off 時段外｜wait 等待｜armed 已掃過、等收回｜done 今天已出現過｜skip 今天不做
    watch() {
        const c = this.e.nq, L = this.e.levels(), px = this.last.c, m = etOf(this.last.ms + MIN).m, vw = c.vv > 0 ? c.pv / c.vv : NaN;
        const rthDay = c.inRth && c.day.rth, rth = m >= 570 && m <= 690 && rthDay, asia = (m >= 1080 || m <= 120) && c.asia && !isNaN(c.asHi);
        const row = (kind, dir, level, state, text) => ({ kind, dir, level, dist: isNaN(level) ? null : px - level, state, text });
        const sweep = (kind, dir, level, swept, fired, on, off, extra = "") => {
            if (!on) return row(kind, dir, level, "off", off);
            if (fired) return row(kind, dir, level, "done", "今天已經出現過");
            if (extra.startsWith("✗")) return row(kind, dir, level, "skip", extra.slice(1));
            return swept ? row(kind, dir, level, "armed", `已${dir > 0 ? "跌破" : "突破"}，等 5 分K 收回 ${n0(level)} ${dir > 0 ? "之上" : "之下"}${extra}`) : row(kind, dir, level, "wait", `等${dir > 0 ? "跌破" : "突破"} ${n0(level)}${extra}`);
        };
        const out = [], late = m > 690 && m < 1080 ? "今天的進場時段已結束" : "09:35～11:30 才看", i2 = c.day.i2;
        if (!rth) out.push(row("I2", px > L.vah ? -1 : px < L.val ? 1 : 0, px > L.vah ? L.vah : px < L.val ? L.val : NaN, "off", m > 690 && m < 1080 ? late : "09:30 開盤位置決定方向"));
        else if (i2.done) out.push(row("I2", i2.dir, i2.dir > 0 ? L.val : L.vah, "done", "今天已經出現過"));
        else if (!i2.dir) out.push(row("I2", 0, NaN, "skip", "開在價值區內，今天不做"));
        else out.push(row("I2", i2.dir, i2.dir > 0 ? L.val : L.vah, i2.cnt ? "armed" : "wait", `等 5 分K 連續 2 根收回價值區（${i2.cnt}/2）`));
        const tr = (dir) => isNaN(vw) ? "" : (dir > 0 ? px > vw : px < vw) ? "" : `；現在在 VWAP ${dir > 0 ? "之下" : "之上"}，逆勢不做`;
        out.push(sweep("前高空", -1, L.pdh, rth && c.day.rth.hi > L.pdh, rth && c.day.ref[0], rth, late, rth ? tr(-1) : ""));
        out.push(sweep("前低多", 1, L.pdl, rth && c.day.rth.lo < L.pdl, rth && c.day.ref[1], rth, late, rth ? tr(1) : ""));
        out.push(sweep("早盤夜低多", 1, rth ? c.onLo : NaN, rth && c.day.rth.lo < c.onLo, rth && c.day.amOn, rth, late, L.vol >= 1.2 ? "；要 ES 同步" : `✗波動 ${isNaN(L.vol) ? "—" : L.vol.toFixed(1)} 倍，不到 1.2 倍`));
        const aOff = "美東 18:05～02:00 才看", used = this.e.day && this.e.day.asia ? "✗今晚已經做過一筆亞洲多" : "；要 ES 同步";
        out.push(sweep("亞洲前低多", 1, L.pdl, asia && c.asLo < L.pdl, asia && c.asia.long, asia, aOff, used));
        out.push(sweep("亞洲VAL多", 1, L.val, asia && c.asLo < L.val, asia && c.asia.val, asia, aOff, used));
        return out;
    }
    snapshot() {
        if (!this.last) return null;
        const e = this.e, c = this.cfg, L = e.levels(), px = this.last.c, con = frontContract(this.today.key), sym = `MNQ${con[0]}${con[2]}`, sz = e.size(L.vol);
        const card = (d) => ({ id: `${d.key}-${d.kind}-${d.ms}`, key: d.key, ms: d.ms, kind: d.kind, dir: d.dir, qty: d.qty, sym, ref: d.ref, tp: d.tp, sl: d.sl, deadline: d.deadline + MIN, take: d.take, halted: d.halted || "", why: d.why, no: d.no, exit: d.exit ?? null, exitMs: d.exitMs || null, result: d.reason || "", pts: d.pts ?? null, usd: d.pnl ?? null });
        const watch = this.watch(), open = e.open.filter((d) => d.key >= e.startKey).map((d) => ({ ...card(d), nowPts: d.dir * (px - d.ref) }));
        const armed = watch.filter((w) => w.state === "armed" && !/不做/.test(w.text)), act = open.filter((d) => !d.halted)[0];
        const head = act ? { side: act.dir, title: act.dir > 0 ? "做多" : "做空", text: `${act.kind}：${act.why}` }
            : e.halted ? { side: 0, title: "停止下單", text: e.halted }
            : armed.length ? { side: 0, lean: armed[0].dir, title: armed[0].dir > 0 ? "準備做多" : "準備做空", text: `${armed[0].kind}：${armed[0].text}` }
            : { side: 0, title: "觀望", text: "還沒有訊號成立，不要進場。" };
        const c1 = e.observed.filter((t) => t.kind === "C1" && t.key >= e.startKey && t.why && t.exitMs);
        return {
            type: "state", barMs: this.last.ms, price: px, contract: "NQ" + con, sym, day: this.today.key, open: isNaN(this.today.open) ? null : this.today.open, plan: this.today.plan, head, watch,
            levels: { vah: L.vah, poc: L.poc, val: L.val, pdh: L.pdh, pdl: L.pdl, onLo: e.nq.onLo, vwap: e.nq.inRth && e.nq.vv > 0 ? e.nq.pv / e.nq.vv : null, vol: L.vol },
            size: { qty: sz.qty, note: sz.note, base: c.baseContracts }, positions: open, today: this.today.log.map(card), trades: this.trades.map(card), halted: e.halted, bars5: this.b5.map((x) => [...x]),
            account: { eq: e.eq, pk: e.pk, startEq: this.start.eq, goal: c.profitGoal, cushion: c.accountCushion, left: c.accountCushion - (e.pk - e.eq), dayUsed: e.day ? e.day.realized : 0, dayLimit: c.accountDailyLoss, startKey: e.startKey },
            c1: { n: c1.length, win: c1.filter((t) => t.pnl > 0).length, usd: c1.reduce((s, t) => s + t.pnl, 0) }
        };
    }
}

// 即時：Yahoo（延遲約 10 分鐘）每分鐘補一次；有本機即時 K 棒時改用即時的
class Runner {
    constructor({ cfg, acct, dir, emit, now = Date.now, fetchBars = yahooFront, bars }) {
        Object.assign(this, { dir, emit, now, fetchBars, bars, a: new Advisor(cfg, acct), q: { NQ: new Map(), ES: new Map() }, at: { NQ: 0, ES: 0 }, rt: { NQ: 0, ES: 0 }, rtFrom: 0, err: "", live: false });
        fs.mkdirSync(dir, { recursive: true });
    }
    file(s) { return path.join(this.dir, `bars_${s}.csv`); }
    cached(s) { return !fs.existsSync(this.file(s)) ? [] : fs.readFileSync(this.file(s), "utf8").trim().split("\n").map((l) => l.split(",").map(Number)).filter((x) => x.length === 6 && x.every(Number.isFinite)).map(([ms, o, h, l, c, v]) => ({ ms, o, h, l, c, v })); }
    async start() {
        const since = this.now() - 45 * 864e5, got = {};
        await Promise.all(SYM.map(async (s) => {
            const old = mergeBars(this.bars ? this.bars[s] : loadRepo(s, since), this.cached(s)).filter((b) => b.ms >= since), from = Math.max(old.length ? old[old.length - 1].ms + MIN : 0, this.now() - 28 * 864e5);
            let add = []; try { add = await this.fetchBars(s, from, this.now()); } catch (e) { this.err = `${s} 行情更新失敗：${e.message}`; }
            this.keep(s, add); got[s] = mergeBars(old, add);
        }));
        if (got.NQ.length < 13000) throw new Error("歷史資料不足 10 個交易日，算不出價位和波動。請確認網路後重新啟動");
        for (const s of SYM) for (const b of got[s]) this.q[s].set(b.ms, b);
        this.drain(true); this.live = true; this.push();
    }
    keep(s, bars) { if (bars.length) fs.appendFileSync(this.file(s), bars.map((b) => [b.ms, b.o, b.h, b.l, b.c, b.v].join(",")).join("\n") + "\n"); }
    async poll() {                                              // 即時 K 棒正常時不用問 Yahoo；剛接上時要先補中間的洞
        if (this.busy || (this.now() - this.rt.NQ < 3 * MIN && this.at.NQ >= this.rtFrom - MIN)) return; this.busy = true;
        try { await Promise.all(SYM.map(async (s) => { const add = (await this.fetchBars(s, this.at[s] + MIN, this.now())).filter((b) => b.ms > this.at[s] && !this.q[s].has(b.ms)); this.keep(s, add); for (const b of add) this.q[s].set(b.ms, b); })); this.err = ""; }
        catch (e) { this.err = `行情更新失敗：${e.message}`; }
        this.busy = false; this.drain(false); this.push();
    }
    onBar(s, b, contract) {
        if (![b.ms, b.o, b.h, b.l, b.c, b.v].every(Number.isFinite) || b.ms % MIN || b.h < b.l || b.c <= 0 || b.ms > this.now()) throw new Error("K 棒格式或時間錯誤");
        const m = /^M?(?:NQ|ES)([HMUZ])(?:20)?(\d\d?)$/.exec(contract), want = frontContract(tradeKey(b.ms));
        if (!m || m[1] !== want[0] || !want.endsWith(m[2])) { this.err = `${s} 送來的合約是 ${contract}，現在主力是 ${want}，已忽略`; this.push(); return; }
        if (b.ms <= this.at[s] || this.q[s].has(b.ms)) return;
        if (!this.rtFrom || this.now() - this.rt[s] > 10 * MIN && s === "NQ") this.rtFrom = b.ms;
        this.rt[s] = this.now(); this.keep(s, [b]); this.q[s].set(b.ms, b); this.drain(false); this.push();
        if (s === "NQ") setTimeout(() => { this.drain(false, b.ms); this.push(); }, 4000).unref();        // ES 4 秒內沒到就不等
    }
    // 依時間處理。即時 K 棒前面有洞（Yahoo 還沒補到）就先等，最多 20 分鐘
    drain(force, upTo = 0) {
        const ks = [...this.q.NQ.keys()].sort((a, b) => a - b), es = [...this.q.ES.keys()].sort((a, b) => a - b), esLast = es.length ? es[es.length - 1] : this.at.ES; let j = 0;
        for (const ms of ks) {
            const gap = this.at.NQ && ms - this.at.NQ > MIN && tradeKey(ms) === tradeKey(this.at.NQ);
            if (!force && gap && ms >= this.rtFrom && this.rtFrom && this.now() - ms < 20 * MIN) break;
            if (!force && esLast < ms && ms > upTo && this.now() - ms < 20 * MIN) break;
            while (j < es.length && es[j] <= ms) { this.a.es(this.q.ES.get(es[j])); this.at.ES = es[j]; this.q.ES.delete(es[j++]); }
            const r = this.a.nq(this.q.NQ.get(ms)); this.q.NQ.delete(ms); this.at.NQ = ms;
            if (this.live) for (const d of r.signals) this.emit({ type: "signal", late: Math.round((this.now() - d.ms) / 1000), kind: d.kind, dir: d.dir, qty: d.qty, ref: d.ref, tp: d.tp, sl: d.sl });
        }
    }
    push() { const s = this.a.snapshot(); if (s) this.emit({ ...s, now: this.now(), mode: this.now() - this.rt.NQ < 3 * MIN && this.at.NQ >= this.rtFrom - MIN ? "realtime" : "delayed", waiting: this.q.NQ.size, err: this.err }); }
}

// 示範：前一天以前的資料暖機，再把指定日從 startM（美東分鐘）逐根播放
async function demo(cfg, key, { speed = 8, startM = 565, emit, bars, sleep = (t) => new Promise((r) => setTimeout(r, t)) }) {
    const lo = Date.UTC(Math.floor(key / 1e4), Math.floor(key / 100) % 100 - 1, key % 100) - 45 * 864e5, a = new Advisor(cfg, { startKey: key });
    const [nq, es] = SYM.map((s) => (bars ? bars[s] : loadRepo(s, lo)).filter((b) => b.ms >= lo && tradeKey(b.ms) <= key)); let j = 0;
    if (!nq.some((b) => tradeKey(b.ms) === key)) throw new Error(`沒有 ${key} 的資料`);
    for (const b of nq) {
        while (j < es.length && es[j].ms <= b.ms) a.es(es[j++]);
        const r = a.nq(b), m = etOf(b.ms).m;
        if (tradeKey(b.ms) !== key || m >= 1080 || m < startM || m > 760) continue;
        emit({ ...a.snapshot(), now: b.ms + MIN, mode: "demo", waiting: 0, err: "" });
        for (const d of r.signals) emit({ type: "signal", late: 0, demo: true, kind: d.kind, dir: d.dir, qty: d.qty, ref: d.ref, tp: d.tp, sl: d.sl });
        if (speed) await sleep(1000 / speed);
    }
}
module.exports = { Advisor, Runner, demo };

if (require.main === module || process.parentPort) (async () => {
    const A = process.argv.slice(2), opt = (n, d) => { const i = A.indexOf("--" + n); return i < 0 ? d : A[i + 1]; }, cfg = require("./config.json");
    const emit = (o) => (process.parentPort ? process.parentPort.postMessage(o) : console.log(JSON.stringify(o)));
    const dir = opt("dir", path.join(__dirname, "state", "advisor")), acct = JSON.parse(opt("account", "{}"));
    if (!acct.startKey) acct.startKey = tradeKey(Date.now());
    if (A.includes("--demo")) { await demo(cfg, +opt("demo"), { speed: +opt("speed", 8), startM: +opt("from", 565), emit }); return emit({ type: "end" }); }
    const r = new Runner({ cfg, acct, dir, emit: A.includes("--once") ? (o) => { r.lastOut = o; } : emit });
    await r.start();
    if (A.includes("--once")) return emit(r.lastOut);
    if (A.includes("--feed")) barServer({ port: +opt("feed"), host: "127.0.0.1", key: process.env.FEED_KEY || (() => { throw new Error("--feed 需要 FEED_KEY"); })(), onBar: (s, b, x) => r.onBar(s, b, x), onError: (e) => { r.err = "即時行情接口：" + e.message; r.push(); } });
    setInterval(() => r.poll(), MIN);
})().catch((e) => { const o = { type: "error", text: e.message }; if (process.parentPort) process.parentPort.postMessage(o); else { console.error(JSON.stringify(o)); process.exitCode = 1; } });
