// 全 AI 回測：把歷史交易日逐分鐘回放，在每根 5 分 K 收盤問 AI（和遊戲同一套程式），
// 同一批日子也跑三種教學模式教練，最後比較勝率與損益。研究用途，不是投資建議。
//
//   node ai/backtest.mjs --mock                    # 模擬 AI（不花錢，用來檢查流程）
//   node ai/backtest.mjs --days 30 --from 2026-01-01   # 真的 AI：只跑 2026 年的 30 天（需要 API 金鑰）
// 選項：--days N（預設全部）--from／--to YYYY-MM-DD --seed 1 --effort low|medium|high --every 5|1
//       --concurrency 4 --data 檔案（預設 days.json 的 120 個樣本日）--yes（不先顯示費用估計就直接跑）
// 結果寫到 ai/logs/backtest-時間.json（含每一次 AI 判斷的輸入與輸出）。
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { decide } from "./decide.mjs";

const here = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(here, "..");
const require = createRequire(import.meta.url);
const X = require(path.join(ROOT, "sim.js"));
globalThis.ExamSim = X;
new Function(fs.readFileSync(path.join(ROOT, "portfolio.js"), "utf8"))();
const ValueCoach = require(path.join(ROOT, "value-coach.js")), RRCoach = require(path.join(ROOT, "rr-coach.js"));
const AICoach = require(path.join(ROOT, "ai-coach.js")), AutoCoach = require(path.join(ROOT, "auto-coach.js"));
const { runCoach } = require(path.join(ROOT, "coach_selftest.js"));
const meta = (() => { const w = {}; new Function("window", fs.readFileSync(path.join(ROOT, "coach-metadata.js"), "utf8"))(w); return w; })();

const args = process.argv.slice(2), arg = (n, d) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : d; };
const MOCK = args.includes("--mock"), EFFORT = arg("--effort", "low"), EVERY = Number(arg("--every", 5)) === 1 ? 1 : 5;
const CONC = Math.max(1, Number(arg("--concurrency", 4))), SEED = Number(arg("--seed", 1));
const COMM = { NQ: 2.25, MNQ: 0.75 }, RISK = 3000, SIZE = { inst: "NQ", qty: 1 };

// ---------- 選日子 ----------
const dataFile = arg("--data", path.join(ROOT, "days.json"));
let days = JSON.parse(fs.readFileSync(dataFile, "utf8")).map(d => ({ ...d, sameContract: d.sameContract ?? meta.CoachContracts[d.td] ?? null, atr: d.atr ?? meta.CoachATR[d.td] }));
days = days.filter(d => d.sameContract === true && d.atr > 0 && (!arg("--from") || d.td >= arg("--from")) && (!arg("--to") || d.td <= arg("--to")));
let s = SEED; const rand = () => ((s = (s * 1103515245 + 12345) >>> 0) / 4294967296);
for (let i = days.length - 1; i > 0; i--) { const j = Math.floor(rand() * (i + 1)); [days[i], days[j]] = [days[j], days[i]]; }
if (arg("--days")) days = days.slice(0, Number(arg("--days")));
days.sort((a, b) => a.td.localeCompare(b.td));

// ---------- 一天的全 AI 回放 ----------
async function runAIDay(day, audit) {
  const bars = X.decode(day), sim = X.create({ inst: "NQ", maxLoss: RISK, comm: { ...COMM } }), R = AutoCoach.RULES.ai, decisions = {};
  const visibleAt = m => { const v = bars.filter(b => b.m < m); const cur = bars.find(b => b.m === m); if (cur) v.push({ m: cur.m, o: cur.o }); return v; };
  const remaining = () => Math.max(0, RISK + Math.min(0, sim.dayPnl()));
  const coach = AutoCoach.create({ sim, comm: () => COMM, onAction() {}, rule: () => R, size: () => SIZE, remaining,
    evaluate: (minute, o) => AICoach.evaluate(day, visibleAt(minute), minute - 1, { ...o, decisions, every: EVERY }) });
  let calls = 0, cost = 0, ms = 0, i = bars.findIndex(b => b.m >= 570);
  sim.tick(bars[i - 1].c, bars[i - 1].m + .999, true);
  for (; i < bars.length && bars[i].m <= R.exitMinute + 1; i++) {
    const b = bars[i];
    sim.tick(b.o, b.m, true); coach.sync();
    if (AICoach.shouldAsk(b.m, { coachState: coach.state, rule: R, locked: sim.S.locked, every: EVERY, decided: !!decisions[b.m] })) {
      const vis = visibleAt(b.m);
      const snap = AICoach.snapshot(day, vis, b.m, AICoach.context(day, vis, b.m, { atr: day.atr, coachState: coach.state, rule: R, pnl: sim.dayPnl(), remaining: remaining(), size: SIZE, ValueCoach, RRCoach }));
      const out = await decide(snap, { mock: MOCK, effort: EFFORT });
      decisions[b.m] = out.decision; calls++; cost += out.meta?.cost_usd || 0; ms += out.meta?.latency_ms || 0;
      audit.push({ td: day.td, m: b.m, snapshot: snap, decision: out.decision, meta: out.meta });
    }
    coach.onBarOpen(b.m);
    for (const q of X.barPath(b, 30).slice(1)) { sim.tick(q.p, b.m + q.f * .999, false); coach.sync(); }
    coach.onBarClose(b.m);
  }
  const trades = coach.state.trades.filter(t => t.result).map(t => ({ td: day.td, t: t.t, side: t.side, entry: t.entry, sl: t.sl, tp: t.tp, why: t.result.why, net: t.result.net,
    confidence: decisions[t.t]?.confidence ?? null, agreesWithRule: !!(decisions[t.t] && /I2|C1|價值區|跳空/.test(decisions[t.t].reason)) }));
  return { trades, calls, cost, ms };
}

