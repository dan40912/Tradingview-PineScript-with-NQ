// 撮合：市價／限價進場、止盈止損、時間出場；一次一筆、一天最多 2 筆、虧損後當天停
"use strict";
const { TICK, snap } = require("./modules.js");
const COST = 2.4, EXIT_MIN = 955, MAX_TRADES = 2;
const pathOf = x => (x.c >= x.o ? [x.o, x.l, x.h, x.c] : [x.o, x.h, x.l, x.c]);

// 從 (minute, pointIndex) 之後開始檢查出場
function runExit(D, pos, m0, k0) {
  let prev = pos.entry;
  for (let m = m0; m <= EXIT_MIN; m++) {
    const x = D.at.get(m); if (!x) continue;
    const pts = pathOf(x);
    for (let k = m === m0 ? k0 : 0; k < 4; k++) {
      const p = pts[k], gap = k === 0 && m !== m0;
      const lo = Math.min(prev, p), hi = Math.max(prev, p);
      const slHit = pos.side > 0 ? p <= pos.sl : p >= pos.sl, tpHit = pos.side > 0 ? p >= pos.tp : p <= pos.tp;
      if (slHit && (gap || (pos.sl >= lo && pos.sl <= hi))) return { exit: gap ? p : pos.sl, why: "止損", tOut: m };
      if (tpHit && (gap || (pos.tp >= lo && pos.tp <= hi))) return { exit: gap ? p : pos.tp, why: "止盈", tOut: m };
      prev = p;
    }
    if (m === EXIT_MIN) return { exit: pos.side > 0 ? x.c : x.c + TICK, why: "時間出場", tOut: m };
  }
  const last = [...D.bars].reverse().find(x => x.m <= EXIT_MIN);
  return { exit: pos.side > 0 ? last.c : last.c + TICK, why: "時間出場", tOut: last.m };
}

// exit：{ tp, sl } 固定點數，或 { struct: true, r } 結構停損＋r 倍風險止盈
function levels(entry, side, s, exit) {
  if (exit.struct) {
    if (s.struct == null) return null;
    let risk = (entry - s.struct) * side; if (risk <= 0) return null;
    risk = Math.min(risk, 80);
    return { sl: snap(entry - side * risk), tp: snap(entry + side * risk * exit.r), risk };
  }
  return { sl: entry - side * exit.sl, tp: entry + side * exit.tp, risk: exit.sl };
}

function simulate(D, sigs, exit) {
  const trades = []; let freeFrom = -Infinity;
  for (const s of [...sigs].sort((a, b) => (a.type === "mkt" ? a.m : a.from) - (b.type === "mkt" ? b.m : b.from))) {
    if (trades.length >= MAX_TRADES || (trades.length && trades.at(-1).net < 0)) break;
    let entry = null, m0, k0;
    if (s.type === "mkt") {
      if (s.m <= freeFrom) continue;
      const x = D.at.get(s.m); if (!x) continue;
      entry = x.o + (s.side > 0 ? TICK : 0); m0 = s.m; k0 = 1;
    } else {
      if (s.from <= freeFrom) continue;
      for (let m = s.from; m <= s.to && entry == null; m++) {
        const x = D.at.get(m); if (!x) continue;
        const pts = pathOf(x); let prev = null;
        for (let k = 0; k < 4; k++) {
          const p = pts[k];
          if (k === 0 && (s.side > 0 ? p <= s.price : p >= s.price)) { entry = p; m0 = m; k0 = 1; break; }
          if (prev != null && s.price >= Math.min(prev, p) && s.price <= Math.max(prev, p)) { entry = s.price; m0 = m; k0 = k; break; }
          prev = p;
        }
      }
      if (entry == null) continue;
    }
    const lv = levels(entry, s.side, s, exit); if (!lv) continue;
    const pos = { side: s.side, entry, ...lv };
    const r = runExit(D, pos, m0, k0);
    const pts = (r.exit - entry) * s.side, net = (pts - COST) * 20;
    trades.push({ td: D.td, mod: s.mod, side: s.side, tIn: m0, entry, tp: pos.tp, sl: pos.sl, ...r, pts, net, reason: s.why });
    freeFrom = r.tOut;
  }
  return trades;
}

module.exports = { simulate, COST };
