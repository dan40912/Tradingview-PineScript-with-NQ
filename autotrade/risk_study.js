// 回撤研究（規則見 01_回撤研究_事先登記.md）。用法：node autotrade/risk_study.js
const fs = require("fs"), path = require("path");
const { loadRepo } = require("./data.js"), { replay } = require("./replay.js"), { tradeKey } = require("./calendar.js"), { n0 } = require("./engine.js");
const NQ = loadRepo("NQ"), D = [], END = 20261223;
replay(require("./config.json"), NQ, loadRepo("ES"), { decision: (d) => { if (d.take && d.key <= END) D.push(d); } });
const at = new Map(NQ.map((b, i) => [b.ms, i]));
const days = [...new Set(NQ.map((b) => tradeKey(b.ms)))].filter((k) => k <= END);
const clip = (v) => Math.min(3, Math.max(1, v || 1));
const usd = (x) => (x < 0 ? "−$" : "+$") + n0(Math.abs(x));

let mfe = 0;                      // 上一次 exitOf 的最大浮盈
function exitOf(d, tp, sl) {      // 回傳 [點數, 最大逆向]
    let mae = 0; mfe = 0;
    for (let i = at.get(d.ms); i < NQ.length; i++) {
        const b = NQ[i], s = d.dir, e = d.ref;
        if (b.ms > d.deadline) return [s * (b.o - e), mae];
        const bad = s === 1 ? e - b.l : b.h - e, good = s === 1 ? b.h - e : e - b.l;
        mae = Math.max(mae, bad); mfe = Math.min(tp, Math.max(mfe, good));
        if (bad >= sl) { const g = -s * (b.o - e), loss = b.ms > d.ms && g > sl ? g : sl; return [-loss, loss]; }
        if (good >= tp) return [tp, mae];
        if (b.ms === d.deadline) return [s * (b.c - e), mae];
    }
    throw new Error("資料結束前沒有出場");
}
const X = {
    "55/145（現行）": () => [55, 145], "55/100": () => [55, 100], "40/100": () => [40, 100],
    "80/100": () => [80, 100], "55/200": () => [55, 200], "隨波動縮放": (v) => [55 * v, 145 * v]
};
const T = {};
for (const [n, f] of Object.entries(X)) T[n] = D.map((d) => {
    const v = clip(d.vol), [tp, sl] = f(v), [p, mae] = exitOf(d, tp, sl);
    return { key: d.key, v, p, mae, mfe };
});
function mult(mode, t, st, cushion) {
    let q = mode === "S0" ? 1 : 1 / t.v;
    if (mode === "S2" && st.run >= 2) q /= 2;
    if (mode === "S3") { const u = (st.pk - st.eq) / cushion; q *= u > 2 / 3 ? 0.25 : u > 1 / 3 ? 0.5 : 1; }
    return q;
}
function run(tr, mode, base, cushion) {
    const s = { eq: 0, pk: 0, run: 0 }; let dd = 0, w = 0;
    for (const t of tr) {
        const pnl = base * mult(mode, t, s, cushion) * (t.p * 2 - 4.8);
        s.eq += pnl; s.pk = Math.max(s.pk, s.eq); dd = Math.max(dd, s.pk - s.eq);
        if (pnl > 0) { w++; s.run = 0; } else s.run++;
    }
    return { n: tr.length, w: w / tr.length, tot: s.eq, dd, r: s.eq / dd };
}
const P = [["2024～2025（挑選）", 0, 20251231], ["2026-01～11-11", 20260101, 20261111], ["11/12～12/23", 20261112, END]];
const all = [];
for (const x of Object.keys(X)) for (const m of ["S0", "S1", "S2", "S3"])
    all.push({ x, m, r: P.map(([, a, b]) => run(T[x].filter((t) => t.key >= a && t.key <= b), m, 10, 12000)) });
all.sort((a, b) => b.r[0].r - a.r[0].r);
const cell = (o) => `${o.n} 筆 ${(o.w * 100).toFixed(0)}% ${usd(o.tot)}／−$${n0(o.dd)}（**${o.r.toFixed(1)}**）`;
let S = "# 回撤研究結果\n\n由 `risk_study.js` 產生。基準 10 MNQ；每格是「合計／最大回撤（比值）」，依挑選期比值排序。S3 在這張表的緩衝是 $12,000。\n\n";
S += `| 出場 | 口數 | ${P.map((p) => p[0]).join(" | ")} |\n|---|---|---|---|---|\n`;
S += all.map((a) => `| ${a.x} | ${a.m} | ${a.r.map(cell).join(" | ")} |`).join("\n") + "\n";

