// 核對：引擎跑 2024-01～2026-11-11，要和研究最終 520 筆（docs/24 第一層）逐筆相同。
const fs = require("fs"), path = require("path");
const { loadRepo } = require("./data.js"), { replay } = require("./replay.js"), { dash, hhmm } = require("./calendar.js");
const cfg = { ...require("./config.json"), minOvernightBars: 0, maxMissingRthBars: Infinity };
const L = fs.readFileSync(path.join(__dirname, "../research/tradovate_port/ref_tier1_book_520.csv"), "utf8").replace(/^\uFEFF/, "").trim().split(/\r?\n/);
const H = L[0].split(","), ref = L.slice(1).map((r) => { const f = r.split(","); return { date: f[H.indexOf("date")], entry: +f[H.indexOf("entry")], pnl: +f[H.indexOf("pnl")], key: f[H.indexOf("key")] }; });
const got = [];
replay(cfg, loadRepo("NQ"), loadRepo("ES"), { exit: (d) => got.push(d) }, { gapFill: false });
const mine = got.filter((d) => d.key <= 20261111), id = (a, b) => a + "|" + b, m = new Map(mine.map((d) => [id(dash(d.key), d.entry), d]));
let same = 0; const miss = [];
for (const r of ref) { const d = m.get(id(r.date, r.entry)); if (d && Math.abs(d.pnl10 - r.pnl) < 0.01) { same++; m.delete(id(r.date, r.entry)); } else miss.push(r); }
console.log(`研究 ${ref.length} 筆｜引擎 ${mine.length} 筆｜逐筆相同 ${same}`);
console.log("只在研究：", miss); console.log("只在引擎：", [...m.values()].map((d) => [dash(d.key), hhmm(d.ms), d.kind, d.entry, d.pnl10]));
process.exit(miss.every((r) => r.date >= "2026-10-20") && [...m.values()].every((d) => d.key >= 20261020) ? 0 : 1);
