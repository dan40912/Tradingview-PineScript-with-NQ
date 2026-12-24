// 第 6～8 輪（規則見 01_追加登記.md）。V19=<資料夾> node rounds2.js 6|7|8
const L = require("./lib.js"), fs = require("fs"), path = require("path");
const { K6, BASE, pc, us, inR } = L, DEV = [20240101, 20251231], CON = [20260101, 20261111], FWD = [20261112, 20261223], ALL = [20240101, 20261111];
const S = L.load("NQ"), D = L.days(), dR = (r) => D.filter((k) => k >= r[0] && k <= r[1]);
let O = "";
const say = (s) => { O += s + "\n"; console.log(s); };
const save = (n) => fs.writeFileSync(path.join(process.env.V19, `round${n}.md`), O);

function r6() {
    const V = [["基準", BASE]];
    for (const t2 of [["C1"], ["TD10"], ["C1", "TD10"]]) for (const r of [0.2, 0.4, 0.6]) V.push([`＋${t2.join("+")}×${r}`, { ...BASE, t2, r }]);
    for (const k of K6) V.push([`拿掉 ${k}`, { ...BASE, kinds: K6.filter((x) => x !== k) }]);
    V.push(["高勝率（只做多）", { ...BASE, kinds: ["I2", "亞洲前低多", "亞洲VAL多", "早盤夜低多"], long: 1 }]);
    for (const tp of [20, 30, 40, 80]) V.push([`止盈 ${tp}`, { ...BASE, tp }]);
    const E = L.load("ES");
    const H6 = [[20240101, 20240630], [20240701, 20241231], [20250101, 20250630], [20250701, 20251231], [20260101, 20260630], [20260701, 20261111]];
    const bk = (C, o, s = S) => L.book(s, C, o, C.long ? (t) => t.dir === 1 : null);
    const g = (B, r) => ({ a: L.account(B.filter(inR(...r)), dR(r), { N: 5000 }), s: L.stat(B.filter(inR(...r))) });
    const b0 = bk(BASE), G0 = [DEV, CON].map((r) => g(b0, r)), h0 = H6.map((r) => L.stat(b0.filter(inR(...r))).rr);
    const st = [{ slip: 2 }, { thru: 0.25 }, { late: 1 }], s0 = st.map((o) => g(bk(BASE, o), CON).a.win), e0 = L.stat(bk(BASE, {}, E));
    const AD = dR(ALL);
    const group = (X) => { const m = new Map(); for (const t of X) { if (!m.has(t.key)) m.set(t.key, []); m.get(t.key).push(t); } return m; };
    const boot = (B) => {                                   // 外層重抽樣：兩種做法用同一批日期
        const x = group(B), y = group(b0); let w = 0;
        for (let k = 0; k < 300; k++) {
            L.setSeed(1000 + k * 7777); const starts = [];
            for (let i = 0; i < AD.length / 20; i++) starts.push(Math.floor(L.rnd() * AD.length));
            const win = (m) => {
                const o = []; let n = 0;
                for (const s of starts) for (let q = 0; q < 20; q++) { n++; for (const t of m.get(AD[(s + q) % AD.length]) || []) o.push({ ...t, key: n }); }
                return L.account(o, Array.from({ length: n }, (_, i) => i + 1), { N: 300 }).win;
            };
            w += win(x) > win(y);
        }
        return w / 300;
    };
    say("## 第 6 輪：一次只改一個零件\n\n達標／出局都是優勢對折。ES 是 2024-01～2026-12-23 合計（10 口計）。\n");
    say("| 改法 | 2024～25 勝率 | 達標／出局 | 2026 勝率 | 達標／出局 | 全期合計／回撤 | 11/12 後 | 半年不輸 | 壓力較好 | ES 合計 | 重抽樣較好 | 通過 |\n|---|---:|---|---:|---|---|---:|---:|---:|---:|---:|---|");
    for (const [n, C] of V) {
        const B = bk(C), G = [DEV, CON].map((r) => g(B, r)), f = L.stat(B.filter(inR(...FWD))), a = L.stat(B.filter(inR(...ALL)));
        const h = H6.filter((r, i) => L.stat(B.filter(inR(...r))).rr >= h0[i]).length, s = st.filter((o, i) => g(bk(C, o), CON).a.win > s0[i]).length, es = L.stat(bk(C, {}, E)), base = C === BASE;
        const ok = G.every((x, i) => x.a.win > G0[i].a.win && x.a.dead <= G0[i].a.dead + 0.01) && h >= 4 && s === 3 && es.sum > e0.sum;
        const tail = base ? `— | — | ${us(es.sum)} | — | —` : `${h}/6 | ${s}/3 | ${us(es.sum)} | ${pc(boot(B))} | ${ok ? "✓" : "✗"}`;
        say(`| ${n} | ${pc(G[0].s.wr)} | ${pc(G[0].a.win)}／${pc(G[0].a.dead)} | ${pc(G[1].s.wr)} | ${pc(G[1].a.win)}／${pc(G[1].a.dead)} | ${us(a.sum)}／−$${Math.round(a.dd).toLocaleString("en-US")} | ${us(f.sum)} | ${tail} |`);
    }
    save(6);
}

