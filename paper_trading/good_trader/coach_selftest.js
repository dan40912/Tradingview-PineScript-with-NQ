// 教練自我檢查：把 120 天逐分鐘回放一次，讓教練自動下單，
// 穩健策略：用一份獨立寫法的 I2 v1 規則逐筆核對進場時間、方向、價格、止盈止損與出場。
// 高頻策略：和 research/coach_winrate/fastsim.js（另一份寫法）逐筆核對每天每一筆。
// 執行：node coach_selftest.js
"use strict";
const fs = require("fs"), path = require("path");
const X = require("./sim.js");
globalThis.ExamSim = X;
new Function(fs.readFileSync(path.join(__dirname, "portfolio.js"), "utf8"))();
const ValueCoach = require("./value-coach.js");
const AutoCoach = require("./auto-coach.js");
const RRCoach = require("./rr-coach.js");
const meta = (() => { const w = {}; new Function("window", fs.readFileSync(path.join(__dirname, "coach-metadata.js"), "utf8"))(w); return w; })();
const days = JSON.parse(fs.readFileSync(path.join(__dirname, "days.json"), "utf8")).map(d => ({ ...d, sameContract: meta.CoachContracts[d.td] ?? null, atr: meta.CoachATR[d.td] }));
const COMM = { NQ: 2.25, MNQ: 0.75 }, RISK = 3000;

function runCoach(day, ruleKey) {
  const R = AutoCoach.RULES[ruleKey || "i2"];
  const bars = X.decode(day);
  const sim = X.create({ inst: "NQ", maxLoss: RISK, comm: { ...COMM } });
  const coach = AutoCoach.create({
    sim, comm: () => COMM, onAction() {}, rule: () => R,
    remaining: () => Math.max(0, RISK + Math.min(0, sim.dayPnl())),
    evaluate(minute, opts) {
      const visible = bars.filter(b => b.m < minute);
      const cur = bars.find(b => b.m === minute); if (cur) visible.push({ m: cur.m, o: cur.o });
      return (opts && opts.kind === "c1" ? RRCoach : ValueCoach).evaluate(day, visible, minute - 1, opts);
    },
  });
  let i = bars.findIndex(b => b.m >= 570);
  sim.tick(bars[i - 1].c, bars[i - 1].m + .999, true);
  for (; i < bars.length && bars[i].m <= R.exitMinute + 1; i++) {
    const b = bars[i];
    sim.tick(b.o, b.m, true); coach.sync();
    coach.onBarOpen(b.m);
    for (const q of X.barPath(b, 30).slice(1)) { sim.tick(q.p, b.m + q.f * .999, false); coach.sync(); }
    coach.onBarClose(b.m);
  }
  return coach.state;
}

// 獨立寫法：直接從 1 分 K 算出 I2 v1 當天該做的單
function reference(day) {
  const lv = day.lv, bars = X.decode(day), at = new Map(bars.map(b => [b.m, b]));
  if (day.sameContract !== true || !(lv.VAL < lv.VAH)) return null;
  const open = at.get(570); if (!open) return null;
  const dir = open.o > lv.VAH ? -1 : open.o < lv.VAL ? 1 : 0; if (!dir) return null;
  let n = 0, entryMin = null;
  for (let c = 574; c <= 689; c += 5) {
    const close = at.get(c).c;
    n = close >= lv.VAL && close <= lv.VAH ? n + 1 : 0;
    if (n >= 2) { entryMin = c + 1; break; }
  }
  if (entryMin == null || (entryMin >= 598 && entryMin <= 602)) return null;
  const e = at.get(entryMin).o + (dir > 0 ? .25 : 0);           // 市價：買在 ask、賣在 bid
  const tp = e + dir * 55, sl = e - dir * 145;
  for (const b of bars.filter(b => b.m >= entryMin && b.m <= 749)) {
    const pts = (b.c >= b.o ? [b.o, b.l, b.h, b.c] : [b.o, b.h, b.l, b.c]);
    let prev = b.m === entryMin ? b.o : null;
    for (const [k, p] of pts.entries()) {
      if (b.m === entryMin && k === 0) continue;
      const gap = k === 0;
      const lo = Math.min(prev ?? p, p), hi = Math.max(prev ?? p, p);
      if ((dir > 0 ? p <= sl : p >= sl) && (gap || (sl >= lo && sl <= hi))) return { m: entryMin, dir, e, why: "止損", exit: gap ? p : sl };
      if ((dir > 0 ? p >= tp : p <= tp) && (gap || (tp >= lo && tp <= hi))) return { m: entryMin, dir, e, why: "止盈", exit: gap ? p : tp };
      prev = p;
    }
  }
  const c = at.get(749).c;
  return { m: entryMin, dir, e, why: "時間出場", exit: dir > 0 ? c : c + .25 };
}

