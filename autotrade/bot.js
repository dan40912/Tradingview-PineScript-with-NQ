// 即時機器人：收到每分鐘 K 棒 → 決策 → 下單 → 時間到平倉。時間由 now() 提供，方便測試。
const fs = require("fs"), path = require("path");
const { Engine, PaperBroker, n0 } = require("./engine.js");
const { etOf, tradeKey, hhmm, dash, frontContract } = require("./calendar.js");
const MIN = 60000;

const tw = (ms) => new Date(ms + 288e5).toISOString().slice(11, 16);
const ticket = (d) => { const c = frontContract(d.key); return `📋 下單票（自己按）\n${d.dir === 1 ? "BUY" : "SELL"} ${d.qty} 口 MNQ${c[0]}${c[2]} 市價（約 ${d.ref}）\nTP ${d.tp}（限價）\nSL ${d.sl}（停損）\n台灣 ${tw(d.deadline + MIN)} 還沒出場就平倉｜台灣 ${tw(d.ms + MIN)} 後才看到就不要追`; };

class Bot {
    constructor({ cfg, broker = null, stateDir, now = Date.now, notify = () => {} }) {
        Object.assign(this, { cfg, broker, now, notify, dir: stateDir });
        fs.mkdirSync(stateDir, { recursive: true });
        this.e = new Engine(cfg); this.p = new PaperBroker(this.e);
        this.q = { NQ: [], ES: [] }; this.last = { NQ: 0, ES: 0 }; this.live = false; this.wrong = {};
        this.st = { position: null, streak: 0, cum10: 0, halted: "", eq: 0, pk: 0 };
        const f = path.join(stateDir, "state.json");
        if (fs.existsSync(f)) this.st = JSON.parse(fs.readFileSync(f, "utf8"));
    }
    save() {
        Object.assign(this.st, { streak: this.e.streak, cum10: this.e.cum10, halted: this.e.halted, eq: this.e.eq, pk: this.e.pk });
        const f = path.join(this.dir, "state.json"); fs.writeFileSync(f + ".tmp", JSON.stringify(this.st, null, 1)); fs.renameSync(f + ".tmp", f);
    }
    say(s) {
        const line = `${dash(tradeKey(this.now()))} ${hhmm(this.now())} ET｜${s}`;
        fs.appendFileSync(path.join(this.dir, "log.txt"), line + "\n"); this.notify(line);
    }
    flag(n) { return fs.existsSync(path.join(this.dir, n)); }

    // 歷史資料暖機：算出價值區、波動、VWAP；過去的訊號不下單
    warm(nq, es) {
        let j = 0;
        for (const b of nq) {
            while (j < es.length && es[j].ms <= b.ms) this.e.closeBar("ES", es[j++]);
            this.minute(b);
        }
        while (j < es.length) this.e.closeBar("ES", es[j++]);
        this.last.NQ = nq.length ? nq[nq.length - 1].ms : 0; this.last.ES = es.length ? es[es.length - 1].ms : 0;
        Object.assign(this.e, { streak: this.st.streak, cum10: this.st.cum10, halted: this.st.halted, eq: this.st.eq || 0, pk: this.st.pk || 0 });   // 停機狀態用存檔的
        this.live = true;
    }

