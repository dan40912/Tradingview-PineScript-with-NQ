"use strict";
// 高 RR 撮合：固定 R 倍數、結構停損、移動停利（研究與遊戲自我檢查共用）
const { TICK, snap } = require("../strategy_modules/modules.js");
const COST = 2.4, EXIT_MIN = 955, MAX_TRADES = 2;
const pathOf = x => (x.c >= x.o ? [x.o, x.l, x.h, x.c] : [x.o, x.h, x.l, x.c]);
// ---------- 撮合（含移動停利） ----------
function runExit(D, pos, m0, k0) {
  let prev = pos.entry, best = pos.entry;
  for (let m = m0; m <= EXIT_MIN; m++) {
    const x = D.at.get(m); if (!x) continue;
    const pts = pathOf(x);
    for (let k = m === m0 ? k0 : 0; k < 4; k++) {
      const p = pts[k], gap = k === 0 && m !== m0, lo = Math.min(prev, p), hi = Math.max(prev, p);
      if ((pos.side > 0 ? p <= pos.sl : p >= pos.sl) && (gap || (pos.sl >= lo && pos.sl <= hi))) return { exit: gap ? p : pos.sl, why: pos.trailed ? "移動停利" : "止損", tOut: m };
      if (pos.tp != null && (pos.side > 0 ? p >= pos.tp : p <= pos.tp) && (gap || (pos.tp >= lo && pos.tp <= hi))) return { exit: gap ? p : pos.tp, why: "止盈", tOut: m };
      if (pos.trail) {   // 浮盈到 1R 後，停損跟在最佳價後方 trail 點
        best = pos.side > 0 ? Math.max(best, p) : Math.min(best, p);
        if ((best - pos.entry) * pos.side >= pos.trail) {
          const ns = snap(best - pos.side * pos.trail);
          if (pos.side > 0 ? ns > pos.sl : ns < pos.sl) { pos.sl = ns; pos.trailed = true; }
        }
      }
      prev = p;
    }
    if (m === EXIT_MIN) return { exit: pos.side > 0 ? x.c : x.c + TICK, why: "時間出場", tOut: m };
  }
  const last = [...D.bars].reverse().find(x => x.m <= EXIT_MIN);
  return { exit: pos.side > 0 ? last.c : last.c + TICK, why: "時間出場", tOut: last.m };
}

function levels(entry, side, s, e, D) {
  if (e.type === "struct") {
    if (s.struct == null) return null;
    const risk = (entry - s.struct) * side; if (risk <= 0 || risk > 30) return null;
    return { sl: snap(entry - side * risk), tp: snap(entry + side * risk * e.r) };
  }
  if (e.type === "trail") return { sl: entry - side * e.sl, tp: null, trail: e.sl };
  if (e.type === "atr" || e.type === "split") {   // 第 2 輪：停損＝a × ATR（最少 4 點）
    if (!(D.atr > 0)) return null;
    const d = Math.max(4, snap(e.a * D.atr));
    if (e.type === "split") return { sl: entry - side * d, tp: snap(entry + side * d * 1.5), dist: d };
    return { sl: entry - side * d, tp: snap(entry + side * d * e.r) };
  }
  return { sl: entry - side * e.sl, tp: entry + side * e.sl * e.r };
}

function simulate(D, sigs, e, cost = COST) {
  const trades = []; let freeFrom = -Infinity;
  for (const s of [...sigs].sort((a, b) => (a.type === "mkt" ? a.m : a.from) - (b.type === "mkt" ? b.m : b.from))) {
    if (trades.length >= MAX_TRADES || (trades.length && trades.at(-1).net < 0)) break;
    let entry = null, m0, k0;
    if (s.type === "mkt") { if (s.m <= freeFrom) continue; const x = D.at.get(s.m); if (!x) continue; entry = x.o + (s.side > 0 ? TICK : 0); m0 = s.m; k0 = 1; }
    else {
      if (s.from <= freeFrom) continue;
      for (let m = s.from; m <= s.to && entry == null; m++) {
        const x = D.at.get(m); if (!x) continue; const pts = pathOf(x); let prev = null;
        for (let k = 0; k < 4; k++) { const p = pts[k];
          if (k === 0 && (s.side > 0 ? p <= s.price : p >= s.price)) { entry = p; m0 = m; k0 = 1; break; }
          if (prev != null && s.price >= Math.min(prev, p) && s.price <= Math.max(prev, p)) { entry = s.price; m0 = m; k0 = k; break; }
          prev = p; }
      }
      if (entry == null) continue;
    }
    const lv = levels(entry, s.side, s, e, D); if (!lv) continue;
    let r, pts;
    if (e.type === "split") {   // 一半 1.5R 止盈、一半 1R 後移動停利；損益取平均
      const a = runExit(D, { side: s.side, entry, sl: lv.sl, tp: lv.tp }, m0, k0);
      const b = runExit(D, { side: s.side, entry, sl: lv.sl, tp: null, trail: lv.dist }, m0, k0);
      pts = ((a.exit - entry) + (b.exit - entry)) * s.side / 2;
      r = { exit: (a.exit + b.exit) / 2, why: a.why + "＋" + b.why, tOut: Math.max(a.tOut, b.tOut) };
    } else {
      const pos = { side: s.side, entry, ...lv };
      r = runExit(D, pos, m0, k0); pts = (r.exit - entry) * s.side;
    }
    trades.push({ td: D.td, side: s.side, tIn: m0, entry, tp: lv.tp, sl: lv.sl, pts, net: (pts - cost) * 20, ...r, reason: s.why });
    freeFrom = r.tOut;
  }
  return trades;
}

module.exports = { simulate, COST };
