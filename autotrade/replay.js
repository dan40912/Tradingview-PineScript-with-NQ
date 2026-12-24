// 把歷史 1 分K 逐分鐘餵給引擎。hooks：decision(d)、exit(d)、rthOpen(engine, 09:30 開盤價)
const { Engine, PaperBroker } = require("./engine.js");
const { etOf } = require("./calendar.js");
function replay(cfg, nq, es, hooks = {}, opt = {}) {
    const e = new Engine(cfg); e.startKey = opt.startKey || 0;
    const p = new PaperBroker(e, opt);
    let j = 0;
    for (const b of nq) {
        while (j < es.length && es[j].ms < b.ms) e.closeBar("ES", es[j++]);   // 這一分鐘之前的 ES 都已收盤
        const ds = e.openBar(b.ms, b.o);                                       // 只給開盤價，看不到這根後面
        for (const d of ds) { if (d.take) p.fill(d, d.ref); if (hooks.decision) hooks.decision(d); }
        for (const d of p.onBar(b)) if (hooks.exit) hooks.exit(d);
        e.closeBar("NQ", b);
        if (hooks.rthOpen && etOf(b.ms).m === 570) hooks.rthOpen(e, b.o);   // 假日與方向在這根處理完才確定
    }
    while (j < es.length) e.closeBar("ES", es[j++]);
    return e;
}
module.exports = { replay };