function r7() {
    const r = [20240101, 20261223], B = L.book(S, BASE), d = dR(r);
    say("## 第 7 輪：基準口數（指標不變，2024-01～2026-12-23 全部資料）\n\n每格是「一年內達標 +$9,000／出局」；天數是達標的中位交易日。\n");
    say("| 基準 MNQ | 歷史優勢 | 天數 | 優勢對折 | 天數 | 沒有優勢 | 兩年內：優勢對折 | 符合條件 |\n|---:|---|---:|---|---:|---|---|---|");
    for (let b = 1; b <= 8; b++) {
        const [f, a, z, y] = [[1, 250], [0.5, 250], [0, 250], [0.5, 500]].map(([edge, H]) => L.account(B, d, { base: b, edge, H, N: 10000 }));
        say(`| ${b} | ${pc(f.win)}／${pc(f.dead)} | ${f.days || "—"} | ${pc(a.win)}／${pc(a.dead)} | ${a.days || "—"} | ${pc(z.win)}／${pc(z.dead)} | ${pc(y.win)}／${pc(y.dead)} | ${a.dead <= 0.05 && z.dead <= 0.15 ? "✓" : "✗"} |`);
    }
    save(7);
}

function r8() {
    const P = L.book(S, BASE).filter(inR(...ALL)).map((t) => t.usd), n = P.length, mu = P.reduce((a, b) => a + b, 0) / n, sd = Math.sqrt(P.reduce((a, b) => a + (b - mu) ** 2, 0) / n);
    const run = (e, iid) => {
        L.setSeed(11); let c = 0; const N = 50000;
        for (let k = 0; k < N; k++) { const s = Math.floor(L.rnd() * n); let x = 0; for (let i = 0; i < 23; i++) x += P[iid ? Math.floor(L.rnd() * n) : (s + i) % n] - (1 - e) * mu; c += x <= -10299; }
        return pc(c / N);
    };
    say("## 第 8 輪：11/12 後的虧損異不異常\n\n| 假設 | 連續 23 筆 ≤ −$10,299（歷史連續段） | （打散重抽） |\n|---|---:|---:|");
    for (const [z, e] of [["和歷史一樣好", 1], ["優勢對折", 0.5], ["沒有優勢", 0]]) say(`| ${z} | ${run(e, false)} | ${run(e, true)} |`);
    const need = (f) => Math.ceil((2.487 * sd / (mu * f)) ** 2);
    say(`\n每筆平均 ${us(mu)}、標準差 $${Math.round(sd)}（10 口）。要分辨「有優勢」和「沒有優勢」（單尾 5%、檢定力 80%）：優勢和歷史一樣約需 ${need(1)} 筆，只剩一半約需 ${need(0.5)} 筆。`);
    save(8);
}
({ 6: r6, 7: r7, 8: r8 })[process.argv[2]]();
