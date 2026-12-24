// 五輪測試。V19=<資料夾> node rounds.js [1|2|4]（3、5 併在 2 之後）
const L = require("./lib.js"), fs = require("fs"), path = require("path"), { Worker, isMainThread, parentPort, workerData } = require("worker_threads");
const { K6, BASE, pc, us, inR } = L, DEV = [20240101, 20251231], CON = [20260101, 20261111], FWD = [20261112, 20261223], ALL = [20240101, 20261111];
const S = L.load("NQ"), D = L.days(), dR = (r) => D.filter((k) => k >= r[0] && k <= r[1]);
const grid = []; for (let b = 1; b < 64; b++) for (const [tp, sl, m] of [[55, 145, 1], [55, 200, 0.7]]) for (const [t2, rs] of [[[], [0]], [["C1"], [.2, .4, .6]], [["TD10"], [.2, .4, .6]], [["C1", "TD10"], [.2, .4, .6]]]) for (const r of rs)
    grid.push({ kinds: K6.filter((_, i) => b >> i & 1), t2, r, tp, sl, m });
const name = (C) => `${C.kinds.length === 6 ? "六點" : C.kinds.join("+")}｜${C.t2.length ? C.t2.join("+") + "×" + C.r : "無第二層"}｜${C.tp}/${C.sl}${C.m !== 1 ? "×" + C.m : ""}`;
if (!isMainThread) {
    const { from, to, ranges, N } = workerData, R = [];
    for (let i = from; i < to; i++) { const B = L.book(S, grid[i]); R.push(ranges.map((r) => { const b = B.filter(inR(...r)); return b.length < 5 ? { win: 0, dead: 0 } : L.account(b, dR(r), { N }); })); }
    parentPort.postMessage(R); return;
}
const scan = (ranges, N) => Promise.all([0, 1, 2, 3].map((w) => new Promise((ok, no) => { const q = grid.length / 4, x = new Worker(__filename, { workerData: { from: w * q, to: (w + 1) * q, ranges, N } }); x.on("message", ok); x.on("error", no); }))).then((a) => a.flat());
let O = ""; const say = (s) => { O += s + "\n"; console.log(s); };
const save = (n) => fs.writeFileSync(path.join(process.env.V19, `round${n}.md`), O);
function mt(a) { const n = a.length, m = a.reduce((x, y) => x + y, 0) / n, s = Math.sqrt(a.reduce((x, y) => x + (y - m) ** 2, 0) / (n - 1)); return { n, m, t: m / s * Math.sqrt(n) }; }
const cell = (a) => a.length < 2 ? "—" : (({ n, m, t }) => `${n} 筆 ${m > 0 ? "+" : ""}${m.toFixed(1)}（t ${t.toFixed(1)}）`)(mt(a));
function r1() {
    say("## 第 1 輪 A：比「同一分鐘反方向」好多少（點／筆，已消掉市場漲跌）\n\n| 點 | 2024～2025 | 2026-01～11-11 | 11/12 後 | ES 2024～2025 | ES 2026-01～12-23 |\n|---|---|---|---|---|---|");
    const E = L.load("ES"), pd = (S, k, r) => S.filter((t) => t.ok && t.tier !== 2 && (!k || t.kind === k) && inR(...r)(t)).map((t) => (L.exitOf(t, 55, 145).p - L.exitOf(t, 55, 145, { dir: -t.dir }).p) / 2);
    for (const k of [...K6, null]) say(`| ${k || "**合計**"} | ${[[S, DEV], [S, CON], [S, FWD], [E, DEV], [E, [20260101, 20261223]]].map(([s, r]) => cell(pd(s, k, r))).join(" | ")} |`);
    const T = S.filter((t) => t.ok && t.tier !== 2); for (const t of T) { const x = L.exitOf(t, 55, 145); t.p = x.p; t.xms = x.exitMs; }
    for (const t of T) { const pr = T.filter((q) => q.xms < t.ms).pop(); t.prev = pr ? +(pr.p > 0) : NaN; }
    const F = { dist: "進場離價位距離", depth: "掃過價位的深度", outMin: "在價位外待多久", drive5: "開盤 5 分鐘方向", onRange: "夜盤振幅", vaW: "價值區寬度", closeLoc: "前一日收盤位置", rs: "NQ 相對 ES 強弱", mins: "開盤後幾分鐘", prev: "前一筆輸贏", gap: "開盤缺口", vol5: "開盤 5 分鐘量" };
    const dev = T.filter(inR(...DEV)), con = T.filter(inR(...CON)), fwd = T.filter(inR(...FWD)), cuts = [];
    for (const f in F) { const v = dev.map((t) => t[f]).filter((x) => !isNaN(x)).sort((a, b) => a - b), q1 = f === "prev" ? 0.5 : v[Math.floor(v.length / 3)], q2 = f === "prev" ? 0.5 : v[Math.floor(v.length * 2 / 3)]; cuts.push([f, "去掉最低", (t) => t[f] < q1, q1], [f, "去掉最高", (t) => t[f] > q2, q2]); }
    const tt = (P, M) => { let a = 0, b = 0, na = 0, nb = 0, a2 = 0, b2 = 0; for (let i = 0; i < P.length; i++) if (M[i]) { b += P[i]; b2 += P[i] ** 2; nb++; } else { a += P[i]; a2 += P[i] ** 2; na++; } const ma = a / na, mb = b / nb; return (ma - mb) / Math.sqrt((a2 / na - ma * ma) / na + (b2 / nb - mb * mb) / nb); };
    const P = dev.map((t) => t.p), Ms = cuts.map((c) => dev.map(c[2])), t0 = Ms.map((M) => tt(P, M)); L.setSeed(3); const mx = [];
    for (let k = 0; k < 2000; k++) { const q = [...P]; for (let i = q.length - 1; i > 0; i--) { const j = Math.floor(L.rnd() * (i + 1)); [q[i], q[j]] = [q[j], q[i]]; } mx.push(Math.max(...Ms.map((M) => tt(q, M)))); }
    const av = (A) => A.length ? (A.reduce((s, t) => s + t.p, 0) / A.length).toFixed(1) : "—", wr = (A) => A.length ? Math.round(A.filter((t) => t.p > 0).length / A.length * 100) + "%" : "—";
    say("\n## 第 1 輪 B：24 種過濾（每筆點數，留下／去掉）\n\n| 過濾 | 門檻 | 2024～25 留下 | 去掉 | t | 校正後 p | 2026 留下 | 去掉 | 11/12 後 留下 | 去掉 | 通過 |\n|---|---:|---|---|---:|---:|---|---|---|---|---|");
    cuts.map((c, i) => ({ c, t: t0[i], p: mx.filter((x) => x >= t0[i]).length / 2000 })).sort((a, b) => b.t - a.t).forEach(({ c, t, p }) => {
        const g = (A) => { const k = A.filter((x) => !c[2](x)), d = A.filter(c[2]); return `${k.length} 筆 ${wr(k)} ${av(k)} | ${d.length} 筆 ${wr(d)} ${av(d)}`; }, ck = +av(con.filter((x) => !c[2](x))), cd = +av(con.filter(c[2]));
        say(`| ${F[c[0]]}：${c[1]} | ${c[3].toFixed(2)} | ${g(dev)} | ${t.toFixed(2)} | ${p.toFixed(2)} | ${g(con)} | ${g(fwd)} | ${p < 0.1 && ck > cd ? "✓" : "✗"} |`);
    });
    save(1);
}
const line = (C, r, opt = {}, src = S, dd = dR(r)) => { const b = L.book(src, C, opt).filter(inR(...r)), s = L.stat(b), a = L.account(b, dd, { N: 5000 }), f = L.account(b, dd, { N: 5000, edge: 1 }), z = L.account(b, dd, { N: 5000, edge: 0 }); return { s, a, f, z, txt: `${s.n} | ${pc(s.wr)} | ${us(s.sum)} | −$${Math.round(s.dd).toLocaleString("en-US")} | ${pc(f.win)}／${pc(f.dead)} | **${pc(a.win)}／${pc(a.dead)}** | ${pc(z.win)}／${pc(z.dead)}` }; };
const H = "筆數 | 勝率 | 合計（10 MNQ） | 最大回撤 | 達標／出局：歷史 | 優勢對折 | 沒優勢 |\n|---|---:|---:|---:|---:|---|---|---|";
async function r2() {
    const R = await scan([DEV, CON], 2000), ib = grid.findIndex((C) => C.kinds.length === 6 && !C.t2.length && C.m === 1), ord = grid.map((_, i) => i).sort((a, b) => R[b][0].win - R[a][0].win);
    say(`## 第 2 輪：1,260 種組合\n\n挑選期第一名：**${name(grid[ord[0]])}**（基準排第 ${ord.indexOf(ib) + 1}）\n`);
    say("| 挑選期前 12 名 | 挑選期達標率 | 出局 | 2026 達標率 | 出局 |\n|---|---:|---:|---:|---:|"); for (const i of [...ord.slice(0, 12), ib]) say(`| ${i === ib ? "**基準** " : ""}${name(grid[i])} | ${pc(R[i][0].win)} | ${pc(R[i][0].dead)} | ${pc(R[i][1].win)} | ${pc(R[i][1].dead)} |`);
    const rk = (c) => { const o = R.map((r, i) => [r[c].win, i]).sort((a, b) => a[0] - b[0]), q = []; o.forEach(([, i], k) => q[i] = k); return q; }, a = rk(0), b = rk(1), n = a.length; say(`\n挑選期與 2026 的名次相關：${(1 - 6 * a.reduce((s, x, i) => s + (x - b[i]) ** 2, 0) / (n * (n * n - 1))).toFixed(2)}；勝過基準的組合：挑選期 ${R.filter((r) => r[0].win > R[ib][0].win).length}、2026 ${R.filter((r) => r[1].win > R[ib][1].win).length}、兩段都勝 ${R.filter((r) => r[0].win > R[ib][0].win && r[1].win > R[ib][1].win).length}`);
    say("\n### 每個零件的平均效果（其他條件相同，有它減沒有它的達標率）\n\n| 零件 | 挑選期 | 2026 |\n|---|---:|---:|");
    const m = (f, c) => { const x = R.filter((_, i) => f(grid[i])).map((r) => r[c].win); return x.reduce((s, v) => s + v, 0) / x.length; };
    for (const k of K6) say(`| ${k} | ${[0, 1].map((c) => pc(m((C) => C.kinds.includes(k), c) - m((C) => !C.kinds.includes(k), c))).join(" | ")} |`);
    for (const [q, f] of [["C1", (C) => C.t2.join() === "C1"], ["TD10", (C) => C.t2.join() === "TD10"], ["C1+TD10", (C) => C.t2.length === 2]]) for (const r of [.2, .4, .6]) say(`| ${q}×${r} | ${[0, 1].map((c) => pc(m((C) => f(C) && C.r === r, c) - m((C) => !C.t2.length, c))).join(" | ")} |`);
    say(`| 55/200×0.7 取代 55/145 | ${[0, 1].map((c) => pc(m((C) => C.m !== 1, c) - m((C) => C.m === 1, c))).join(" | ")} |`);
    const W = grid[ord[0]]; fs.writeFileSync(path.join(process.env.V19, "winner.json"), JSON.stringify(W));
    say(`\n### 入選 vs 基準\n\n| | 期間 | ${H.replace("|---|", "|---|---|")}`);
    for (const [q, r] of [["2024～2025", DEV], ["2026-01～11-11", CON], ["11/12 後", FWD]]) for (const [z, C] of [["入選", W], ["基準", BASE]]) say(`| ${z} | ${q} | ${line(C, r).txt} |`);
    save(2); O = "";
    const E = L.load("ES"); say(`## 第 3 輪：搬到 ES（同一支程式、同樣點數，換成 ES 價格）\n\n| | 期間 | ${H.replace("|---|", "|---|---|")}`);
    for (const [q, r] of [["2024～2025", DEV], ["2026-01～12-23", [20260101, 20261223]]]) for (const [z, C] of [["入選", W], ["基準", BASE], ["只有 C1", { ...BASE, kinds: [], t2: ["C1"], r: .4 }], ["只有 TD10", { ...BASE, kinds: [], t2: ["TD10"], r: .4 }], ...K6.map((k) => [k, { ...BASE, kinds: [k] }])]) say(`| ${z} | ${q} | ${line(C, r, {}, E).txt} |`);
    save(3); O = "";
    say("## 第 5 輪：壓力測試（2026-01～11-11）\n\n| | 組合 | " + H.replace("|---|", "|---|---|"));
    for (const [q, o] of [["原始", {}], ["每筆多滑 2 點", { slip: 2 }], ["TP 要穿過 1 跳", { thru: .25 }], ["晚 1 分鐘進場", { late: 1 }]]) for (const [z, C] of [["入選", W], ["基準", BASE]]) say(`| ${q} | ${z} | ${line(C, CON, o).txt} |`);
    for (const [z, C] of [["入選", W], ["基準", BASE]]) { const b = L.book(S, C).filter(inR(...CON)).sort((x, y) => y.p * y.m - x.p * x.m), c = b.slice(Math.ceil(b.length * .05)).sort((x, y) => x.ms - y.ms), a = L.account(c, dR(CON), { N: 5000 }); say(`| 去掉最好的 5% | ${z} | ${c.length} | ${pc(L.stat(c).wr)} | ${us(L.stat(c).sum)} | −$${Math.round(L.stat(c).dd)} | — | **${pc(a.win)}／${pc(a.dead)}** | — |`); }
    say("\n| 半年 | 入選：合計／回撤 | 比值 | 基準：合計／回撤 | 比值 | 入選較好 |\n|---|---|---:|---|---:|---|");
    for (const r of [[20240101, 20240630], [20240701, 20241231], [20250101, 20250630], [20250701, 20251231], [20260101, 20260630], [20260701, 20261111], FWD]) { const [a, b] = [W, BASE].map((C) => L.stat(L.book(S, C).filter(inR(...r)))); say(`| ${r[0]}～${r[1]} | ${us(a.sum)}／−$${Math.round(a.dd)} | ${a.rr.toFixed(2)} | ${us(b.sum)}／−$${Math.round(b.dd)} | ${b.rr.toFixed(2)} | ${a.rr >= b.rr ? "✓" : "✗"} |`); }
    save(5);
}
async function r4() {
    const Q = [20250101, 20250401, 20250701, 20251001, 20260101, 20260401, 20260701, 20261001, 20261224], R = await scan(Q.slice(0, 8).map((q) => [20240101, q - 1]), 500), wf = [], bs = [], B = L.book(S, BASE);
    say("## 第 4 輪：逐季往前走（只用過去資料重選）\n\n| 交易的季 | 當時選到的組合 | 筆數 | 合計 | 回撤 | 基準合計 | 基準回撤 |\n|---|---|---:|---:|---:|---:|---:|");
    for (let k = 0; k < 8; k++) { let bi = 0; R.forEach((r, i) => { if (r[k].win > R[bi][k].win) bi = i; }); const rg = [Q[k], Q[k + 1] - 1], b = L.book(S, grid[bi]).filter(inR(...rg)), c = B.filter(inR(...rg)), a = L.stat(b), d = L.stat(c); wf.push(...b); bs.push(...c); say(`| ${Q[k]} | ${name(grid[bi])} | ${a.n} | ${us(a.sum)} | −$${Math.round(a.dd)} | ${us(d.sum)} | −$${Math.round(d.dd)} |`); }
    for (const [z, b] of [["每季重選", wf], ["永遠用基準", bs]]) { const s = L.stat(b), a = L.account(b, dR([20250101, 20261223]), { N: 5000 }), f = L.account(b, dR([20250101, 20261223]), { N: 5000, edge: 1 }); say(`\n${z}：${s.n} 筆、勝率 ${pc(s.wr)}、${us(s.sum)}、回撤 −$${Math.round(s.dd)}、比值 ${s.rr.toFixed(1)}；達標／出局：歷史 ${pc(f.win)}／${pc(f.dead)}、對折 ${pc(a.win)}／${pc(a.dead)}`); }
    save(4);
}
(async () => { const a = process.argv[2]; if (a === "1") r1(); if (a === "2") await r2(); if (a === "4") await r4(); })();
