// 前進測試紀錄器：把新的 1 分 K 交給教練，逐日記下每個決策，寫進 journal.json
// 研究用途，不是投資建議。成交為 1 分 K 模擬，不是券商成交。
//
// 用法：
//   node record.js <1分K.csv[.gz]> [更多檔案…] [--from 2026-10-20] [--contract NQZ26] [--force] [--only i2,hf,rr]
//   （平均振幅要用前 10 個交易日，CSV 請至少包含要記錄日期之前 10 個交易日）
// 支援兩種 CSV：
//   1. repo data/ 格式：timestamp_utc, open, high, low, close, volume, contract, trade_date
//   2. TradingView 匯出：time（Unix 秒或 ISO 時間）, open, high, low, close, Volume（合約用 --contract 指定）
// 已記錄過的日期會跳過（--force 重寫）。規則檔案的指紋（version）一起記下，規則被改過一看就知道。
"use strict";
const fs = require("fs"), path = require("path"), zlib = require("zlib"), crypto = require("crypto");
const GT = path.join(__dirname, "..");
const { runCoach } = require(path.join(GT, "coach_selftest.js"));
const JOURNAL = path.join(__dirname, "journal.json");
// 規則凍結日：穩健＝I2 v1（docs/01_最終結論.md 2026-10-26 起只交易 I2 v1）；高頻＝2026-12-02 加入遊戲
const FREEZE = { i2: "2026-10-26", hf: "2026-12-02", rr: "2026-12-02" };

const args = process.argv.slice(2), opt = { files: [] };
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--from") opt.from = args[++i];
  else if (args[i] === "--contract") opt.contract = args[++i];
  else if (args[i] === "--force") opt.force = true;
  else if (args[i] === "--only") opt.only = args[++i].split(",");
  else opt.files.push(args[i]);
}
if (!opt.files.length) { console.log("用法：node record.js <1分K.csv[.gz]> [--from YYYY-MM-DD] [--contract NQZ26] [--force]"); process.exit(1); }

const version = crypto.createHash("sha256").update(["auto-coach.js", "value-coach.js", "rr-coach.js", "sim.js", "portfolio.js"].map(f => fs.readFileSync(path.join(GT, f), "utf8")).join("\n")).digest("hex").slice(0, 10);

// ---------- 讀 CSV ----------
const fmtET = new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });
function etParts(ms) { const p = Object.fromEntries(fmtET.formatToParts(new Date(ms)).map(x => [x.type, x.value])); return { date: `${p.year}-${p.month}-${p.day}`, h: +p.hour % 24, m: +p.minute }; }
const addDays = (d, n) => { const x = new Date(d + "T12:00:00Z"); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10); };
function sessionDate(et) {   // 18:00 以後算下一個交易日；週五晚上／週六算下週一
  let d = et.h >= 18 ? addDays(et.date, 1) : et.date;
  const wd = new Date(d + "T12:00:00Z").getUTCDay();
  if (wd === 6) d = addDays(d, 2); else if (wd === 0) d = addDays(d, 1);
  return d;
}
const rows = [];
for (const f of opt.files) {
  let text = fs.readFileSync(f); if (f.endsWith(".gz")) text = zlib.gunzipSync(text);
  const lines = text.toString("utf8").replace(/^﻿/, "").trim().split(/\r?\n/);
  const head = lines[0].split(",").map(s => s.trim().toLowerCase()), col = n => head.indexOf(n);
  const repo = col("timestamp_utc") >= 0;
  for (const line of lines.slice(1)) {
    const c = line.split(",");
    const t = repo ? Date.parse(c[col("timestamp_utc")]) : (/^\d+$/.test(c[col("time")]) ? +c[col("time")] * 1000 : Date.parse(c[col("time")]));
    if (!Number.isFinite(t)) continue;
    const et = etParts(t), td = repo ? c[col("trade_date")] : sessionDate(et);
    if (opt.from && td < addDays(opt.from, -25)) continue;   // 多留幾天算平均振幅
    let m = et.h * 60 + et.m; if (et.date < td) m -= 1440;
    rows.push({ t, td, m, o: +c[col("open")], h: +c[col("high")], l: +c[col("low")], c: +c[col("close")], v: +(c[col("volume")] ?? 0) || 0, contract: repo ? c[col("contract")] : (opt.contract || "NQ") });
  }
}
const byT = new Map(rows.map(r => [r.t, r])), sorted = [...byT.values()].sort((a, b) => a.t - b.t);
const days = new Map(); for (const r of sorted) { if (!days.has(r.td)) days.set(r.td, []); days.get(r.td).push(r); }

