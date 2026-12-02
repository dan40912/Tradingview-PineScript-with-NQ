// 出金挑戰模擬 B：帳戶最高點往下回撤 6,000 爆倉
// 規則（使用者）：
//   一致性 30%（最高單日獲利 ≤ 累積淨利的 30%）
//   最大回撤 6,000：以「每天收盤後的最高帳戶餘額」往下算，例如第一天 +1,500，第二天爆倉線 = 1,500 − 6,000 = −4,500；盤中碰到就爆倉
//   單日虧損達 3,000 強制平倉，當天不能再下單（不是爆倉）
//   累積 +9,000 出金
// 執行：node challenge_trailing.js coach_all.json（coach_all.json 由 run_all.js 產生，含每筆的最大浮虧 mae）
"use strict";
const fs = require("fs");
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);          // 美股休市、沒有 09:30 開盤
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8")).filter(d => !HOLIDAY.has(d.td));
const RULE = { consistency: 0.30, trailing: 6000, dailyLoss: 3000, target: 9000 };

// 一天的結果：pnl＝當日淨損益；low＝盤中帳戶最低點（相對開盤餘額）
function dayOutcome(d, inst, qty, cost) {
  if (!d.trade) return { pnl: 0, low: 0, forced: false };
  const pt = inst === "NQ" ? 20 : 2, fee = cost * qty;
  const floating = -(d.trade.mae * pt * qty) - fee / 2;          // 最大浮虧（已付進場手續費）
  if (floating <= -RULE.dailyLoss) return { pnl: -RULE.dailyLoss - fee / 2, low: -RULE.dailyLoss, forced: true };  // 碰到 3,000 強制平倉
  const pnl = d.trade.pts * pt * qty - fee;
  return { pnl, low: Math.min(floating, pnl), forced: false };
}

function run(start, opt) {
  let bal = 0, peak = 0, best = 0, trades = 0, forced = 0;
  for (let i = start; i < days.length; i++) {
    const o = dayOutcome(days[i], opt.inst, opt.qty, opt.cost), floor = peak - RULE.trailing;
    if (days[i].trade) trades++;
    if (o.forced) forced++;
    if (bal + o.low <= floor) return { r: "爆倉", n: i - start + 1, trades, forced, why: days[i].td };
    bal += o.pnl; peak = Math.max(peak, bal); best = Math.max(best, o.pnl);
    if (bal >= RULE.target && best <= RULE.consistency * bal) return { r: "出金", n: i - start + 1, trades, forced, end: days[i].td, bal };
  }
  return { r: "未完成", n: days.length - start, trades, forced, bal };
}

function row(label, opt) {
  const res = []; for (let s = 0; s < days.length; s++) res.push(run(s, opt));
  const done = res.filter(r => r.r !== "未完成"), pass = done.filter(r => r.r === "出金");
  const ns = pass.map(r => r.n).sort((a, b) => a - b), q = p => ns.length ? ns[Math.min(ns.length - 1, Math.floor(p * ns.length))] : "—";
  const pt = opt.inst === "NQ" ? 20 : 2, sl = -(145 * pt * opt.qty + opt.cost * opt.qty), tp = 55 * pt * opt.qty - opt.cost * opt.qty;
  const f = res[0];
  return [label, Math.round(sl), Math.round(tp), done.length + "/" + res.length,
    done.length ? (100 * pass.length / done.length).toFixed(0) + "%" : "—", done.length ? (100 * (done.length - pass.length) / done.length).toFixed(0) + "%" : "—",
    q(.5) + "／" + q(0) + "／" + q(.75), f.r + " " + f.n + "天" + (f.end ? "（" + f.end + "）" : f.why ? "（" + f.why + "）" : "")];
}

const sizes = [["NQ", 1], ["NQ", 2], ["NQ", 3], ...[3, 4, 5, 6, 7, 8, 9, 10, 15, 20].map(q => ["MNQ", q])];
for (const [title, nq, mnq] of [["遊戲成本（NQ $4.50、MNQ $1.50／口來回）", 4.5, 1.5], ["含滑價成本（NQ $48、MNQ $4.80／口）", 48, 4.8]]) {
  console.log("\n【" + title + "】");
  console.log(["口數", "一次止損", "一次止盈", "有結果的起點", "出金率", "爆倉率", "出金交易日 中位數／最快／慢的1/4超過", "從 2024-01-03 開始"].join(" | "));
  for (const [inst, qty] of sizes) console.log(row(qty + " " + inst, { inst, qty, cost: inst === "NQ" ? nq : mnq }).join(" | "));
}
// 2 口 NQ 有多少天碰到 3,000 強制平倉
const forcedDays = days.filter(d => dayOutcome(d, "NQ", 2, 4.5).forced);
console.log("\n2 口 NQ：" + forcedDays.length + " 天盤中浮虧碰到 $3,000 被強制平倉，其中原本會止盈的 " + forcedDays.filter(d => d.trade.why === "止盈").length + " 天");

// 壓力測試：把歷史切成 20 天一段、隨機重排 5,000 次（打亂連虧出現的順序），看每種口數的出金機率
// 一次挑戰最多跑 750 個交易日（約 3 年），到時還沒出金也沒爆倉算「未完成」
if (process.argv[3] === "stress") {
  let seed = 20261202; const rand = () => ((seed = (seed * 1103515245 + 12345) >>> 0) / 4294967296);
  const BLOCK = 20, PATHS = 5000, HORIZON = 750;
  const paths = [];
  for (let k = 0; k < PATHS; k++) {
    const p = [];
    while (p.length < HORIZON) { const s = Math.floor(rand() * (days.length - BLOCK)); for (let j = 0; j < BLOCK; j++) p.push(days[s + j]); }
    paths.push(p);
  }
  function runPath(p, opt) {
    let bal = 0, peak = 0, best = 0;
    for (let i = 0; i < p.length; i++) {
      const o = dayOutcome(p[i], opt.inst, opt.qty, opt.cost);
      if (bal + o.low <= peak - RULE.trailing) return { r: "爆倉", n: i + 1 };
      bal += o.pnl; peak = Math.max(peak, bal); best = Math.max(best, o.pnl);
      if (bal >= RULE.target && best <= RULE.consistency * bal) return { r: "出金", n: i + 1 };
    }
    return { r: "未完成", n: p.length };
  }
  console.log("\n【壓力測試：20 天一段隨機重排 × " + PATHS + " 次，最多 " + HORIZON + " 個交易日】");
  console.log("口數 | 成本 | 出金 | 爆倉 | 未完成 | 出金交易日中位數");
  for (const q of [4, 5, 6, 7, 8, 10]) for (const [label, cost] of [["遊戲", 1.5], ["含滑價", 4.8]]) {
    const rs = paths.map(p => runPath(p, { inst: "MNQ", qty: q, cost }));
    const c = k => (100 * rs.filter(r => r.r === k).length / rs.length).toFixed(1) + "%";
    const ns = rs.filter(r => r.r === "出金").map(r => r.n).sort((a, b) => a - b);
    console.log([q + " MNQ", label, c("出金"), c("爆倉"), c("未完成"), ns[ns.length >> 1]].join(" | "));
  }
}
