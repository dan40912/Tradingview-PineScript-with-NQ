// 逐日模擬：node autotrade/simulate.js [起 2026-09-01] [迄]
// 輸出 journal/YYYY-MM.md（每天的判斷）、journal/trades.csv、journal/decisions.csv、journal/summary.md
const fs = require("fs"), path = require("path");
const { loadRepo } = require("./data.js"), { replay } = require("./replay.js"), { n0, n2 } = require("./engine.js");
const { dash, hhmm, tradeKey, etOf } = require("./calendar.js");
const cfg = require("./config.json"), OUT = path.join(__dirname, "journal");
const from = +(process.argv[2] || "2026-09-01").replace(/-/g, "");
const nq = loadRepo("NQ"), es = loadRepo("ES");
const lastKey = tradeKey(nq[nq.length - 1].ms), lastM = etOf(nq[nq.length - 1].ms).m;
const complete = lastM >= 959 && lastM < 1080;                       // 最後一個交易日還沒收盤就不算
const to = process.argv[3] ? +process.argv[3].replace(/-/g, "") : (complete ? lastKey : [...new Set(nq.slice(-3000).map((b) => tradeKey(b.ms)))].filter((k) => k < lastKey).pop());
const WARM = nq.findIndex((b) => tradeKey(b.ms) >= from) - 40 * 1380;    // 前面約 40 個交易日只用來算價值區和波動
const start = nq[Math.max(0, WARM)].ms;

const days = new Map(), decs = [], trades = [];
const day = (k) => { if (!days.has(k)) days.set(k, { plan: "（沒有美股盤中資料）", dec: [], lv: null }); return days.get(k); };
const inR = (k) => k >= from && k <= to;
const E = replay(cfg, nq.filter((b) => b.ms >= start && tradeKey(b.ms) <= to), es.filter((b) => b.ms >= start && tradeKey(b.ms) <= to), {
    rthOpen: (e, o) => { if (inR(e.day.key)) { const d = day(e.day.key); d.plan = e.dayPlan(o); d.open = o; d.lv = e.levels(); } },
    decision: (d) => {
        if (inR(d.key)) { day(d.key).dec.push(d); decs.push(d); }
    },
    exit: (d) => { if (inR(d.key)) trades.push(d); }
});
// 停機條件只從模擬起始日開始算（暖機期的單不算）
{
    let streak = 0, cum = 0, halted = "";
    for (const d of trades) {
        d.halted = halted; if (halted) continue;
        streak = d.reason === "止損" ? streak + 1 : 0; cum += d.pnl10;
        if (streak >= cfg.haltConsecutiveStops) halted = `連續 ${streak} 筆止損（${dash(d.key)}）`;
        else if (cum <= -cfg.haltCumLossPer10) halted = `累計 ${n0(cum)}（${dash(d.key)}）`;
    }
    var haltInfo = halted;
}
const usd = (x) => (x >= 0 ? "+$" : "−$") + n0(Math.abs(x));
const wk = (k) => "日一二三四五六"[new Date(dash(k) + "T12:00Z").getUTCDay()];

// ---- 每日日誌 ----
const months = {};
for (const [k, d] of [...days].sort((a, b) => a[0] - b[0])) {
    const L = [`### ${dash(k)}（${wk(k)}）`, ""];
    if (d.lv && !isNaN(d.lv.val)) L.push(`開盤 ${n2(d.open)}｜VAL ${n0(d.lv.val)}・POC ${n0(d.lv.poc)}・VAH ${n0(d.lv.vah)}｜前日高 ${n0(d.lv.pdh)}・低 ${n0(d.lv.pdl)}｜波動 ${d.lv.vol.toFixed(1)} 倍`, "");
    L.push(`**開盤判斷：** ${d.plan}`, "");
    for (const x of d.dec) {
        L.push(`- ${x.time} **${x.kind}** → ${x.text}`);
        if (x.take) L.push(`  - 結果：${hhmm(x.exitMs)} ${x.reason === "止盈" ? "✓" : x.reason === "止損" ? "✗" : "⏱"} ${x.reason} ${n2(x.exit)}（${x.pts >= 0 ? "+" : "−"}${Math.abs(x.pts)} 點；10 口 ${usd(x.pnl10)}；${x.halted ? "上線設定已停機，沒有下單" : `${x.qty} 口 ${usd(x.pnl)}`}）；途中最多逆向 ${n0(x.mae)} 點`);
    }
    if (!d.dec.length) L.push("- 整天沒有出現任何進場點，不交易。");
    const T = d.dec.filter((x) => x.take);
    if (T.length) L.push("", `當日：${T.length} 筆，10 口 ${usd(T.reduce((s, x) => s + x.pnl10, 0))}`);
    L.push("");
    (months[Math.floor(k / 100)] = months[Math.floor(k / 100)] || []).push(L.join("\n"));
}
for (const [m, L] of Object.entries(months)) fs.writeFileSync(path.join(OUT, `${m.slice(0, 4)}-${m.slice(4)}.md`), `# ${m.slice(0, 4)}-${m.slice(4)} 每日判斷（模擬）\n\n時間都是美東。每筆的判斷只用到當下以前的資料。\n\n${L.join("\n")}`);

