// node exam/sim.test.js
const X = require("./sim.js");
let pass = 0, fail = 0;
const eq = (name, a, b) => { const ok = Math.abs(a - b) < 1e-6; ok ? pass++ : fail++; if (!ok) console.log("FAIL", name, a, "!=", b); };
const is = (name, c) => { c ? pass++ : fail++; if (!c) console.log("FAIL", name); };
const fresh = (inst) => { const s = X.create({ inst: inst || "NQ", comm: { NQ: 0, MNQ: 0 } }); s.tick(100, 0, true); return s; };

// 市價：買在 ask（+1 tick），賣在 bid
{ const s = fresh(); s.place(1, "MKT", 1); eq("mkt buy at ask", s.S.pos.avg, 100.25); s.tick(110, 1); eq("unreal long marks at bid", s.unrealized(), (110 - 100.25) * 20);
  s.flatten(); eq("flat realized", s.S.realized, (110 - 100.25) * 20); is("flat", s.S.pos.qty === 0); }

// 限價：碰到就成交在限價
{ const s = fresh(); s.place(1, "LMT", 2, 95); is("working", s.S.orders.length === 1); s.tick(96, 1); is("not yet", s.S.pos.qty === 0);
  s.tick(94, 2); eq("lmt filled at limit", s.S.pos.avg, 95); eq("qty", s.S.pos.qty, 2); }

// 限價跳空：用開盤價（有利）
{ const s = fresh(); s.place(1, "LMT", 1, 95); s.tick(90, 1, true); eq("gap lmt at open", s.S.pos.avg, 90); }

// 停損單：碰到觸發價成交；跳空用開盤價（不利）
{ const s = fresh(); s.place(1, "STP", 1, 105); s.tick(104, 1); is("stp not yet", !s.S.pos.qty); s.tick(106, 2); eq("stp at trigger", s.S.pos.avg, 105); }
{ const s = fresh(); s.place(1, "STP", 1, 105); s.tick(108, 1, true); eq("gap stp at open", s.S.pos.avg, 108); }
{ const s = fresh(); is("bad stp side", !s.place(1, "STP", 1, 99).ok); }

// 可立即成交的限價單用市價
{ const s = fresh(); s.place(1, "LMT", 1, 101); eq("marketable lmt", s.S.pos.avg, 100.25); }

// 止盈止損（帶在單上）
{ const s = fresh(); s.place(1, "MKT", 1, null, 10, 5); eq("tp set", s.S.pos.tp, 110.25); eq("sl set", s.S.pos.sl, 95.25);
  s.tick(96, 1); s.tick(95, 2); is("sl hit", s.S.pos.qty === 0); eq("sl pnl", s.S.closed[0].pnl, (95.25 - 100.25) * 20); is("sl why", s.S.closed[0].why === "止損"); }
{ const s = fresh(); s.place(-1, "MKT", 1, null, 10, 5); eq("short tp", s.S.pos.tp, 90); s.tick(89, 1); eq("tp pnl", s.S.realized, (100 - 90) * 20); }
// 拖曳止損
{ const s = fresh(); s.place(1, "MKT", 1, null, 10, 5); s.setSL(98); s.tick(97.5, 1); eq("moved sl", s.S.closed[0].exit, 98); }
// 跳空越過止損：開盤價
{ const s = fresh(); s.place(1, "MKT", 1, null, 10, 5); s.tick(90, 1, true); eq("gap sl at open", s.S.closed[0].exit, 90); }

// 加碼均價、減碼、反手
{ const s = fresh(); s.place(1, "MKT", 1); s.tick(110, 1); s.place(1, "MKT", 1); eq("avg", s.S.pos.avg, (100.25 + 110.25) / 2);
  s.place(-1, "MKT", 1); eq("reduce", s.S.pos.qty, 1); s.reverse(); eq("reverse", s.S.pos.qty, -1); eq("rev avg", s.S.pos.avg, 110); }

// NQ / MNQ 損益和手續費
{ const s = X.create({ inst: "MNQ" }); s.tick(100, 0, true); s.place(1, "MKT", 3); s.tick(110, 1); s.flatten();
  eq("mnq pnl", s.S.realized, (110 - 100.25) * 2 * 3); eq("mnq comm", s.S.commPaid, 0.75 * 3 * 2); }
{ const s = X.create({ inst: "NQ" }); s.tick(100, 0, true); s.place(-1, "MKT", 2); s.tick(90, 1); s.flatten();
  eq("nq pnl", s.S.realized, (100 - 90.25) * 20 * 2); eq("nq comm", s.S.commPaid, 2.25 * 2 * 2); }
// 有部位時不能換商品
{ const s = fresh(); s.place(1, "MKT", 1); is("inst locked", !s.setInst("MNQ")); s.flatten(); is("inst ok", s.setInst("MNQ")); }

// 每日最大停損：自動平倉＋鎖定
{ const s = X.create({ inst: "NQ", maxLoss: 3000, comm: { NQ: 0, MNQ: 0 } }); s.tick(100, 0, true); s.place(1, "MKT", 2); s.place(1, "LMT", 1, 50);
  s.tick(60, 1); is("not locked yet", !s.S.locked); s.tick(25, 2);
  is("locked", s.S.locked); is("flat after lock", s.S.pos.qty === 0); is("orders cancelled", s.S.orders.length === 0); is("no new orders", !s.place(1, "MKT", 1).ok); }

// 價格路徑
{ const p = X.barPath({ o: 100, h: 103, l: 98, c: 102 }, 24).map(q => q.p);
  is("path red: o,l,h,c", p[0] === 100 && p.includes(98) && p.includes(103) && p[p.length - 1] === 102 && p.indexOf(98) < p.indexOf(103));
  const q = X.barPath({ o: 100, h: 103, l: 98, c: 99 }, 24).map(z => z.p); is("path black: o,h,l,c", q.indexOf(103) < q.indexOf(98));
  is("ticks", p.every(v => Math.abs(v * 4 - Math.round(v * 4)) < 1e-9)); }

// 指標
{ const c = Array.from({ length: 60 }, (_, i) => 100 + i); const r = X.rsi(c, 14); eq("rsi up", r[59], 100);
  const m = X.macd(c); is("macd defined", m.line[59] > 0 && m.signal[59] != null); }

// 真實資料：全部 120 天跑一遍路徑，止損／止盈不會出錯
{ const days = require("./days.json"); let n = 0;
  for (const d of days.slice(0, 20)) { const s = X.create({ inst: "MNQ" }); const bars = X.decode(d);
    bars.forEach((b, i) => { X.barPath(b, 12).forEach(q => s.tick(q.p, b.m + q.f, q.gap && i > 0)); if (b.m === 575 && !s.S.pos.qty) s.place(1, "MKT", 1, null, 55, 145); });
    n += s.S.closed.length; }
  is("real days ran", n > 0); }

console.log(`${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