    // 收到一根已收盤的 1 分K。回傳可以處理的 NQ K 棒（ES 同一分鐘到齊才處理；force＝不等 ES）
    async onBar(sym, b, contract) {
        if (![b.ms, b.o, b.h, b.l, b.c, b.v].every(Number.isFinite) || b.ms % MIN || b.h < b.l || b.c <= 0) throw new Error("K 棒格式錯誤");
        if (b.ms > this.now()) throw new Error("K 棒時間在未來");
        if (b.ms <= this.last[sym]) return;
        this.last[sym] = b.ms; this.q[sym].push(b);
        if (contract) {
            const m = /^M?(?:NQ|ES)([HMUZ])(?:20)?(\d\d?)$/.exec(contract), want = frontContract(tradeKey(b.ms));
            const ok = !!m && m[1] === want[0] && want.endsWith(m[2]);
            if (!ok && !this.wrong[sym]) this.say(`⚠️ ${sym} 圖表是 ${contract}，現在主力是 ${want}：不下單，請換圖表重建快訊`);
            this.wrong[sym] = !ok;
        }
        await this.drain(false);
    }
    drain(force) { return (this.chain = (this.chain || Promise.resolve()).then(() => this._drain(force))); }
    async _drain(force) {
        while (this.q.NQ.length && (force || this.last.ES >= this.q.NQ[0].ms)) {
            const b = this.q.NQ.shift();
            while (this.q.ES.length && this.q.ES[0].ms <= b.ms) this.e.closeBar("ES", this.q.ES.shift());
            for (const d of this.minute(b)) await this.act(d);
            this.save();
        }
    }
    // 一分鐘：先結算持倉，再更新指標，再判斷下一分鐘要不要進場
    minute(b) {
        const done = this.p.onBar(b); this.e.closeBar("NQ", b);
        if (this.live) {
            for (const d of done) this.say(`紙上結果 ${d.kind} ${d.reason} ${d.exit}（${d.qty} 口 ${d.pnl >= 0 ? "+" : "−"}$${n0(Math.abs(d.pnl))}）${this.e.halted && !d.halted ? `｜⛔ 停機：${this.e.halted}，確認後執行 node autotrade/live.js --resume` : ""}`);
            if (etOf(b.ms).m === 570) this.say("開盤判斷：" + this.e.dayPlan(b.o));
        }
        const ds = this.e.openBar(b.ms + MIN, b.c);        // 用剛收盤的價格當參考價
        for (const d of ds) if (d.take) this.p.fill(d, d.ref);
        return this.live ? ds : [];
    }
    async act(d) {
        this.say(`${d.kind} → ${d.text}`);
        if (!d.take) return;
        const age = (this.now() - d.ms) / 1000;
        const block = d.halted ? `已停機（${d.halted}）` : this.flag("STOP") ? "有 STOP 檔" : age > this.cfg.maxSignalAgeSec ? `訊號晚了 ${Math.round(age)} 秒（行情延遲？）`
            : this.wrong.NQ || this.wrong.ES ? "圖表合約不是主力" : this.st.position ? "上一筆還沒確認平倉" : "";
        if (block) return this.say(`沒有送單：${block}`);
        if (!this.broker) return this.say(ticket(d));      // 沒接券商：送出可以照著按的下單票
        const sym = this.broker.symbol(d.key);
        try {
            if (await this.broker.anyPosition()) return this.say("沒有送單：帳戶裡已經有部位");
            this.st.position = { sym, deadline: d.deadline, sentAt: this.now(), kind: d.kind, qty: d.qty }; this.save();   // 先存檔再送：就算當機，重開後仍會到時間平倉
            const id = await this.broker.enter(d, sym);
            this.say(`✅ 已送單 #${id}：${d.dir === 1 ? "買" : "賣"} ${d.qty} 口 ${sym}，券商端 OCO TP ${d.tp}／SL ${d.sl}`);
        } catch (err) { this.say(`❌ 送單失敗：${err.message}。不重送；會繼續檢查帳戶有沒有部位`); }
    }
    // 每 5 秒：時間到平倉、確認部位（不靠行情，只看時鐘）
    async tick() {
        if (this.busy || !this.broker) return; this.busy = true;
        try {
            const P = this.st.position;
            if (this.flag("FLATTEN")) {
                const s = P ? P.sym : this.broker.symbol(tradeKey(this.now()));
                await this.broker.flatten(s);
                if (!(await this.broker.position(s)) && !(await this.broker.working(s)).length) { fs.unlinkSync(path.join(this.dir, "FLATTEN")); this.st.position = null; this.save(); this.say("已手動全部平倉"); }
            } else if (P) {
                const pos = await this.broker.position(P.sym);
                if (this.now() >= P.deadline + MIN) {
                    if (!P.told) { this.say(`⏱ ${P.kind} 時間到，平倉`); P.told = true; }
                    if (pos || (await this.broker.working(P.sym)).length) await this.broker.flatten(P.sym);
                    else { this.st.position = null; this.save(); this.say("帳戶已空手"); }
                } else if (!pos && this.now() - P.sentAt > 15000) {
                    // 空手：TP 或 SL 已成交（或沒進場）。清掉殘單後才算結束
                    if ((await this.broker.working(P.sym)).length) await this.broker.flatten(P.sym);
                    else { this.st.position = null; this.save(); this.say(`${P.kind} 已出場，帳戶空手`); }
                }
            }
            this.err = 0;
        } catch (err) { if ((this.err = (this.err || 0) + 1) % 12 === 1) this.say(`❌ 券商連線問題：${err.message}`); }
        finally { this.busy = false; }
    }
}
module.exports = { Bot };
