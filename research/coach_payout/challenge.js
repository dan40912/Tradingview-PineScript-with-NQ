// 出金挑戰模擬：每天照教練的 I2 交易，檢查能否達成出金
// 規則（使用者）：每日獲利最多算 +1,100；單日虧損達 3,000 立即爆倉；一致性 30%；累積 +7,500 出金
"use strict";
const fs = require("fs");
const coach = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const HOLIDAY = new Set(["2024-07-04", "2026-09-07"]);         // 股市休市、沒有 09:30 開盤
const days = coach.filter(d => !HOLIDAY.has(d.td));
const RULE = { cap: 1100, dailyLoss: 3000, consistency: 0.30, target: 7500 };

// 每天的損益：口數與成本可調。pts 是教練實際成交點數（含跳空）
function dayPnl(d, inst, qty, costPerContract) {
  if (!d.trade) return 0;
  const pt = inst === "NQ" ? 20 : 2;
  return d.trade.pts * pt * qty - costPerContract * qty;
}

// ddMode: "daily"＝只有單日虧損 3,000 爆倉（使用者規則）；"trailing"＝另加帳戶從最高點回落 3,000 爆倉（多數自營商）
function run(start, opt) {
  let cum = 0, best = 0, peak = 0, trades = 0;
  for (let i = start; i < days.length; i++) {
    let p = dayPnl(days[i], opt.inst, opt.qty, opt.cost);
    if (days[i].trade) trades++;
    if (p <= -RULE.dailyLoss) return { r: "爆倉", n: i - start + 1, trades, why: days[i].td + " 單日 " + p.toFixed(0) };
    p = Math.min(p, RULE.cap);
    cum += p; best = Math.max(best, p); peak = Math.max(peak, cum);
    if (opt.dd === "trailing" && peak - cum >= RULE.dailyLoss) return { r: "爆倉", n: i - start + 1, trades, why: days[i].td + " 回落" };
    if (cum >= RULE.target && best <= RULE.consistency * cum) return { r: "出金", n: i - start + 1, trades, end: days[i].td };
  }
  return { r: "未完成", n: days.length - start, trades, cum };
}

function summary(name, opt) {
  const res = [];
  for (let s = 0; s < days.length; s++) res.push({ start: days[s].td, ...run(s, opt) });
  const done = res.filter(r => r.r !== "未完成"), pass = done.filter(r => r.r === "出金"), fail = done.filter(r => r.r === "爆倉");
  const q = (arr, p) => { const a = arr.map(r => r.n).sort((x, y) => x - y); return a.length ? a[Math.min(a.length - 1, Math.floor(p * a.length))] : "—"; };
  console.log(`\n【${name}】`);
  console.log(`  有結果的起點 ${done.length}（另 ${res.length - done.length} 個起點到資料結尾還沒結束）`);
  console.log(`  出金 ${pass.length}（${(100 * pass.length / done.length).toFixed(0)}%）｜爆倉 ${fail.length}（${(100 * fail.length / done.length).toFixed(0)}%）`);
  if (pass.length) console.log(`  出金所需交易日：中位數 ${q(pass, .5)}、最快 ${q(pass, 0)}、慢的 1/4 超過 ${q(pass, .75)}；期間教練約做 ${Math.round(pass.reduce((a, r) => a + r.trades, 0) / pass.length)} 筆`);
  const first = res[0];
  console.log(`  從第一天 ${days[0].td} 開始：${first.r}，${first.n} 個交易日` + (first.end ? `（${first.end} 達成）` : first.why ? `（${first.why}）` : ""));
  return res;
}

// 基本統計
const tr = days.filter(d => d.trade);
const wins = tr.filter(d => d.trade.net > 0);
console.log(`資料 ${days[0].td} ～ ${days.at(-1).td}，${days.length} 個交易日；教練交易 ${tr.length} 天（約每 ${(days.length / tr.length).toFixed(1)} 天一筆）`);
console.log(`勝率 ${(100 * wins.length / tr.length).toFixed(1)}%；出場：` + ["止盈", "止損", "時間出場"].map(w => w + " " + tr.filter(d => d.trade.why === w).length).join("、"));
for (const [label, cost] of [["遊戲成本 $4.50／口", 4.5], ["含滑價成本 $48／口（repo 回測的 stress 成本）", 48]]) {
  const p = tr.map(d => dayPnl(d, "NQ", 1, cost));
  console.log(`1 口 NQ、${label}：合計 ${p.reduce((a, b) => a + b, 0).toFixed(0)}，每筆平均 ${(p.reduce((a, b) => a + b, 0) / p.length).toFixed(0)}，最大單日虧損 ${Math.min(...p).toFixed(0)}，最大單日獲利 ${Math.max(...p).toFixed(0)}`);
}
const byYear = {};
for (const d of tr) { const y = d.td.slice(0, 4); byYear[y] = (byYear[y] || 0) + dayPnl(d, "NQ", 1, 4.5); }
console.log("每年（1 口 NQ、遊戲成本）：", Object.entries(byYear).map(([y, v]) => y + " " + v.toFixed(0)).join("、"));

// 依時間的累積曲線最大回落
let cum = 0, peak = 0, mdd = 0;
for (const d of days) { cum += dayPnl(d, "NQ", 1, 4.5); peak = Math.max(peak, cum); mdd = Math.max(mdd, peak - cum); }
console.log(`1 口 NQ 全期間最大回落（收盤計）：${mdd.toFixed(0)}`);

if (process.argv[3] === "mnq") {
  // MNQ 1～10 口：成功率表
  const rows = [];
  for (const dd of ["daily", "trailing"]) for (let q = 1; q <= 10; q++) {
    const res = []; for (let st = 0; st < days.length; st++) res.push(run(st, { inst: "MNQ", qty: q, cost: 1.5, dd }));
    const done = res.filter(r => r.r !== "未完成"), pass = done.filter(r => r.r === "出金");
    const ns = pass.map(r => r.n).sort((x, y) => x - y), med = ns.length ? ns[Math.floor(ns.length / 2)] : "—";
    const f = res[0];
    rows.push([dd === "daily" ? "你的規則" : "加回落3000", q + " MNQ", (-(145 * 2 + 1.5) * q).toFixed(0), done.length + "/" + res.length,
      done.length ? (100 * pass.length / done.length).toFixed(0) + "%" : "—", med, f.r + " " + f.n + "天"]);
  }
  console.log(["規則", "口數", "止損", "有結果的起點", "出金率", "出金中位數(交易日)", "從2024-01-03開始"].join(" | "));
  for (const r of rows) console.log(r.join(" | "));
} else {
summary("你的規則 · 1 口 NQ · 遊戲成本", { inst: "NQ", qty: 1, cost: 4.5, dd: "daily" });
summary("你的規則 · 1 口 NQ · 含滑價成本", { inst: "NQ", qty: 1, cost: 48, dd: "daily" });
summary("你的規則 · 2 口 NQ（止損 −5,809 > 3,000）", { inst: "NQ", qty: 2, cost: 4.5, dd: "daily" });
summary("加上帳戶回落 3,000 爆倉 · 1 口 NQ · 遊戲成本", { inst: "NQ", qty: 1, cost: 4.5, dd: "trailing" });
summary("加上帳戶回落 3,000 爆倉 · 5 口 MNQ · 遊戲成本", { inst: "MNQ", qty: 5, cost: 0.75 * 2, dd: "trailing" });
summary("加上帳戶回落 3,000 爆倉 · 3 口 MNQ · 遊戲成本", { inst: "MNQ", qty: 3, cost: 0.75 * 2, dd: "trailing" });
}