// ---- CSV ----
const q = (s) => `"${String(s).replace(/"/g, '""')}"`;
fs.writeFileSync(path.join(OUT, "trades.csv"), "\uFEFFdate,kind,dir,entry_et,entry,tp,sl,exit_et,exit,reason,points,mae,pnl_10mnq,live_contracts,pnl_live,vol,why\n" + trades.map((d) => [dash(d.key), d.kind, d.side, d.time, d.entry, d.tp, d.sl, hhmm(d.exitMs), d.exit, d.reason, d.pts, d.mae, d.pnl10.toFixed(2), d.halted ? 0 : d.qty, d.halted ? 0 : d.pnl.toFixed(2), d.vol, q(d.why)].join(",")).join("\n") + "\n");
fs.writeFileSync(path.join(OUT, "decisions.csv"), "\uFEFFdate,time_et,kind,dir,price,take,why,why_not\n" + decs.map((d) => [dash(d.key), d.time, d.kind, d.side, d.ref, d.take ? 1 : 0, q(d.why), q(d.no)].join(",")).join("\n") + "\n");

// ---- 統計 ----
function stat(T, f) {
    let eq = 0, pk = 0, dd = 0, w = 0, run = 0, mr = 0;
    for (const t of T) { const p = f(t); eq += p; pk = Math.max(pk, eq); dd = Math.min(dd, eq - pk); if (p > 0) { w++; run = 0; } else mr = Math.max(mr, ++run); }
    const n = T.length, by = (r) => T.filter((t) => t.reason === r).length;
    return n ? `${n} | ${(100 * w / n).toFixed(1)}% | ${by("止盈")}／${by("止損")}／${by("時間到")} | ${usd(eq / n)} | **${usd(eq)}** | ${dd ? usd(dd) : "$0"} | ${mr} |` : "0 | — | — | — | $0 | $0 | 0 |";
}
const HD = "| | 筆數 | 勝率 | 止盈／止損／時間到 | 每筆 | 合計 | 最大回撤 | 最多連虧 |\n|---|---:|---:|---|---:|---:|---:|---:|\n";
const p10 = (t) => t.pnl10, slip = (t) => t.pnl10 - 40;
const P = [["9/1～11/11（設計時看過）", 0, 20261111], ["**11/12 以後（真正的前進測試）**", 20261112, 1e9], ["全部", 0, 1e9]];
const cut = (T, a, b) => T.filter((t) => t.key >= a && t.key <= b);
const alive = trades.filter((t) => !t.halted);
let S = `# 模擬總結：${dash(from)} ～ ${dash(to)}\n\n共 ${days.size} 個交易日。規則見 [00_事先登記](../00_事先登記.md)，由 \`simulate.js\` 自動產生。\n\n## 帳本 A：固定 10 MNQ（主要結論）\n\n${HD}`;
for (const [n, a, b] of P) S += `| ${n} | ${stat(cut(trades, a, b), p10)}\n`;
S += `| 全部，每筆再滑 2 點 | ${stat(trades, slip)}\n\n## 帳本 B：上線設定（5 MNQ，波動 ≥ 2 倍改 2 口，含停機）\n\n${HD}`;
for (const [n, a, b] of P) S += `| ${n} | ${stat(cut(alive, a, b), (t) => t.pnl)}\n`;
S += `\n停機條件：${haltInfo ? `**觸發：${haltInfo}**，之後 ${trades.length - alive.length} 筆只有紙上、沒有下單。` : "沒有觸發。"}\n\n## 逐月（A）\n\n${HD}`;
for (const m of Object.keys(months)) S += `| ${m.slice(0, 4)}-${m.slice(4)} | ${stat(trades.filter((t) => Math.floor(t.key / 100) == m), p10)}\n`;
S += `\n## 各進場點（A）\n\n${HD}`;
for (const k of [...new Set(trades.map((t) => t.kind))]) S += `| ${k} | ${stat(trades.filter((t) => t.kind === k), p10)}\n`;
S += `| 做多合計 | ${stat(trades.filter((t) => t.dir === 1), p10)}\n| 做空合計 | ${stat(trades.filter((t) => t.dir === -1), p10)}\n`;
const why = {}; for (const d of decs) if (!d.take) { const r = d.no.replace(/[\d,.\-−]+/g, "N").replace(/（.*?）/g, (x) => (x.includes("勢") ? x : "")); why[r] = (why[r] || 0) + 1; }
S += `\n## 看到但不做的 ${decs.filter((d) => !d.take).length} 次\n\n| 原因 | 次數 |\n|---|---:|\n` + Object.entries(why).sort((a, b) => b[1] - a[1]).map(([a, b]) => `| ${a} | ${b} |`).join("\n") + "\n";
const obs = E.observed.filter((t) => inR(t.key) && !require("./calendar.js").isRoll(t.key) && t.why);
const o = (T, f) => stat(T.map((t) => ({ ...t, reason: t.why === "移動停損" ? "止損" : t.why })), f);
S += `\n## 只列示，不下單\n\n${HD}| I2 單獨（10 MNQ） | ${o(obs.filter((t) => t.kind === "I2"), (t) => t.pnl)}\n| 第二層 C1／TD10（5 MNQ，止損含移動停損） | ${o(obs.filter((t) => t.tier === 2), (t) => t.pnl)}\n`;
S += `\n## 逐筆\n\n| 日期 | 點 | 方向 | 進場 | TP | SL | 出場 | 結果 | 10 口 | 上線設定 |\n|---|---|---|---|---:|---:|---|---|---:|---:|\n` + trades.map((d) => `| ${dash(d.key)} | ${d.kind} | ${d.side} | ${d.time} ${n2(d.entry)} | ${n2(d.tp)} | ${n2(d.sl)} | ${hhmm(d.exitMs)} ${n2(d.exit)} | ${d.reason} | ${usd(d.pnl10)} | ${d.halted ? "停機" : `${d.qty} 口 ${usd(d.pnl)}`} |`).join("\n") + "\n";
fs.writeFileSync(path.join(OUT, "summary.md"), S);
console.log(S);