// ---------- 統計 ----------
const stat = ts => { const n = ts.length, w = ts.filter(t => t.net > 0).length, s = ts.reduce((a, t) => a + t.net, 0);
  return { trades: n, wins: w, winRate: n ? w / n : null, avgNet: n ? s / n : null, total: s }; };
const fmt = (name, st, extra = "") => `${name.padEnd(10)} ${String(st.trades).padStart(4)} 筆  勝率 ${st.winRate == null ? "  —" : (100 * st.winRate).toFixed(1).padStart(5) + "%"}  每筆 ${st.avgNet == null ? "—" : (st.avgNet >= 0 ? "+$" : "−$") + Math.abs(st.avgNet).toFixed(0)}  合計 ${(st.total >= 0 ? "+$" : "−$") + Math.abs(st.total).toFixed(0)}${extra}`;

// 費用估計（真的 AI）
const estCalls = days.length * (EVERY === 1 ? 145 : 29) * 0.8, estCost = estCalls * 0.008;
console.log(`${days.length} 天（${days[0]?.td} ～ ${days.at(-1)?.td}），${MOCK ? "模擬 AI" : "Claude Sonnet 5.5（effort " + EFFORT + "）"}，每根 ${EVERY} 分 K 判斷一次`);
if (!MOCK) {
  console.log(`估計最多約 ${Math.round(estCalls)} 次呼叫、約 $${estCost.toFixed(2)}（實際通常較少：進場後到出場前不會再問）`);
  if (!args.includes("--yes")) { console.log("確認費用後加上 --yes 再執行一次。"); process.exit(0); }
}

const audit = [], ai = [], perDay = []; let calls = 0, cost = 0, ms = 0, done = 0;
const queue = days.slice();
await Promise.all(Array.from({ length: CONC }, async () => {
  while (queue.length) {
    const day = queue.shift(), r = await runAIDay(day, audit);
    ai.push(...r.trades); calls += r.calls; cost += r.cost; ms += r.ms; perDay.push({ td: day.td, trades: r.trades.length, net: r.trades.reduce((a, t) => a + t.net, 0) });
    if (++done % 10 === 0 || done === days.length) process.stdout.write(`  ${done}/${days.length} 天，AI 已判斷 ${calls} 次，約 $${cost.toFixed(2)}\n`);
  }
}));
ai.sort((a, b) => a.td.localeCompare(b.td) || a.t - b.t);
const rules = {}; for (const key of ["i2", "hf", "rr"]) rules[key] = stat(days.flatMap(d => { const st = runCoach(d, key); return st.trades.filter(t => t.result).map(t => ({ net: t.result.net })); }));
const aiStat = stat(ai);
console.log("\n同一批日子、1 口 NQ、遊戲手續費：");
console.log(fmt("全 AI", aiStat, `  （判斷 ${calls} 次、約 $${cost.toFixed(2)}、平均 ${calls ? (ms / calls / 1000).toFixed(1) : "—"} 秒）`));
console.log(fmt("教學-穩健", rules.i2)); console.log(fmt("教學-高頻", rules.hf)); console.log(fmt("教學-高 RR", rules.rr));
const agree = ai.filter(t => t.agreesWithRule).length;
console.log(`\nAI 的進場中，理由引用 I2／C1 條件的：${agree}/${ai.length}`);
for (const [lo, hi] of [[60, 70], [70, 80], [80, 101]]) { const g = stat(ai.filter(t => t.confidence >= lo && t.confidence < hi)); if (g.trades) console.log(`  信心 ${lo}～${Math.min(hi, 100)}：${g.trades} 筆、勝率 ${(100 * g.winRate).toFixed(0)}%、每筆 ${g.avgNet >= 0 ? "+" : "−"}$${Math.abs(g.avgNet).toFixed(0)}`); }
const out = path.join(here, "logs", `backtest-${new Date().toISOString().replace(/[:.]/g, "-")}${MOCK ? "-mock" : ""}.json`);
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify({ settings: { mock: MOCK, effort: EFFORT, every: EVERY, days: days.map(d => d.td), seed: SEED }, summary: { ai: aiStat, rules, calls, cost }, trades: ai, perDay, audit }, null, 1));
console.log("\n結果與每次 AI 判斷寫在 " + path.relative(process.cwd(), out));
