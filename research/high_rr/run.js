// 高 RR 出場的逐年前進測試（見 00_事先登記.md）
// 執行：node run.js ../strategy_modules/days_full.json
"use strict";
const fs = require("fs");
const { prepare, signals, NAMES } = require("../strategy_modules/modules.js");
const { simulate } = require("./engine_rr.js");
const { simDay, I2 } = require("../coach_winrate/fastsim.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td) && d.sameContract === true);

// ---------- 進場 ----------
console.log(`${days.length} 個交易日，計算訊號中…`);
const prepped = days.map(d => {
  const D = prepare(d), sig = signals(D);
  sig.I2 = simDay(d, I2).map(t => ({ mod: "I2", t: t.tIn - 1, side: t.side, type: "mkt", m: t.tIn, struct: null, why: "I2：開盤在價值區外，2 根 5 分 K 收回區內" }));
  return { D, sig, year: d.td.slice(0, 4) };
});
const MODS = ["I2", "M1", "M2", "M3", "M4", "M5", "M6", "M7"];
const EXITS = [];
for (const sl of [10, 15, 20, 30]) for (const r of [2, 3, 4, 5]) EXITS.push({ type: "fixed", sl, r, label: `SL ${sl}／TP ${sl * r}（${r}R）` });
for (const r of [2, 3, 4, 5]) EXITS.push({ type: "struct", r, label: `結構停損（≤30 點）／${r}R` });
for (const sl of [10, 15, 20, 30]) EXITS.push({ type: "trail", sl, label: `SL ${sl}＋移動停利（1R 後跟 ${sl} 點）` });
const LOW_RR = { type: "fixed", sl: 145, r: 55 / 145, label: "原本 TP 55／SL 145" };

const sum = ts => { const n = ts.length, s = ts.reduce((a, t) => a + t.net, 0), w = ts.filter(t => t.net > 0).length, mean = n ? s / n : 0;
  const sd = n > 1 ? Math.sqrt(ts.reduce((a, t) => a + (t.net - mean) ** 2, 0) / (n - 1)) : 0;
  const avgW = w ? ts.filter(t => t.net > 0).reduce((a, t) => a + t.net, 0) / w : 0, avgL = n - w ? -ts.filter(t => t.net <= 0).reduce((a, t) => a + t.net, 0) / (n - w) : 0;
  return { n, s, mean, win: n ? w / n : 0, t: sd > 0 ? mean / (sd / Math.sqrt(n)) : 0, rr: avgL ? avgW / avgL : 0 }; };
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
const out = {};
NAMES.I2 = "I2 價值區（現在的教練）";
for (const mod of MODS) {
  const folds = [];
  for (const [test, train] of [["2025", ["2024"]], ["2026", ["2024", "2025"]]]) {
    const pick = choose(mod, train), oos = pick ? tradesFor(mod, pick.e, [test]) : [];
    folds.push({ test, pick, s: sum(oos), oos });
  }
  const all = sum(folds.flatMap(f => f.oos)), base = sum(tradesFor(mod, LOW_RR, ["2025", "2026"]));
  const pass = folds.every(f => f.pick && f.s.n > 0 && f.s.mean > 0) && all.n >= 40 && all.mean >= 20 && all.t >= 1.5;
  out[mod] = { pass, all, base, folds: folds.map(f => ({ test: f.test, exit: f.pick?.e.label ?? null, train: f.pick?.s ?? null, oos: f.s })) };
  console.log(`\n【${mod} ${NAMES[mod]}】${pass ? "✅ 通過" : "❌ 不通過"}`);
  for (const f of folds) console.log(`  ${f.test}：` + (f.pick ? `${f.pick.e.label}（訓練 ${fmt(f.pick.s)}）→ 樣本外 ${fmt(f.s)}` : "訓練期沒有符合條件的高 RR 出場 → 不交易"));
  console.log(`  樣本外合計：${fmt(all)}、t 值 ${all.t.toFixed(2)}｜同進場用原本低 RR：${fmt(base)}`);
}
// 診斷：每種出場在三年各自的平均（不參與選擇）
console.log("\n診斷：所有進場合併，每種高 RR 出場三年各自每筆期望值");
for (const e of EXITS) {
  const row = ["2024", "2025", "2026"].map(y => { const s = sum(MODS.slice(0, 7).flatMap(m => tradesFor(m, e, [y]))); return `${y} ${money(s.mean)}（勝 ${(100 * s.win).toFixed(0)}%）`; });
  console.log(`  ${e.label.padEnd(26)} ${row.join("  ")}`);
}
fs.writeFileSync("results.out.json", JSON.stringify(out, (k, v) => k === "oos" && Array.isArray(v) ? undefined : v, 1));

// 上線用（實驗）：M1 破底翻用 2024–2026 全部資料照同樣選法選出場
const fin = choose("M1", ["2024", "2025", "2026"]);
if (fin) {
  console.log(`\n高 RR 教練（實驗）上線參數：M1 ${fin.e.label}｜全期 ${fmt(fin.s)}`);
  for (const [lab, cost] of [["遊戲成本", 0.225], ["含滑價", 2.4]]) {
    const ts = tradesFor("M1", fin.e, ["2024", "2025", "2026"]).map(t => ({ ...t, net: (t.pts - cost) * 20 }));
    console.log(`  ${lab}：${fmt(sum(ts))}；2026：${fmt(sum(ts.filter(t => t.td >= "2026")))}`);
  }
}
