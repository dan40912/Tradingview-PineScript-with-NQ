// 匯出所有候選訊號＋特徵＋出場前的 1 分K 路徑。node extract.js NQ|ES <輸出資料夾>
// ES 模式：ES×k 當 NQ 跑、NQ÷k 當 ES 確認，指標程式完全不改。
const fs = require("fs"), path = require("path"), A = path.join(__dirname, "../../autotrade/");
const { Engine } = require(A + "engine.js"), { loadRepo } = require(A + "data.js"), { etOf, tradeKey, isRoll } = require(A + "calendar.js");
const mode = process.argv[2], out = process.argv[3], END = 20261223;
let nq = loadRepo("NQ"), es = loadRepo("ES");
function medRange(bars) { const d = new Map(); for (const b of bars) { const e = etOf(b.ms); if (e.m < 570 || e.m > 959 || e.ymd > 20251231) continue; const x = d.get(e.ymd) || [1e9, -1e9, 0]; x[0] = Math.min(x[0], b.l); x[1] = Math.max(x[1], b.h); x[2]++; d.set(e.ymd, x); } const r = [...d.values()].filter((x) => x[2] > 300).map((x) => x[1] - x[0]).sort((a, b) => a - b); return r[r.length >> 1]; }
const k = medRange(nq) / medRange(es), sc = (B, f) => B.map((b) => ({ ms: b.ms, o: b.o * f, h: b.h * f, l: b.l * f, c: b.c * f, v: b.v }));
if (mode === "ES") { const a = sc(es, k), b = sc(nq, 1 / k); nq = a; es = b; }
const cfg = { ...require(A + "config.json") };
const e = new Engine(cfg), sigs = [], ESK = ["亞洲前低多", "亞洲VAL多", "早盤夜低多"], esC = new Map(es.map((b) => [b.ms, b.c]));
e.decide = function (t, ms, price) {        // 只收集，不做持倉與每日風險
    const vw = this.nq.vv > 0 ? this.nq.pv / this.nq.vv : NaN; let ok = 1;
    if (t.kind === "前高空" || t.kind === "前低多") ok = +(t.dir === 1 ? price > vw : price < vw);
    if (ESK.includes(t.kind)) ok = +this.es.log.some((x) => x.kind === "ES確認" + t.kind && x.entryMs <= ms && tradeKey(x.entryMs) === this.day.key);
    if (t.kind === "早盤夜低多" && !(this.levels().vol >= 1.2)) ok = 0;
    if (isRoll(this.day.key) || this.day.badData || this.missingRth() > cfg.maxMissingRthBars || this.nq.shock(ms) >= cfg.shockPoints) ok = 0;
    t.ok = ok; return { take: false };
};
let j = 0, S = {};   // S：當天狀態
const D = { hi: -1e9, lo: 1e9, onHi: -1e9, onLo: 1e9, o: NaN, c5: NaN, v5: 0, esO: NaN, key: 0 }, v5h = [];
for (let i = 0; i < nq.length; i++) {
    const b = nq[i], m = etOf(b.ms).m, key = tradeKey(b.ms); if (key > END) break;
    while (j < es.length && es[j].ms < b.ms) e.closeBar("ES", es[j++]);
    if (key !== D.key) Object.assign(D, { key, hi: -1e9, lo: 1e9, onHi: -1e9, onLo: 1e9, o: NaN, c5: NaN, v5: 0, esO: NaN, asia: [] });
    const n0 = e.observed.length; e.openBar(b.ms, b.o); const L = e.levels();
    for (const t of e.observed.slice(n0)) {
        if (t.tier === 2) t.ok = isRoll(key) || e.day.badData ? 0 : 1;
        if (t.ok === undefined) continue;
        const adr = L.vol * 255.2, asia = t.kind.startsWith("亞洲"), lvl = { I2: t.dir === 1 ? L.val : L.vah, 前高空: L.pdh, 前低多: L.pdl, 亞洲前低多: L.pdl, 亞洲VAL多: L.val, 早盤夜低多: e.nq.onLo }[t.kind];
        const ext = t.dir === 1 ? (asia ? D.onLo : D.lo) : D.hi, esb = es[j - 1];
        // 在價位外待了幾分鐘（往回數，到當天時段開始）
        let out_ = 0; if (lvl) for (let q = i - 1; q >= 0 && tradeKey(nq[q].ms) === key && (asia || etOf(nq[q].ms).m >= 570) && i - q < 600; q--) if ((nq[q].c - lvl) * t.dir < 0) out_++;
        const f = { dist: (b.o - lvl) * t.dir / adr, depth: (lvl - ext) * t.dir / adr, outMin: out_, drive5: asia ? NaN : (D.c5 - D.o) * t.dir / adr, onRange: asia ? NaN : (D.onHi - D.onLo) / adr, vaW: (L.vah - L.val) / adr,
            closeLoc: (e.nq.lv.pdc - L.pdl) / (L.pdh - L.pdl), rs: asia || !esb ? NaN : ((b.o / D.o) / (esb.c / D.esO) - 1) * 1e4 * t.dir, mins: asia ? NaN : m - 570, gap: asia ? NaN : (D.o - e.nq.lv.pdc) * t.dir / adr, vol5: asia || v5h.length < 10 ? NaN : D.v5 / (v5h.slice(-10).reduce((a, x) => a + x, 0) / 10) };
        const end = t.tier === 2 ? 955 : asia ? 179 : 749, dl = b.ms + (((end - m) % 1440 + 1440) % 1440) * 60000, p = [];
        for (let q = i; q < nq.length && nq[q].ms <= dl; q++) p.push([Math.round((nq[q].ms - b.ms) / 60000), nq[q].o, nq[q].h, nq[q].l, nq[q].c]);
        sigs.push({ t, row: { kind: t.kind, tier: t.tier, dir: t.dir, key, ms: b.ms, entry: b.o, ok: t.ok, vol: L.vol, dl, ...f }, p });
    }
    e.closeBar("NQ", b);
    if (m >= 1080 || m < 570) { D.onHi = Math.max(D.onHi, b.h); D.onLo = Math.min(D.onLo, b.l); }
    if (m >= 570 && m <= 959) { if (isNaN(D.o)) { D.o = b.o; D.esO = esC.get(b.ms) || NaN; } D.hi = Math.max(D.hi, b.h); D.lo = Math.min(D.lo, b.l); if (m <= 574) { D.v5 += b.v; D.c5 = b.c; } if (m === 574) v5h.push(D.v5); }
}
fs.mkdirSync(out, { recursive: true });
const F = Object.keys(sigs[0].row), rows = [], buf = []; let off = 0;
for (const s of sigs) { const x = s.t; rows.push([...F.map((q) => { const v = s.row[q]; return typeof v === "number" && isNaN(v) ? "" : v; }), off, s.p.length, x.tier === 2 && x.exitMs ? x.exitMs : "", x.tier === 2 ? x.dir * (x.exit - x.entry) : "", x.tier === 2 ? x.mae : "", x.tier === 2 ? x.mfe : "", x.stop0 ? Math.abs(x.stop0 - x.entry) : ""].join(",")); for (const r of s.p) buf.push(...r); off += s.p.length; }
fs.writeFileSync(path.join(out, mode + ".csv"), [...F, "off", "len", "t2_exit_ms", "t2_pts", "t2_mae", "t2_mfe", "stop"].join(",") + "\n" + rows.join("\n") + "\n");
fs.writeFileSync(path.join(out, mode + ".bin"), Buffer.from(new Float64Array(buf).buffer));
const days = [...new Set(nq.map((b) => tradeKey(b.ms)))].filter((x) => x <= END); fs.writeFileSync(path.join(out, "days.txt"), days.join("\n"));
console.log(mode, "k", k.toFixed(3), "signals", sigs.length, "days", days.length);
