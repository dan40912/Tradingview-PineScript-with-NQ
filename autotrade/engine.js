// 決策引擎：NQ、ES 各跑一份指標，加上 ES 同步確認、風控、口數，輸出「做／不做＋理由＋TP／SL」。
// 模擬和實盤用同一個引擎；差別只在 K 棒從哪裡來、單送到哪裡去。
//   closeBar(sym, bar)  一根 1 分K 收盤（同一分鐘先給 ES 再給 NQ）
//   openBar(ms, price)  NQ 新的一分鐘開始 → 回傳這一分鐘的決策陣列
const path = require("path");
const ind = require(path.join(__dirname, "..", "tradovate", "NQ_順勢多點_Tradovate.js"));
const { etOf, tradeKey, hhmm, isRoll } = require("./calendar.js");

const ES_KINDS = ["亞洲前低多", "亞洲VAL多", "早盤夜低多"];
const ASIA = ["亞洲前低多", "亞洲VAL多"];
const n0 = (x) => (isNaN(x) ? "—" : Math.round(x).toLocaleString("en-US"));
const n2 = (x) => x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function makeCalc(isES, shock) {
    const c = new ind.calculator();
    c.props = {};
    for (const [k, p] of Object.entries(ind.params)) c.props[k] = p.def;
    c.props.swanTh = shock;
    c.isES = isES;
    c.init();
    return c;
}
const asBar = (b) => ({ timestamp: () => new Date(b.ms), open: () => b.o, high: () => b.h, low: () => b.l, close: () => b.c, volume: () => b.v });

class Engine {
    constructor(cfg) {
        this.cfg = cfg;
        this.nq = makeCalc(false, cfg.shockPoints); this.es = makeCalc(true, cfg.shockPoints);
        this.iN = 0; this.iE = 0; this.seen = 0; this.id = 0;
        this.open = [];                       // 持倉中的單
        this.day = null;                      // { key, realized10, asia, overnight, badData }
        this.streak = 0; this.cum10 = 0; this.halted = "";
        this.eq = 0; this.pk = 0;             // 上線設定的累計損益與最高點（決定口數）
        this.startKey = 0;                    // 這天以前的單不算進口數與停機
        this.observed = [];                   // 指標自己的紀錄（第二層紙上、I2 單獨統計用）
    }
    rollDayState(ms) {
        const k = tradeKey(ms);
        if (!this.day || this.day.key !== k) this.day = { key: k, realized10: 0, realized: 0, asia: false, overnight: 0, badData: false };
    }
    // 上一個美股盤中時段缺的根數
    missingRth() { const r = this.rth; return !r ? 0 : r.key !== this.day.key ? r.last - 570 + 1 - r.n : this.prevMissing || 0; }
    levels() { const l = this.nq.lv; return { val: l.val, poc: l.poc, vah: l.vah, pdh: l.pdh, pdl: l.pdl, vol: this.nq.adr10() / 255.2 }; }

    closeBar(sym, b) {
        if (sym === "ES") { this.es.cur = this.iE; this.es.step(asBar(b), this.iE); this.iE += 1; this.es.gfx = {}; return; }
        this.rollDayState(b.ms);
        const m = etOf(b.ms).m;
        if (m >= 1080 || m < 570) this.day.overnight += 1;
        if (m >= 570 && m <= 959) {            // 美股盤中缺幾根：決定下一個交易日的價位可不可靠
            if (!this.rth || this.rth.key !== this.day.key) this.prevMissing = this.missingRth();
            if (!this.rth || this.rth.key !== this.day.key) this.rth = { key: this.day.key, n: 0, first: m, last: m };
            this.rth.n += 1; this.rth.last = m;
        }
        this.nq.cur = this.iN; this.nq.step(asBar(b), this.iN); this.iN += 1; this.nq.gfx = {};
    }

    openBar(ms, price) {
        this.rollDayState(ms);
        const m = etOf(ms).m;
        if (m === 570) this.day.badData = this.day.overnight < this.cfg.minOvernightBars;
        const px = { ms, o: price, h: price, l: price, c: price, v: 0 };
        this.nq.enterPending(asBar(px), this.iN);
        const out = [];
        while (this.seen < this.nq.log.length) {
            const t = this.nq.log[this.seen++];
            t.key = this.day.key; this.observed.push(t);
            if (t.tier === 1 || ES_KINDS.includes(t.kind)) out.push(this.decide(t, ms, price));
        }
        return out;
    }

