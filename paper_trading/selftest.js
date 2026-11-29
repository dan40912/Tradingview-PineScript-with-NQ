// Compare the frozen v18 sample with both instrument configurations.
const assert = require("node:assert/strict");
const E = require("./engine.js");
const days = require("./days.json");
let entries = 0, matched = 0, total = 0, micro = 0, reference = 0, skipped = 0;

for (const d of days) {
  const bars = E.decode(d);
  for (const s of d.sig.filter(x => x.plan)) {
    const b = bars.find(x => x.m === s.m);
    if (!b || s.m < 575 || s.m > 900) { skipped++; continue; }
    assert.equal(b.o,s.entry,d.td + " " + s.kind);
    entries++;
    const order = { dir:s.dir, entry:s.entry, entryM:s.m, tp:s.tp, sl:s.sl, tEnd:749, qty:1 };
    const nq = E.runTrade(d,order,"NQ"), mnq = E.runTrade(d,order,"MNQ");
    assert.equal(nq.exitM,s.xm,d.td + " " + s.kind);
    assert.ok(Math.abs(nq.pnl-s.pnl)<.005,d.td + " " + s.kind);
    assert.ok(Math.abs(mnq.pnl-nq.pnl/10)<.00001);
    matched++;
    total += nq.pnl;
    micro += mnq.pnl;
    reference += s.pnl;
  }
}
assert.equal(matched,72);
assert.equal(total,43754);
assert.ok(Math.abs(micro-4375.4)<.00001);
console.log(`進場 ${entries}/72，出場時間和損益 ${matched}/72，亞洲盤略過 ${skipped}。`);
console.log(`NQ +$${total.toLocaleString("en-US")}；v18 +$${reference.toLocaleString("en-US")}；MNQ +$${micro.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2})}（1/10）。`);
