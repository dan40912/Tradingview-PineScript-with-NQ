// 第 9 輪（規則見 01_追加登記.md）。V19=<資料夾> node round9.js
const L = require("./lib.js"), fs = require("fs"), path = require("path"), { K6, BASE, pc, us, inR } = L;
const S = L.load("NQ"), D = L.days(), PER = [[20240101, 20251231], [20260101, 20261111], [20240101, 20261223]];
let O = ""; const say = (s) => { O += s + "\n"; console.log(s); };
say("## 第 9 輪：同樣風險下比較\n\n每格是「達標／出局（優勢對折）；沒有優勢時出局」。粗體＝符合風險條件。\n\n| 六點口數 | 第二層 | 2024～2025 | 2026-01～11-11 | 全部到 12-23 |\n|---:|---|---|---|---|");
const best = {};
for (const [n, t2, q] of [["不加", [], 0], ["C1 1 口", ["C1"], 1], ["C1 2 口", ["C1"], 2], ["TD10 1 口", ["TD10"], 1], ["TD10 2 口", ["TD10"], 2], ["C1+TD10 1 口", ["C1", "TD10"], 1], ["C1+TD10 2 口", ["C1", "TD10"], 2]]) for (let b = 2; b <= 6; b++) {
    const B = L.book(S, { ...BASE, t2, r: q / b }), c = PER.map((r, i) => {
        const d = D.filter((k) => k >= r[0] && k <= r[1]), x = B.filter(inR(...r)), a = L.account(x, d, { base: b, N: 6000 }), z = L.account(x, d, { base: b, N: 6000, edge: 0 }), ok = a.dead <= 0.05 && z.dead <= 0.15;
        if (ok && a.win > ((best[n] ||= [])[i]?.w || 0)) best[n][i] = { w: a.win, b };
        const s = `${pc(a.win)}／${pc(a.dead)}；${pc(z.dead)}`; return ok ? `**${s}**` : s;
    });
    say(`| ${b} | ${n} | ${c.join(" | ")} |`);
}
say("\n### 符合風險條件的最佳達標率\n\n| 第二層 | 2024～2025 | 2026-01～11-11 | 全部 | 三段都比不加高 |\n|---|---|---|---|---|");
for (const n in best) say(`| ${n} | ${[0, 1, 2].map((i) => best[n][i] ? `${pc(best[n][i].w)}（${best[n][i].b} 口）` : "—").join(" | ")} | ${n === "不加" ? "—" : [0, 1, 2].every((i) => best[n][i] && best[n][i].w > (best["不加"][i]?.w || 0)) ? "✓" : "✗"} |`);
const H = [[20240101, 20240630], [20240701, 20241231], [20250101, 20250630], [20250701, 20251231], [20260101, 20260630], [20260701, 20261111], [20261112, 20261223]];
say(`\n### 第二層單獨看（1 MNQ，扣成本）\n\n| | ${H.map((r) => r[0] + " 起").join(" | ")} |\n|---|${H.map(() => "---").join("|")}|`);
for (const k of ["C1", "TD10"]) { const B = L.book(S, { ...BASE, kinds: [], t2: [k], r: 0.1 }); say(`| ${k} | ${H.map((r) => { const s = L.stat(B.filter(inR(...r))); return s.n ? `${s.n} 筆 ${pc(s.wr)} ${us(s.sum)}` : "0 筆"; }).join(" | ")} |`); }
fs.writeFileSync(path.join(process.env.V19, "round9.md"), O);