    // 口數＝基準 ÷ 波動倍數（1～3），離高點回撤超過緩衝 1/3 減半、2/3 再減半，最少 1 口
    size(vol) {
        const c = this.cfg, v = Math.min(3, Math.max(1, vol || 1)), u = (this.pk - this.eq) / c.accountCushion;
        const cut = u > 2 / 3 ? 0.25 : u > 1 / 3 ? 0.5 : 1, qty = Math.max(1, Math.round(c.baseContracts / v * cut));
        const note = [v > 1.05 ? `波動 ${v.toFixed(1)} 倍` : "", cut < 1 ? `回撤 $${n0(this.pk - this.eq)}` : ""].filter(Boolean).join("、");
        return { qty, note: note && qty < c.baseContracts ? `（${note}，減碼）` : "" };
    }
    decide(t, ms, price) {
        const c = this.cfg, L = this.levels(), dir = t.dir, vol = L.vol, no = [], yes = [];
        const vw = this.nq.vv > 0 ? this.nq.pv / this.nq.vv : NaN;
        // ---- 為什麼考慮這一筆 ----
        const side = dir === 1 ? "多" : "空";
        if (t.kind === "I2") yes.push(dir === 1 ? `開在價值區下方，連續 2 根 5 分K 收回 VAL ${n0(L.val)} 之上` : `開在價值區上方，連續 2 根 5 分K 收回 VAH ${n0(L.vah)} 之下`);
        if (t.kind === "前高空") yes.push(`突破前日高 ${n0(L.pdh)} 後 5 分K 收回`);
        if (t.kind === "前低多" || t.kind === "亞洲前低多") yes.push(`跌破前日低 ${n0(L.pdl)} 後 5 分K 收回`);
        if (t.kind === "亞洲VAL多") yes.push(`亞洲盤跌破 VAL ${n0(L.val)} 後 5 分K 收回`);
        if (t.kind === "早盤夜低多") yes.push(`跌破夜盤低 ${n0(this.nq.onLo)} 後 5 分K 收回`);
        // ---- 訊號條件 ----
        if (t.kind === "前高空" || t.kind === "前低多") {
            const withTrend = dir === 1 ? price > vw : price < vw;
            (withTrend ? yes : no).push(`價格在 VWAP ${n0(vw)} ${price > vw ? "之上" : "之下"}（${withTrend ? "順勢" : "逆勢"}）`);
        }
        if (ES_KINDS.includes(t.kind)) {
            const ok = this.es.log.some((e) => e.kind === "ES確認" + t.kind && e.entryMs <= ms && tradeKey(e.entryMs) === this.day.key);
            (ok ? yes : no).push(ok ? "ES 同步確認" : "ES 沒有同步");
        }
        if (t.kind === "早盤夜低多" && !(vol >= 1.2)) no.push(`波動 ${isNaN(vol) ? "—" : vol.toFixed(1)} 倍，不到 1.2 倍`);
        // ---- 風控 ----
        if (!no.length) {
            const shock = this.nq.shock(ms);
            if (isRoll(this.day.key)) no.push("換月日，前一日價位不同合約");
            else if (this.day.badData) no.push(`夜盤資料只有 ${this.day.overnight} 根，價位不可靠`);
            else if (this.missingRth() > c.maxMissingRthBars) no.push(`前一日盤中缺 ${this.missingRth()} 根 1 分K，價位不可靠`);
            else if (ASIA.includes(t.kind) && this.day.asia) no.push("今晚已經做過一筆亞洲多");
            else if (shock >= c.shockPoints) no.push(`30 分鐘內暴衝 ${n0(shock)} 點`);
            else if (this.day.realized10 - 2948 * (this.open.length + 1) < -c.dailyLossLimitPer10)
                no.push(this.open.length ? "已有持倉，再輸一筆會超過每日上限" : `今天已實現 ${n0(this.day.realized10)}（10 口計），再輸一筆會超過每日上限`);
        }
        const take = no.length === 0, sz = this.size(vol), worst = sz.qty * (c.slPoints * 2 + c.costPerContract);
        const thin = !this.halted && c.accountCushion - (this.pk - this.eq) < worst * 1.5 ? "帳戶緩衝快用完"
            : !this.halted && this.day.realized - this.open.reduce((s, x) => s + x.qty * (c.slPoints * 2 + c.costPerContract), 0) - worst < -c.accountDailyLoss * 0.9 ? "再輸一筆會接近單日強平線" : "";
        const d = {
            id: ++this.id, key: this.day.key, ms, time: (etOf(ms).m >= 1080 ? "前晚 " : "") + hhmm(ms), kind: t.kind, dir, side, ref: price,
            tp: price + dir * c.tpPoints, sl: price - dir * c.slPoints,
            deadline: this.deadline(ms, ASIA.includes(t.kind)), take, why: yes.join("；"), no: no.join("；"),
            vol: isNaN(vol) ? null : +vol.toFixed(2), qty: sz.qty, halted: this.halted || thin
        };
        d.text = take
            ? `做${side} ${n2(price)}｜TP ${n2(d.tp)}｜SL ${n2(d.sl)}｜${hhmm(d.deadline)} 前沒結果就平倉｜${d.qty} 口 MNQ${sz.note}｜理由：${d.why}`
            : `不做${side}｜看到：${d.why || "—"}｜不做的原因：${d.no}`;
        if (take) { this.open.push(d); if (ASIA.includes(t.kind)) this.day.asia = true; }
        return d;
    }
    // 最後一根的開始時間：美盤 12:29、亞洲 02:59（這根收盤時平倉）
    deadline(ms, asia) {
        const m = etOf(ms).m, end = asia ? 179 : 749;
        return ms + (((end - m) % 1440 + 1440) % 1440) * 60000;
    }

