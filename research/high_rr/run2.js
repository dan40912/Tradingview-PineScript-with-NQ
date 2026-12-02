// 高 RR 第 2 輪：波動比例停損＋延續型進場＋分段出場（見 00_事先登記.md 第 2 輪）
// 執行：node run2.js ../strategy_modules/days_full.json
"use strict";
const fs = require("fs");
const { prepare, signals, NAMES } = require("../strategy_modules/modules.js");
const { simDay, addAtr, I2 } = require("../coach_winrate/fastsim.js");
const { simulate } = require("./engine_rr.js");
const { C1, C2 } = require("./continuation.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = addAtr(JSON.parse(fs.readFileSync(process.argv[2], "utf8"))).filter(d => !HOLIDAY.has(d.td) && d.sameContract === true && d.atr > 0);

console.log(`${days.length} 個交易日（有 ATR），計算訊號中…`);
const prepped = days.map(d => {
  const D = prepare(d); D.atr = d.atr;
  const sig = signals(D);
  sig.I2 = simDay(d, I2).map(t => ({ mod: "I2", t: t.tIn - 1, side: t.side, type: "mkt", m: t.tIn, struct: null, why: "I2" }));
  sig.C1 = C1(D, d.atr); sig.C2 = C2(D);
  return { D, sig, year: d.td.slice(0, 4) };
});
NAMES.I2 = "I2 價值區"; NAMES.C1 = "跳空不回補"; NAMES.C2 = "趨勢日 VWAP＋開盤區間突破";
const MODS = ["I2", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "C1", "C2"];
const EXITS = [];
for (const a of [0.04, 0.06, 0.08, 0.10]) for (const r of [2, 3, 4]) EXITS.push({ type: "atr", a, r, label: `SL ${a}×ATR／${r}R` });
for (const a of [0.04, 0.06, 0.08, 0.10]) EXITS.push({ type: "split", a, label: `SL ${a}×ATR／一半 1.5R＋一半移動停利` });

const sum = ts => { const n = ts.length, s = ts.reduce((a, t) => a + t.net, 0), w = ts.filter(t => t.net > 0).length, mean = n ? s / n : 0;
  const sd = n > 1 ? Math.sqrt(ts.reduce((a, t) => a + (t.net - mean) ** 2, 0) / (n - 1)) : 0;
  const aw = w ? ts.filter(t => t.net > 0).reduce((a, t) => a + t.net, 0) / w : 0, al = n - w ? -ts.filter(t => t.net <= 0).reduce((a, t) => a + t.net, 0) / (n - w) : 0;
  return { n, s, mean, win: n ? w / n : 0, t: sd > 0 ? mean / (sd / Math.sqrt(n)) : 0, rr: al ? aw / al : 0 }; };
const tradesFor = (mod, e, years) => prepped.filter(p => years.includes(p.year)).flatMap(p => simulate(p.D, p.sig[mod], e));
function choose(mod, years) {
  let best = null;
  for (const e of EXITS) {
    const ts = tradesFor(mod, e, years);
    if (ts.length < 30 || !years.every(y => { const s = sum(ts.filter(t => t.td.startsWith(y))); return s.n >= 15 && s.mean > 0; })) continue;
    const s = sum(ts); if (!best || s.mean > best.s.mean) best = { e, s };
  }
  return best;
}
const money = v => (v < 0 ? "−$" : "+$") + Math.abs(Math.round(v)).toLocaleString("en-US");
const fmt = s => `${s.n} 筆、勝率 ${(100 * s.win).toFixed(0)}%、實際 RR ${s.rr.toFixed(2)}、每筆 ${money(s.mean)}、合計 ${money(s.s)}`;
const passed = [];
for (const mod of MODS) {
  const folds = [];
  for (const [test, train] of [["2025", ["2024"]], ["2026", ["2024", "2025"]]]) {
    const pick = choose(mod, train), oos = pick ? tradesFor(mod, pick.e, [test]) : [];
    folds.push({ test, pick, s: sum(oos), oos });
  }
  const all = sum(folds.flatMap(f => f.oos));
  const pass = folds.every(f => f.pick && f.s.n > 0 && f.s.mean > 0) && all.n >= 40 && all.mean >= 20 && all.t >= 1.5;
  if (pass) passed.push(mod);
  console.log(`\n【${mod} ${NAMES[mod]}】${pass ? "✅ 通過" : "❌ 不通過"}`);
  for (const f of folds) console.log(`  ${f.test}：` + (f.pick ? `${f.pick.e.label}（訓練 ${fmt(f.pick.s)}）→ 樣本外 ${fmt(f.s)}` : "訓練期沒有符合條件的出場 → 不交易"));
  console.log(`  樣本外合計：${fmt(all)}、t 值 ${all.t.toFixed(2)}`);
}
console.log("\n診斷：C1、C2 每種出場三年各自每筆期望值");
for (const mod of ["C1", "C2"]) for (const e of EXITS) console.log(`  ${mod} ${e.label.padEnd(30)} ` + ["2024", "2025", "2026"].map(y => { const s = sum(tradesFor(mod, e, [y])); return `${y} ${s.n}筆 ${money(s.mean)}`; }).join("  "));
console.log("\n通過：" + (passed.length ? passed.join("、") : "無"));

// 上線用（實驗）：C1 用 2024–2026 全部資料照同樣選法選出場
const fin = choose("C1", ["2024", "2025", "2026"]);
if (fin) {
  console.log(`\nC1 上線出場：${fin.e.label}｜全期（含滑價）${fmt(fin.s)}`);
  const g = tradesFor("C1", fin.e, ["2024", "2025", "2026"]);
  for (const [lab, cost] of [["遊戲成本", 0.225], ["含滑價", 2.4]]) for (const y of ["2024", "2025", "2026", "全期"]) {
    const ts = g.filter(t => y === "全期" || t.td.startsWith(y)).map(t => ({ ...t, net: (t.pts - cost) * 20 }));
    console.log(`  ${lab} ${y}：${fmt(sum(ts))}`);
  }
  fs.writeFileSync("c1_pick.out.json", JSON.stringify(fin.e));
}