// ---------- 價值區（與 paper_trading/build_days.py 相同：5 點一格、70%） ----------
function valueArea(x, BIN = 5, FR = 0.7) {
  const prof = new Map();
  for (const b of x) { const a = Math.floor(b.l / BIN), bb = Math.floor(b.h / BIN), nb = bb - a + 1; for (let k = a; k <= bb; k++) prof.set(k, (prof.get(k) || 0) + b.v / nb); }
  const keys = [...prof.keys()].sort((p, q) => p - q), kmin = keys[0], kmax = keys.at(-1); let tot = 0; for (const v of prof.values()) tot += v;
  let poc = kmin, pv = -1; for (const k of keys) if (prof.get(k) > pv) { poc = k; pv = prof.get(k); }
  let lo = poc, hi = poc, acc = pv;
  while (acc < FR * tot && (lo > kmin || hi < kmax)) {
    const lv = prof.has(lo - 1) ? prof.get(lo - 1) : -1, hv = prof.has(hi + 1) ? prof.get(hi + 1) : -1;
    if (hv > lv) { hi++; acc += Math.max(0, hv); } else { lo--; acc += Math.max(0, lv); }
  }
  return { VAL: lo * BIN, POC: poc * BIN, VAH: (hi + 1) * BIN };
}

// ---------- 逐日交給教練 ----------
const journal = fs.existsSync(JOURNAL) ? JSON.parse(fs.readFileSync(JOURNAL, "utf8")) : { note: "GOOD TRADER 前進測試紀錄。成交為 1 分 K 模擬，不是券商成交。研究用途，不是投資建議。", freeze: FREEZE, entries: [] };
journal.freeze = FREEZE;
const tds = [...days.keys()].sort();
let added = 0, skipped = 0;
for (let i = 1; i < tds.length; i++) {
  const td = tds[i]; if (opt.from && td < opt.from) continue;
  const prev = days.get(tds[i - 1]).filter(b => b.m >= 570 && b.m < 960), bars = days.get(td).filter(b => b.m >= -360 && b.m < 960);
  const open = bars.find(b => b.m === 570);
  if (prev.length < 200 || !open || bars.filter(b => b.m >= 570).length < 200) { console.log(td, "資料不足，略過"); continue; }
  const base = bars[0].o, va = valueArea(prev);
  // 平均振幅：前 10 個交易日 09:30–16:00 振幅（高 RR 教練的停損用）
  const ranges = tds.slice(Math.max(0, i - 10), i).map(t => days.get(t).filter(b => b.m >= 570 && b.m < 960)).filter(r => r.length).map(r => Math.max(...r.map(b => b.h)) - Math.min(...r.map(b => b.l)));
  const atr = ranges.length >= 10 ? ranges.reduce((a, b) => a + b, 0) / ranges.length : null;
  const day = { td, prev: tds[i - 1], contract: open.contract, base, sameContract: prev.at(-1).contract === open.contract, atr,
    lv: { ...va, PDH: Math.max(...prev.map(b => b.h)), PDL: Math.min(...prev.map(b => b.l)), PDC: prev.at(-1).c },
    bars: bars.map(b => [b.m, ...[b.o, b.h, b.l, b.c].map(v => Math.round((v - base) * 4)), b.v]) };
  for (const strategy of ["i2", "hf", "rr"].filter(s => !opt.only || opt.only.includes(s))) {
    const idx = journal.entries.findIndex(e => e.td === td && e.strategy === strategy);
    if (idx >= 0 && !opt.force) { skipped++; continue; }
    const s = runCoach(day, strategy);
    const all = s.trades.concat(s.trade && !s.trades.some(t => t.t === s.trade.t) ? [s.trade] : []);
    const entry = { td, strategy, version, forward: td > FREEZE[strategy], recordedAt: new Date().toISOString(), contract: day.contract, open: open.o,
      levels: { VAH: va.VAH, POC: va.POC, VAL: va.VAL }, sameContract: day.sameContract,
      log: s.log.map(l => ({ t: l.t, text: l.text, kind: l.kind })),
      trades: all.filter(t => t.result).map(t => ({ n: t.n || 1, side: t.side, inst: t.inst, qty: t.qty, t: t.t, entry: t.entry, tp: t.tp, sl: t.sl, tOut: t.result.t, exit: t.result.exit, why: t.result.why, pts: t.result.pts, net: t.result.net, reason: t.reason })) };
    if (idx >= 0) journal.entries[idx] = entry; else journal.entries.push(entry);
    added++;
  }
}
journal.entries.sort((a, b) => a.td.localeCompare(b.td) || a.strategy.localeCompare(b.strategy));
journal.updatedAt = new Date().toISOString();
fs.writeFileSync(JOURNAL, JSON.stringify(journal, null, 1));
for (const st of ["i2", "hf", "rr"]) {
  const fw = journal.entries.filter(e => e.strategy === st && e.forward), tr = fw.flatMap(e => e.trades), net = tr.reduce((a, t) => a + t.net, 0);
  console.log(`${{ i2: "穩健", hf: "高頻", rr: "高 RR" }[st]}：前進測試 ${fw.length} 天、${tr.length} 筆、勝 ${tr.filter(t => t.net > 0).length}、淨 ${net >= 0 ? "+" : "−"}$${Math.abs(net).toFixed(2)}（規則凍結 ${FREEZE[st]} 之後）`);
}
console.log(`新增／更新 ${added} 筆紀錄、略過 ${skipped} 筆；規則版本 ${version}；寫入 ${path.relative(process.cwd(), JOURNAL)}`);
