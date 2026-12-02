// 用遊戲裡的教練程式（auto-coach.js + sim.js + portfolio.js）跑全部交易日，輸出每天的教練交易
"use strict";
const fs = require("fs");
const path = require("path");
const REPO = path.join(__dirname, "..", "..");
const GT = path.join(REPO, "paper_trading", "good_trader");
const { runCoach } = require(GT + "/coach_selftest.js");
const days = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const X = require(GT + "/sim.js");
// 持倉期間最大浮虧點數（MAE）：用和撮合引擎相同的分鐘內價格路徑，多單看 bid、空單看 ask
function maePts(day, T) {
  let worst = Math.max(0, -T.result.pts);
  for (const bar of X.decode(day)) {
    if (bar.m < T.t || bar.m > T.result.t) continue;
    for (const q of X.barPath(bar, 30)) {
      const time = bar.m + q.f * .999;
      if (bar.m === T.t && q.f === 0) continue;          // 進場那一下
      if (time > T.result.t + 1e-9) break;
      const adverse = T.side > 0 ? T.entry - q.p : (q.p + X.TICK) - T.entry;
      worst = Math.max(worst, adverse);
    }
  }
  return worst;
}
const out = [];
for (const day of days) {
  const s = runCoach(day), T = s.trade;
  out.push({ td: day.td, src: day.src, trade: T ? { side: T.side, t: T.t, tOut: T.result.t, entry: T.entry, why: T.result.why, exit: T.result.exit, pts: T.result.pts, net: T.result.net, mae: maePts(day, T) } : null,
    note: T ? "" : (s.log.at(-1) || {}).text || "" });
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));

// 核對 1：遊戲內 120 天樣本的價值區是否一致
const sample = JSON.parse(fs.readFileSync(GT + "/days.json", "utf8"));
const byTd = new Map(days.map(d => [d.td, d]));
let same = 0, diff = [];
for (const s of sample) { const a = byTd.get(s.td); if (!a) { diff.push(s.td + " 缺"); continue; }
  if (["VAH", "POC", "VAL"].every(k => a.lv[k] === s.lv[k])) same++; else diff.push(s.td); }
console.log("遊戲樣本價值區一致", same + "/" + sample.length, diff.slice(0, 5).join(" "));

// 核對 2：和 repo 既有的 backtest/i2_v1_trades.csv 比對進場
const csv = fs.readFileSync(path.join(REPO, "backtest", "i2_v1_trades.csv"), "utf8").replace(/^\uFEFF/, "").trim().split("\n").slice(1).map(l => l.split(","));
const bt = new Map(csv.map(r => [r[0], { dir: r[2] === "long" ? 1 : -1, t: r[3], entry: +r[4], why: r[9] }]));
const hm = m => String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
let both = 0, match = 0, onlyCoach = [], onlyBt = [], mism = [];
const coachDays = new Map(out.filter(o => o.trade).map(o => [o.td, o.trade]));
const last = csv.at(-1)[0];
for (const [td, T] of coachDays) { if (td > last) continue; const b = bt.get(td); if (!b) { onlyCoach.push(td); continue; } both++;
  if (b.dir === T.side && b.t === hm(T.t) && Math.abs(b.entry - T.entry) <= .25) match++; else mism.push(td + " coach " + hm(T.t) + "@" + T.entry + " bt " + b.t + "@" + b.entry); }
for (const td of bt.keys()) if (!coachDays.has(td)) onlyBt.push(td);
console.log("既有回測", bt.size, "筆；教練", [...coachDays.keys()].filter(td => td <= last).length, "筆；同一天都有", both, "，進場時間／方向／價格一致", match);
console.log("只有教練有:", onlyCoach.join(" ") || "無");
console.log("只有回測有:", onlyBt.join(" ") || "無");
if (mism.length) console.log("不一致:", mism.slice(0, 8).join(" | "));