    // 出場回報：更新每日風險與停機條件
    closed(d, exitPrice, reason, ms) {
        this.open = this.open.filter((x) => x !== d);
        const pts = d.dir * (exitPrice - d.entry);
        Object.assign(d, { exit: exitPrice, reason, exitMs: ms, pts, pnl10: pts * 20 - this.cfg.costPerContract * 10 });
        d.pnl = d.pnl10 / 10 * d.qty;
        if (this.day && this.day.key === d.key) { this.day.realized10 += d.pnl10; if (!d.halted) this.day.realized += d.pnl; }
        if (d.halted || d.key < this.startKey) return;                 // 停機後只剩紙上，不再累計
        this.streak = reason === "止損" ? this.streak + 1 : 0; this.cum10 += d.pnl10;
        this.pk = Math.max(this.pk, this.eq + (d.mfe || 0) * 2 * d.qty);   // 最高點含持倉中的浮盈（較嚴格）
        this.eq += d.pnl; this.pk = Math.max(this.pk, this.eq);
        if (this.eq >= this.cfg.profitGoal) this.halted = `已達標 +$${n0(this.eq)}，可以出金`;
        else if (this.streak >= this.cfg.haltConsecutiveStops) this.halted = `連續 ${this.streak} 筆止損`;
        else if (this.cum10 <= -this.cfg.haltCumLossPer10) this.halted = `累計虧損 ${n0(this.cum10)}（10 口計）`;
    }

    // 09:30 的當日判斷（在 openBar 之後呼叫）
    dayPlan(open) {
        const L = this.levels(), d = this.nq.day, k = this.day.key, s = [];
        if (isRoll(k)) return "換月日：前一日價位是舊合約的，今天不做。";
        if (!d || !d.rth) return "美股休市（期貨提早收盤），今天不做。";
        if (this.day.badData) return `夜盤資料只有 ${this.day.overnight} 根（資料來源缺漏），價位不可靠，今天不做。`;
        if (this.prevMissing > this.cfg.maxMissingRthBars) return `前一日盤中缺 ${this.prevMissing} 根 1 分K，價位不可靠，今天不做。`;
        const dist = open > L.vah ? open - L.vah : L.val - open;
        s.push(open > L.vah ? `開在價值區上方 ${n0(dist)} 點 → I2 只找空，等收回 ${n0(L.vah)} 之下` : open < L.val ? `開在價值區下方 ${n0(dist)} 點 → I2 只找多，等收回 ${n0(L.val)} 之上` : "開在價值區內 → I2 不做");
        s.push(open > L.pdh ? "已在前日高之上，注意假突破收回做空" : open < L.pdl ? "已在前日低之下，注意破底翻做多" : `前日高 ${n0(L.pdh)}、低 ${n0(L.pdl)} 被掃過再收回才動作`);
        const z = this.size(L.vol); s.push(`今天口數 ${z.qty} 口${z.note}`);
        return s.join("；") + "。";
    }
}

// 紙上成交：掛著的 OCO（TP＋SL），同一分鐘都碰到算 SL
class PaperBroker {
    constructor(engine, opt = {}) { this.e = engine; this.gapFill = opt.gapFill !== false; }
    fill(d, price) { d.entry = price; d.entryMs = d.ms; d.mae = 0; d.mfe = 0; }
    onBar(b) {
        const done = [];
        for (const d of [...this.e.open]) {
            if (b.ms < d.entryMs) continue;
            const L = d.dir === 1; let x = NaN, why = "";
            if (b.ms > d.deadline) { x = b.o; why = "時間到"; }                    // 缺最後一根 → 下一根開盤平倉
            else if (L ? b.l <= d.sl : b.h >= d.sl) { const gap = b.ms > d.entryMs && (L ? b.o < d.sl : b.o > d.sl); x = this.gapFill && gap ? b.o : d.sl; why = "止損"; }
            else if (L ? b.h >= d.tp : b.l <= d.tp) { x = d.tp; why = "止盈"; }
            else if (b.ms === d.deadline) { x = b.c; why = "時間到"; }
            d.mae = Math.max(d.mae, L ? d.entry - b.l : b.h - d.entry);
            d.mfe = Math.min(this.e.cfg.tpPoints, Math.max(d.mfe, L ? b.h - d.entry : d.entry - b.l));
            if (why) { this.e.closed(d, x, why, b.ms); done.push(d); }
        }
        return done;
    }
}
module.exports = { Engine, PaperBroker, n0, n2 };
