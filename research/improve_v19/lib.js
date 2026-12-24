const fs = require("fs"), path = require("path");
const DIR = process.env.V19 || "/tmp/v19", K6 = ["I2", "前高空", "前低多", "亞洲前低多", "亞洲VAL多", "早盤夜低多"];
function load(m) {
    const [h, ...R] = fs.readFileSync(path.join(DIR, m + ".csv"), "utf8").trim().split("\n").map((l) => l.split(",")), b = fs.readFileSync(path.join(DIR, m + ".bin"));
    const P = new Float64Array(b.buffer, b.byteOffset, b.length / 8);
    return R.map((r) => { const o = {}; h.forEach((k, i) => o[k] = k === "kind" ? r[i] : r[i] === "" ? NaN : +r[i]); o.asia = o.kind.startsWith("亞洲"); o.P = P; return o; });
}
// 出場：和 PaperBroker 同一套（同分鐘算止損、跳空用開盤價）。opt：dir 反向、slip、thru（TP 要穿過）、late（晚 1 分鐘）
function exitOf(t, tp, sl, opt = {}) {
    const dir = opt.dir || t.dir, P = t.P; let i0 = 0; if (opt.late && t.len > 1) i0 = 1;
    const at = (i, c) => P[(t.off + i) * 5 + c], e = at(i0, 1); let mae = 0, mfe = 0, p = 0, x = t.len - 1;
    for (let i = i0; i < t.len; i++) {
        const o = at(i, 1), hi = dir === 1 ? at(i, 2) - e : e - at(i, 3), lo = dir === 1 ? at(i, 3) - e : e - at(i, 2), c = dir * (at(i, 4) - e);
        mae = Math.max(mae, -lo);
        if (lo <= -sl) { const g = dir * (o - e); p = i > i0 && g < -sl ? g : -sl; x = i; break; }
        mfe = Math.min(tp, Math.max(mfe, hi));
        if (hi >= tp + (opt.thru || 0)) { p = tp; x = i; break; }
        p = c;
    }
    return { p: p - (opt.slip || 0), mae, mfe, exitMs: t.ms + at(x, 0) * 60000 };
}
// 組合：每晚一筆亞洲、每日風險（10 MNQ 計）、下單前算最壞。C＝{kinds,t2:"",r,tp,sl,m}
function book(S, C, opt = {}, keep) {
    const out = []; let key = 0, open = [], real = 0, asia = false;
    for (const t of S) {
        if (t.key !== key) { key = t.key; open = []; real = 0; asia = false; }
        const T2 = t.tier === 2; if (!t.ok || (T2 ? !C.t2.includes(t.kind) : !C.kinds.includes(t.kind)) || (keep && !keep(t))) continue;
        for (const o of open) if (!o.done && o.exitMs < t.ms) { o.done = 1; real += o.usd; }
        open = open.filter((o) => !o.done);
        const m = T2 ? C.r : C.m, sl = T2 ? t.stop : C.sl, worst = (sl * 20 + 48) * m;
        if (t.asia && asia) continue;
        if (real - open.reduce((a, o) => a + o.worst, 0) - worst < -3000) continue;
        const x = T2 ? { p: t.t2_pts - (opt.slip || 0), mae: t.t2_mae, mfe: t.t2_mfe, exitMs: t.t2_exit_ms } : exitOf(t, C.tp, C.sl, opt);
        const d = { key, ms: t.ms, kind: t.kind, T2, vol: t.vol || 1, m, worst, usd: (x.p * 20 - 48) * m, ...x };
        open.push(d); out.push(d); if (t.asia) asia = true;
    }
    return out;
}
const days = () => fs.readFileSync(path.join(DIR, "days.txt"), "utf8").split("\n").map(Number);
let seed = 1; const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
// 帳戶：基準 base 口，÷波動，回撤減碼；日 −3000 強平；最高點（含浮盈）−6000 出局；+goal 達標
function account(tr, D, { edge = 0.5, base = 5, goal = 9000, N = 2000, H = 250, trail = true } = {}) {
    const mean = [0, 1].map((k) => { const a = tr.filter((t) => +t.T2 === k); return a.length ? a.reduce((s, t) => s + t.p - 2.4, 0) / a.length : 0; });
    const ix = new Map(D.map((d, i) => [d, i])), L = D.map(() => []);
    for (const t of tr) L[ix.get(t.key)].push({ p: t.p - (1 - edge) * mean[+t.T2], mae: t.mae, mfe: t.mfe, b: base * t.m / Math.min(3, Math.max(1, t.vol || 1)) });
    seed = 7; let win = 0, dead = 0; const fin = [], tt = [];
    for (let n = 0; n < N; n++) {
        let eq = 0, pk = 0, st = 0, j = 0;
        for (let d = 0; d < H && !st; d++) {
            if (d % 20 === 0) j = Math.floor(rnd() * D.length);
            const d0 = eq;
            for (const t of L[j++ % D.length]) {
                if (eq - d0 <= -2700) break;
                const u = (pk - eq) / 6000, q = Math.max(1, Math.round(t.b * (u > 2 / 3 ? 0.25 : u > 1 / 3 ? 0.5 : 1)));
                pk = Math.max(pk, eq + q * t.mfe * 2);
                if (eq - q * t.mae * 2 <= pk - 6000) { st = -1; break; }
                eq += q * (t.p * 2 - 4.8); pk = Math.max(pk, eq);
                if (eq <= pk - 6000) { st = -1; break; }
                if (eq >= goal) { st = 1; tt.push(d + 1); break; }
            }
        }
        if (st === 1) win++; else if (st === -1) dead++; fin.push(st === 1 ? goal : st === -1 ? -6000 : eq);
    }
    fin.sort((a, b) => a - b); tt.sort((a, b) => a - b);
    return { win: win / N, dead: dead / N, med: fin[N >> 1], days: tt[tt.length >> 1] };
}
function stat(tr) {
    let c = 0, pk = 0, dd = 0, w = 0; for (const t of tr) { c += t.usd; pk = Math.max(pk, c); dd = Math.max(dd, pk - c); w += t.usd > 0; }
    const n = tr.length, mu = c / n, sd = Math.sqrt(tr.reduce((s, t) => s + (t.usd - mu) ** 2, 0) / n);
    return { n, wr: w / n, sum: c, dd, avg: mu, t: mu / sd * Math.sqrt(n), rr: c / (dd || 1) };
}
const inR = (a, b) => (t) => t.key >= a && t.key <= b;
const BASE = { kinds: K6, t2: [], r: 0, tp: 55, sl: 145, m: 1 };
const pc = (x) => (x * 100).toFixed(1) + "%", us = (x) => (x < 0 ? "−$" : "+$") + Math.abs(Math.round(x)).toLocaleString("en-US");
module.exports = { load, exitOf, book, days, account, stat, inR, BASE, K6, pc, us, rnd, setSeed: (s) => seed = s };
