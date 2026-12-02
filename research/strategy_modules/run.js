// 依 00_事先登記.md 跑七個模組的逐年前進測試
// 執行：node run.js days_full.json   （days_full.json 由 build_full.py 產生）
"use strict";
const fs = require("fs");
const { prepare, signals, NAMES } = require("./modules.js");
const { simulate } = require("./engine.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td) && d.sameContract === true);

const EXITS = [];
for (const tp of [20, 30, 45, 60]) for (const sl of [20, 30, 45, 60]) EXITS.push({ tp, sl, label: `TP ${tp}／SL ${sl}` });
const STRUCT = [1, 1.5, 2].map(r => ({ struct: true, r, label: `結構停損／TP ${r}R` }));
const MODS = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"];

// 先算每天每個模組的訊號
console.log(`${days.length} 個交易日，計算訊號中…`);
const prepped = days.map(d => { const D = prepare(d); return { D, sig: signals(D), year: d.td.slice(0, 4) }; });

const sum = ts => { const n = ts.length, s = ts.reduce((a, t) => a + t.net, 0), w = ts.filter(t => t.net > 0).length;
  const mean = n ? s / n : 0, sd = n > 1 ? Math.sqrt(ts.reduce((a, t) => a + (t.net - mean) ** 2, 0) / (n - 1)) : 0;
  return { n, s, mean, win: n ? w / n : 0, t: sd > 0 ? mean / (sd / Math.sqrt(n)) : 0 }; };
const tradesFor = (mod, exit, years) => prepped.filter(p => years.includes(p.year)).flatMap(p => simulate(p.D, p.sig[mod], exit));

function choose(mod, trainYears) {
  const exits = ["M1", "M3"].includes(mod) ? EXITS.concat(STRUCT) : EXITS;
  let best = null;
  for (const e of exits) {
    const ts = tradesFor(mod, e, trainYears);
    const ok = trainYears.every(y => { const s = sum(ts.filter(t => t.td.startsWith(y))); return s.n >= 15 && s.mean > 0; }) && ts.length >= 30;
    if (!ok) continue;
    const s = sum(ts);
    if (!best || s.mean > best.s.mean) best = { e, s };
  }
  return best;
}

const money = v => (v < 0 ? "−$" : "+$") + Math.abs(Math.round(v)).toLocaleString("en-US");
const results = {};
for (const mod of MODS) {
  const folds = [];
  for (const [test, train] of [["2025", ["2024"]], ["2026", ["2024", "2025"]]]) {
    const pick = choose(mod, train);
    const oos = pick ? tradesFor(mod, pick.e, [test]) : [];
    folds.push({ test, pick, oos, s: sum(oos) });
  }
  const all = folds.flatMap(f => f.oos), s = sum(all), tradeDays = prepped.filter(p => ["2025", "2026"].includes(p.year)).length;
  const pass = folds.every(f => f.pick && f.s.n > 0 && f.s.mean > 0) && s.n >= 40 && s.mean >= 20 && s.t >= 1.5;
  results[mod] = { folds, s, pass };
  console.log(`\n【${mod} ${NAMES[mod]}】${pass ? "✅ 通過" : "❌ 不通過"}`);
  for (const f of folds) console.log(`  ${f.test}：` + (f.pick ? `用 ${f.pick.e.label}（訓練 ${f.pick.s.n} 筆、勝率 ${(100 * f.pick.s.win).toFixed(0)}%、每筆 ${money(f.pick.s.mean)}）→ 樣本外 ${f.s.n} 筆、勝率 ${(100 * f.s.win).toFixed(0)}%、每筆 ${money(f.s.mean)}、合計 ${money(f.s.s)}` : "訓練期沒有符合條件的出場組合 → 不交易"));
  console.log(`  樣本外合計：${s.n} 筆（每天 ${(s.n / tradeDays).toFixed(2)} 筆）、勝率 ${(100 * s.win).toFixed(0)}%、每筆 ${money(s.mean)}、合計 ${money(s.s)}、t 值 ${s.t.toFixed(2)}`);
}

// 全期（含訓練期）的參考數字：每個模組用 2024–2026 選的出場
const final = {};
for (const mod of MODS) if (results[mod].pass) {
  const pick = choose(mod, ["2024", "2025", "2026"]);
  final[mod] = { exit: pick.e, inSample: pick.s, outOfSample: results[mod].s };
  console.log(`\n上線用 ${mod}：${pick.e.label}（2024–2026 全期 ${pick.s.n} 筆、勝率 ${(100 * pick.s.win).toFixed(0)}%、每筆 ${money(pick.s.mean)}）`);
}
fs.writeFileSync("results.out.json", JSON.stringify({ results: Object.fromEntries(MODS.map(m => [m, { pass: results[m].pass, s: results[m].s, folds: results[m].folds.map(f => ({ test: f.test, exit: f.pick?.e.label ?? null, train: f.pick?.s ?? null, oos: f.s })) }])), final }, null, 1));