// ---- 帳戶存活 ----
let seed = 1;
const rnd = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; };
// strict＝最高點含浮盈，且單日（含浮虧）到 −$3,000 強平、當天停止
function survive(tr, mode, base, cushion, edge, strict) {
    const mean = tr.reduce((s, t) => s + t.p - 2.4, 0) / tr.length;
    const by = new Map(days.map((k) => [k, []]));
    for (const t of tr) by.get(t.key).push({ ...t, p: t.p - mean * (1 - edge) });
    const L = days.map((k) => by.get(k)), fin = []; let bust = 0; seed = 1;
    for (let r = 0; r < 5000; r++) {
        const s = { eq: 0, pk: 0, pk0: 0, run: 0 }; let dead = false;
        for (let d = 0, j = 0; d < 250 && !dead; d++) {
            if (d % 20 === 0) j = Math.floor(rnd() * (L.length - 20));
            const d0 = s.eq;
            for (const t of L[j++]) {
                if (strict && s.eq - d0 <= -3000) break;
                const q = Math.max(1, Math.round(base * mult(mode, t, s, cushion)));
                if (strict) s.pk0 = s.pk = Math.max(s.pk, s.eq + q * t.mfe * 2);
                if (s.eq - q * t.mae * 2 <= s.pk0 - cushion) { dead = true; break; }
                let pnl = q * (t.p * 2 - 4.8);
                if (strict && s.eq - d0 - q * t.mae * 2 <= -3000) pnl = -3000 - (s.eq - d0) - q * 4.8;
                s.eq += pnl;
                if (pnl > 0) s.run = 0; else s.run++;
            }
            s.pk = Math.max(s.pk, s.eq); s.pk0 = s.pk;
        }
        if (dead) { bust++; fin.push(-cushion); } else fin.push(s.eq);
    }
    fin.sort((a, b) => a - b);
    return `${(bust / 50).toFixed(0)}%／${usd(fin[2500])}`;
}
if (process.argv.includes("--strict")) {
    let R = "# 帳戶存活（你的帳戶規則，嚴格版）\n\n單日 −$3,000 強平；從最高點（含浮盈）回落 $6,000 出局；250 個交易日；5,000 次重排。每格是「出局機率／損益中位數」。由 `risk_study.js --strict` 產生。\n\n| 做法 | 基準口數 | 歷史優勢 | 優勢打對折 | 沒有優勢 |\n|---|---:|---|---|---|\n";
    for (const [n, m] of [["固定口數", "S0"], ["隨波動與回撤縮小", "S3"]]) for (const b of [3, 4, 5, 6, 7])
        R += `| ${n} | ${b} | ${[1, 0.5, 0].map((e) => survive(T["55/145（現行）"], m, b, 6000, e, true)).join(" | ")} |\n`;
    fs.writeFileSync(path.join(__dirname, "03_帳戶存活_嚴格版.md"), R); console.log(R); process.exit(0);
}
const best = all[0];
const C = [["現行 55/145 S0", "55/145（現行）", "S0"], ["55/145 S1", "55/145（現行）", "S1"], ["55/145 S3", "55/145（現行）", "S3"], [`挑中：${best.x} ${best.m}`, best.x, best.m]];
S += "\n## 帳戶存活：緩衝 $6,000，一年（250 個交易日）\n\n每格是「爆倉機率／損益中位數」。口數四捨五入到整數，最少 1 口。\n\n| 組合 | 基準口數 | 歷史優勢 | 優勢打對折 | 沒有優勢 |\n|---|---:|---|---|---|\n";
for (const [n, x, m] of C) for (const b of [2, 3, 4, 5, 7, 10])
    S += `| ${n} | ${b} | ${[1, 0.5, 0].map((e) => survive(T[x], m, b, 6000, e)).join(" | ")} |\n`;
fs.writeFileSync(path.join(__dirname, "02_回撤研究_結果.md"), S);
console.log(S);
