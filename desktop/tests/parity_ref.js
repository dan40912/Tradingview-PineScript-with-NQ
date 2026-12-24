// 產生對帳用的參考檔：node tests/parity_ref.js > ref.json
const { Advisor } = require("../../autotrade/advisor.js"), { loadRepo } = require("../../autotrade/data.js"), { etOf, hhmm } = require("../../autotrade/calendar.js"), cfg = require("../../autotrade/config.json");
const nq = loadRepo("NQ"), es = loadRepo("ES"), a = new Advisor(cfg, {}), shots = [], decisions = []; let j = 0, plans = 0;
nq.forEach((b, i) => {
    while (j < es.length && es[j].ms <= b.ms) a.es(es[j++]);
    if (a.e.halted) Object.assign(a.e, { halted: "", streak: 0, cum10: 0 });
    a.nq(b);
    const m = etOf(b.ms).m;
    if (i > 20000 && (i % 397 === 0 || (m >= 570 && m <= 690 && i % 41 === 0))) { const s = a.snapshot(); delete s.type; delete s.bars5; s.trades = s.trades.slice(-5); shots.push(s); }
    if (m === 1000) { if (a.today.plan) plans++; decisions.push(...a.snapshot().today.map((c) => [c.key, hhmm(c.ms), c.kind, c.dir, c.take, c.ref, c.qty, c.why, c.no, c.exit, c.result, c.usd])); }
});
console.log(JSON.stringify({ bars: nq.length, shots, decisions, plans }));
