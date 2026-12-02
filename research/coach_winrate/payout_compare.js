// 穩健 vs 高頻：在「最高點回撤 6,000、單日虧 3,000 強制平倉、一致性 30%、目標 9,000」下的出金機率
// 盤中低點＝當天已實現損益＋這筆的最大浮虧；歷史 743 天切 20 天一段隨機重排 5,000 次
// 執行：node payout_compare.js ../coach_payout/all_days.json
"use strict";
const fs = require("fs");
const { simDay, I2 } = require("./fastsim.js");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td));
const HF = { ...I2, k: 2, tp: 20, sl: 100, maxTrades: 5, stopAfterLoss: true, lastEntry: 689, exitMin: 899 };
const RULE = { consistency: 0.30, trailing: 6000, dailyLoss: 3000, target: 9000 };

function dayList(P) { return days.map(d => simDay(d, P)); }
function dayOutcome(trades, qty, costPer) {   // MNQ：每點 $2
  let pnl = 0, low = 0;
  for (const t of trades) {
    const fee = costPer * qty, floating = pnl - t.mae * 2 * qty - fee / 2;
    if (floating <= -RULE.dailyLoss) { pnl = -RULE.dailyLoss - fee / 2; low = Math.min(low, -RULE.dailyLoss); return { pnl, low }; }
    low = Math.min(low, floating);
    pnl += t.pts * 2 * qty - fee; low = Math.min(low, pnl);
  }
  return { pnl, low };
}
function runPath(seq, qty, cost) {
  let bal = 0, peak = 0, best = 0;
  for (let i = 0; i < seq.length; i++) {
    const o = dayOutcome(seq[i], qty, cost);
    if (bal + o.low <= peak - RULE.trailing) return { r: "爆倉", n: i + 1 };
    bal += o.pnl; peak = Math.max(peak, bal); best = Math.max(best, o.pnl);
    if (bal >= RULE.target && best <= RULE.consistency * bal) return { r: "出金", n: i + 1 };
  }
  return { r: "未完成", n: seq.length };
}
let seed = 20261202; const rand = () => ((seed = (seed * 1103515245 + 12345) >>> 0) / 4294967296);
const BLOCK = 20, PATHS = 5000, HORIZON = 750, idx = [];
for (let k = 0; k < PATHS; k++) { const p = []; while (p.length < HORIZON) { const s = Math.floor(rand() * (days.length - BLOCK)); for (let j = 0; j < BLOCK; j++) p.push(s + j); } idx.push(p); }
for (const [name, P] of [["穩健", I2], ["高頻", HF]]) {
  const per = dayList(P);
  console.log(`\n【${name}】（遊戲成本 MNQ $1.50／口來回；括號內為含滑價 $4.80）`);
  console.log("口數 | 出金 | 爆倉 | 未完成 | 出金交易日中位數");
  for (const q of [3, 4, 5, 6, 7, 8, 10]) {
    const cells = [1.5, 4.8].map(cost => {
      const rs = idx.map(p => runPath(p.map(i => per[i]), q, cost));
      const pct = k => (100 * rs.filter(r => r.r === k).length / rs.length).toFixed(0) + "%";
      const ns = rs.filter(r => r.r === "出金").map(r => r.n).sort((a, b) => a - b);
      return [pct("出金"), pct("爆倉"), pct("未完成"), ns[ns.length >> 1] ?? "—"];
    });
    console.log([q + " MNQ", ...cells[0].map((v, i) => v + "（" + cells[1][i] + "）")].join(" | "));
  }
}