module.exports = { runCoach, reference, days };
if (require.main === module) {
let trades = 0, match = 0, net = 0;
const bad = [];
for (const day of days) {
  const s = runCoach(day), ref = reference(day), T = s.trade;
  if (!ref && !T) continue;
  trades++;
  const ok = ref && T && T.t === ref.m && T.side === ref.dir && T.entry === ref.e &&
    Math.abs((T.tp - T.entry) * T.side - 55) < 1e-9 && Math.abs((T.entry - T.sl) * T.side - 145) < 1e-9 &&
    T.result && T.result.why === ref.why && T.result.exit === ref.exit;
  if (ok) { match++; net += T.result.net; }
  else bad.push({ td: day.td, coach: T && { t: T.t, side: T.side, entry: T.entry, why: T.result?.why, exit: T.result?.exit }, ref });
}
console.log(`穩健：教練交易 ${trades} 天；與獨立規則一致 ${match}/${trades}；合計淨損益 $${net.toFixed(2)}（1 口 NQ，含手續費）`);
if (bad.length) { console.log("不一致：", JSON.stringify(bad.slice(0, 5), null, 1)); process.exit(1); }

// 高頻策略 vs fastsim
const { simDay } = require("../../research/coach_winrate/fastsim.js");
const H = AutoCoach.RULES.hf, P = { k: H.k, tp: H.tp, sl: H.sl, lastEntry: 689, exitMin: H.exitMinute, maxTrades: H.maxTrades, stopAfterLoss: H.stopAfterLoss, block: [598, 602] };
let n = 0, same = 0, wins = 0, sum = 0; const diff = [];
for (const day of days) {
  const s = runCoach(day, "hf"), mine = s.trades.concat(s.trade && !s.trade.result ? [s.trade] : []), ref = simDay(day, P);
  n += ref.length;
  ref.forEach((r, j) => {
    const t = mine[j];
    if (t && t.result && t.t === r.tIn && t.entry === r.entry && t.result.why === r.why && t.result.exit === r.exit) { same++; if (t.result.net > 0) wins++; sum += t.result.net; }
    else diff.push(day.td + " #" + (j + 1));
  });
  if (mine.length !== ref.length) diff.push(day.td + " 筆數 " + mine.length + " vs " + ref.length);
}
console.log(`高頻：${n} 筆；與 fastsim 一致 ${same}/${n}；勝率 ${(100 * wins / Math.max(1, same)).toFixed(1)}%；合計 $${sum.toFixed(2)}（1 口 NQ）`);
if (diff.length) { console.log("不一致：", diff.slice(0, 8).join("、")); process.exit(1); }

// 高 RR 策略 vs research/high_rr 的撮合（C1 跳空不回補＋停損 0.1×ATR＋2R）
const { prepare } = require("../../research/strategy_modules/modules.js");
const { simulate } = require("../../research/high_rr/engine_rr.js");
const { C1 } = require("../../research/high_rr/continuation.js");
let rn = 0, rsame = 0, rwin = 0, rsum = 0; const rdiff = [];
for (const day of days) {
  if (day.sameContract !== true || !(day.atr > 0)) continue;
  const D = prepare(day); D.atr = day.atr;
  const ref = simulate(D, C1(D, day.atr), { type: "atr", a: 0.1, r: 2 }, 0.225);
  const s = runCoach(day, "rr"), mine = s.trades.concat(s.trade && !s.trade.result ? [s.trade] : []);
  rn += ref.length;
  ref.forEach((r, j) => {
    const t = mine[j];
    if (t && t.result && t.t === r.tIn && t.entry === r.entry && t.sl === r.sl && t.tp === r.tp && t.result.exit === r.exit) { rsame++; if (t.result.net > 0) rwin++; rsum += t.result.net; }
    else rdiff.push(day.td + " #" + (j + 1) + " coach " + (t ? [t.t, t.entry, t.sl, t.tp, t.result && t.result.exit].join("/") : "-") + " ref " + [r.tIn, r.entry, r.sl, r.tp, r.exit].join("/"));
  });
  if (mine.length !== ref.length) rdiff.push(day.td + " 筆數 " + mine.length + " vs " + ref.length);
}
console.log(`高 RR：${rn} 筆；與 research/high_rr 一致 ${rsame}/${rn}；勝率 ${(100 * rwin / Math.max(1, rsame)).toFixed(1)}%；合計 $${rsum.toFixed(2)}（1 口 NQ）`);
if (rdiff.length) { console.log("不一致：\n" + rdiff.slice(0, 8).join("\n")); process.exit(1); }
}
