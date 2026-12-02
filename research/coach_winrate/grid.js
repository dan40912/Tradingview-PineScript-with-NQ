// 依 00_事先登記.md 掃參數、選規則、再看樣本外
// 執行：node grid.js ../coach_payout/all_days.json
"use strict";
const fs = require("fs");
const { simDay, I2 } = require("./fastsim.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td));
const COST = 2.4;                                    // 點：$48／口 NQ
const IS = d => d.td <= "2025-12-31", OOS = d => d.td >= "2026-01-01";

function stats(P, filter) {
  const ds = days.filter(filter), y = {};
  let n = 0, w = 0, sum = 0;
  const daily = [];
  for (const d of ds) {
    const ts = simDay(d, P); let dp = 0;
    for (const t of ts) { const net = t.pts - COST; n++; if (net > 0) w++; sum += net; dp += net; const k = d.td.slice(0, 4); (y[k] = y[k] || { n: 0, s: 0 }).n++; y[k].s += net; }
    daily.push(dp);
  }
  return { n, days: ds.length, win: n ? w / n : 0, ev: n ? sum / n : 0, perDay: sum / ds.length, perTradeDay: n / ds.length, y, sum };
}

const base = stats(I2, IS), baseOOS = stats(I2, OOS);
const fmt = s => `${s.n} 筆、每天 ${s.perTradeDay.toFixed(2)} 筆、勝率 ${(100 * s.win).toFixed(1)}%、每筆 ${(s.ev * 20).toFixed(0)}、每天 ${(s.perDay * 20).toFixed(0)}、合計 ${(s.sum * 20).toFixed(0)}`;
console.log("I2 原版 樣本內：", fmt(base));
console.log("I2 原版 樣本外：", fmt(baseOOS));

const TP = [15, 20, 25, 30, 40, 55], SL = [40, 60, 80, 100, 145];
const grid = [];
for (const k of [1, 2, 3]) for (const tp of TP) for (const sl of SL) for (const maxTrades of [1, 2, 3, 5]) for (const stopAfterLoss of [true, false])
  for (const lastEntry of [689, 749]) for (const exitMin of [749, 899]) {
    if (exitMin <= lastEntry) continue;
    if (maxTrades === 1 && !stopAfterLoss) continue;   // 一天一筆時兩者相同
    const P = { ...I2, k, tp, sl, maxTrades, stopAfterLoss, lastEntry, exitMin };
    grid.push({ P, s: stats(P, IS) });
  }
const key = P => [P.k, P.tp, P.sl, P.maxTrades, P.stopAfterLoss, P.lastEntry, P.exitMin].join("|");
const byKey = new Map(grid.map(g => [key(g.P), g]));
const yearsPositive = s => ["2024", "2025"].every(y => s.y[y] && s.y[y].s > 0);
const ok = [];
for (const g of grid) {
  const s = g.s;
  if (!yearsPositive(s) || s.perDay < base.perDay || s.perTradeDay < 2 * base.perTradeDay) continue;
  const nb = [];
  const ti = TP.indexOf(g.P.tp), si = SL.indexOf(g.P.sl);
  for (const [a, b] of [[ti - 1, si], [ti + 1, si], [ti, si - 1], [ti, si + 1]]) if (TP[a] && SL[b]) nb.push(byKey.get(key({ ...g.P, tp: TP[a], sl: SL[b] })));
  const good = nb.filter(x => yearsPositive(x.s)).length;
  if (good / nb.length < 0.75) continue;
  ok.push(g);
}
console.log(`\n掃了 ${grid.length} 組；符合全部樣本內標準 ${ok.length} 組`);
ok.sort((a, b) => b.s.win - a.s.win || b.s.n - a.s.n);
const desc = P => `k=${P.k} TP=${P.tp} SL=${P.sl} 一天最多${P.maxTrades}筆 ${P.stopAfterLoss ? "虧損即停" : "虧損不停"} 最後進場${P.lastEntry === 689 ? "11:29" : "12:29"} 出場${P.exitMin === 749 ? "12:29" : "14:59"}`;
console.log("勝率前 10：");
for (const g of ok.slice(0, 10)) console.log("  " + desc(g.P) + "｜" + fmt(g.s) + "｜2024 " + (g.s.y["2024"].s * 20 / g.s.y["2024"].n).toFixed(0) + "／2025 " + (g.s.y["2025"].s * 20 / g.s.y["2025"].n).toFixed(0));
if (!ok.length) process.exit(0);
const pick = ok[0];
const oos = stats(pick.P, OOS);
console.log("\n選中：" + desc(pick.P));
console.log("  樣本內：" + fmt(pick.s));
console.log("  樣本外：" + fmt(oos));
const pass = oos.win >= pick.s.win - 0.05 && oos.ev > 0 && oos.perDay >= baseOOS.perDay;
console.log("  樣本外判定：" + (pass ? "通過" : "不通過") + `（勝率 ${(100 * oos.win).toFixed(1)}% vs 門檻 ${(100 * (pick.s.win - 0.05)).toFixed(1)}%；每筆 ${(oos.ev * 20).toFixed(0)}；每天 ${(oos.perDay * 20).toFixed(0)} vs I2 ${(baseOOS.perDay * 20).toFixed(0)}）`);
fs.writeFileSync("pick.json", JSON.stringify({ P: pick.P, inSample: pick.s, outSample: oos, pass, top: ok.slice(0, 10).map(g => ({ P: g.P, s: g.s, oos: stats(g.P, OOS) })) }, null, 1));
