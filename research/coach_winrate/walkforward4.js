// 第 4 輪：逐年前進測試「每年每筆 ≥ +$40 中挑勝率最高」這個選法（見 00_事先登記.md）
// 執行：node walkforward4.js ../coach_payout/all_days.json
"use strict";
const fs = require("fs");
const { simDay, I2 } = require("./fastsim.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td));
const COST = 2.4, TP = [15, 20, 25, 30, 40, 55], SL = [40, 60, 80, 100, 145];
const yearOf = d => d.td.slice(0, 4);

function stats(P, ds) {
  const y = {}; let n = 0, w = 0, sum = 0;
  for (const d of ds) for (const t of simDay(d, P)) { const net = t.pts - COST; n++; if (net > 0) w++; sum += net; const k = yearOf(d); (y[k] = y[k] || { n: 0, s: 0 }).n++; y[k].s += net; }
  return { n, win: n ? w / n : 0, ev: n ? sum / n : 0, perDay: sum / ds.length, perTradeDay: n / ds.length, y, sum };
}
function choose(train, years) {
  const base = stats(I2, train), grid = [];
  for (const k of [1, 2, 3]) for (const tp of TP) for (const sl of SL) for (const maxTrades of [1, 2, 3, 5]) for (const stopAfterLoss of [true, false])
    for (const lastEntry of [689, 749]) for (const exitMin of [749, 899]) {
      if (exitMin <= lastEntry || (maxTrades === 1 && !stopAfterLoss)) continue;
      const P = { ...I2, k, tp, sl, maxTrades, stopAfterLoss, lastEntry, exitMin };
      grid.push({ P, s: stats(P, train) });
    }
  const key = P => [P.k, P.tp, P.sl, P.maxTrades, P.stopAfterLoss, P.lastEntry, P.exitMin].join("|");
  const byKey = new Map(grid.map(g => [key(g.P), g]));
  const pos = s => years.every(y => s.y[y] && s.y[y].s / s.y[y].n * 20 >= 40);   // 第 4 輪：每年每筆 ≥ +$40
  const ok = grid.filter(g => {
    if (!pos(g.s) || g.s.perDay < base.perDay || g.s.perTradeDay < 2 * base.perTradeDay) return false;
    const ti = TP.indexOf(g.P.tp), si = SL.indexOf(g.P.sl), nb = [];
    for (const [a, b] of [[ti - 1, si], [ti + 1, si], [ti, si - 1], [ti, si + 1]]) if (TP[a] && SL[b]) nb.push(byKey.get(key({ ...g.P, tp: TP[a], sl: SL[b] })));
    return nb.filter(x => pos(x.s)).length / nb.length >= 0.75;
  }).sort((a, b) => b.s.win - a.s.win || b.s.n - a.s.n);
  return { pick: ok[0], count: ok.length, base };
}
const desc = P => `k=${P.k} TP ${P.tp} SL ${P.sl} 一天最多 ${P.maxTrades} 筆 ${P.stopAfterLoss ? "虧損即停" : "虧損不停"} ${P.lastEntry === 689 ? "11:29" : "12:29"} 前進場 ${P.exitMin === 749 ? "12:29" : "14:59"} 出場`;
const fmt = s => `${s.n} 筆、每天 ${s.perTradeDay.toFixed(2)} 筆、勝率 ${(100 * s.win).toFixed(1)}%、每筆 ${(s.ev * 20).toFixed(0)}、合計 ${(s.sum * 20).toFixed(0)}`;

let all = { n: 0, w: 0, s: 0, days: 0, base: 0, baseN: 0 };
for (const [test, trainYears] of [["2025", ["2024"]], ["2026", ["2024", "2025"]]]) {
  const train = days.filter(d => trainYears.includes(yearOf(d))), testDays = days.filter(d => yearOf(d) === test);
  const { pick, count } = choose(train, trainYears);
  const out = stats(pick.P, testDays), base = stats(I2, testDays);
  console.log(`\n${test} 年（用 ${trainYears.join("–")} 選，${count} 組符合）：${desc(pick.P)}`);
  console.log(`  選的時候：${fmt(pick.s)}`);
  console.log(`  ${test} 實際：${fmt(out)}`);
  console.log(`  同期 I2：${fmt(base)}`);
  all.n += out.n; all.w += out.win * out.n; all.s += out.sum; all.days += testDays.length; all.base += base.sum; all.baseN += base.n;
}
const win = all.w / all.n, ev = all.s / all.n, perDay = all.n / all.days, basePerDay = all.baseN / all.days;
console.log(`\n前進測試 2025+2026：${all.n} 筆、每天 ${perDay.toFixed(2)} 筆（I2 ${basePerDay.toFixed(2)}）、勝率 ${(100 * win).toFixed(1)}%、每筆 ${(ev * 20).toFixed(0)}、合計 ${(all.s * 20).toFixed(0)}（I2 ${(all.base * 20).toFixed(0)}）`);
const pass = win >= 0.8 && ev > 0 && perDay >= 2 * basePerDay;
console.log("判定：" + (pass ? "通過" : "不通過"));
if (pass) {
  const final = choose(days, ["2024", "2025", "2026"]);
  console.log("\n用全部資料照同樣選法選出（給遊戲預設）：" + desc(final.pick.P) + "｜" + fmt(final.pick.s));
  fs.writeFileSync("walkforward4_pick.json", JSON.stringify(final.pick.P));
}
