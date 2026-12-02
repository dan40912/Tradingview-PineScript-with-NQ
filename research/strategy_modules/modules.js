// 策略模組：每天產生進場訊號（只用訊號當下以前的 K 棒）。定義見 00_事先登記.md
// 研究用途，不是投資建議。
"use strict";
const TICK = 0.25;
const snap = p => Math.round(p / TICK) * TICK;
const hm = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, "0") + ":" + String(x % 60).padStart(2, "0"); };
const f2 = v => v.toFixed(2);

// ---------- 一天的資料準備 ----------
function prepare(day) {
  const b = day.base;
  const bars = day.bars.map(r => ({ m: r[0], o: b + r[1] / 4, h: b + r[2] / 4, l: b + r[3] / 4, c: b + r[4] / 4, v: r[5] }));
  const at = new Map(bars.map(x => [x.m, x]));
  const pre = bars.filter(x => x.m < 570);
  const lv = { ...day.lv };
  lv.ONH = pre.length ? Math.max(...pre.map(x => x.h)) : null;
  lv.ONL = pre.length ? Math.min(...pre.map(x => x.l)) : null;
  const or = bars.filter(x => x.m >= 570 && x.m < 600);
  lv.ORH = or.length ? Math.max(...or.map(x => x.h)) : null;
  lv.ORL = or.length ? Math.min(...or.map(x => x.l)) : null;
  // VWAP（09:30 起，每分鐘收盤時的值）
  const vwap = new Map(); let pv = 0, vv = 0;
  for (const x of bars) { if (x.m < 570) continue; const w = Math.max(x.v, 1); pv += (x.h + x.l + x.c) / 3 * w; vv += w; vwap.set(x.m, pv / vv); }
  // 5 分 K（整個交易時段，從 18:00 起對齊）
  const five = [];
  for (let s = -360; s <= 955; s += 5) {
    const g = []; for (let j = 0; j < 5; j++) { const x = at.get(s + j); if (x) g.push(x); }
    if (g.length < 3) continue;
    five.push({ s, cm: s + 4, o: g[0].o, h: Math.max(...g.map(x => x.h)), l: Math.min(...g.map(x => x.l)), c: g.at(-1).c });
  }
  // 5 分 K 指標
  const closes = five.map(x => x.c);
  const ema = (arr, n) => { const k = 2 / (n + 1); let e = null; return arr.map(v => (e = e == null ? v : v * k + e * (1 - k))); };
  const e12 = ema(closes, 12), e26 = ema(closes, 26), macd = closes.map((_, i) => e12[i] - e26[i]), sig = ema(macd, 9), hist = macd.map((v, i) => v - sig[i]);
  const rsi = new Array(closes.length).fill(null); let ag = 0, al = 0;
  for (let i = 1; i < closes.length; i++) {
    const ch = closes[i] - closes[i - 1], g = Math.max(ch, 0), l = Math.max(-ch, 0);
    if (i <= 14) { ag += g / 14; al += l / 14; if (i === 14) rsi[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al); continue; }
    ag = (ag * 13 + g) / 14; al = (al * 13 + l) / 14; rsi[i] = al === 0 ? 100 : 100 - 100 / (1 + ag / al);
  }
  five.forEach((x, i) => { x.hist = hist[i]; x.rsi = rsi[i]; x.vwap = vwap.get(x.cm) ?? null; x.i = i; });
  return { td: day.td, bars, at, lv, vwap, five, open: at.get(570)?.o };
}

// 訊號：{ mod, t（訊號時間）, side, type: "mkt"|"lmt", m（市價進場分鐘）, price/from/to（限價）, struct（結構停損）, why }
const inWindow = x => x.cm >= 574 && x.cm <= 719;
const mkt = (mod, x, side, why, struct) => ({ mod, t: x.cm, side, type: "mkt", m: x.cm + 1, struct: struct ?? null, why });

function M1(D) {   // 破底翻／破頂翻
  const out = [], { five, lv } = D;
  for (let i = 3; i < five.length; i++) {
    const x = five[i]; if (!inWindow(x)) continue;
    const last3 = five.slice(i - 2, i + 1), lo = Math.min(...last3.map(y => y.l)), hi = Math.max(...last3.map(y => y.h)), prev = five[i - 1];
    const lows = [["前日低 PDL", lv.PDL], ["夜盤低 ONL", lv.ONL]].concat(x.cm >= 604 ? [["開盤區間低", lv.ORL]] : []);
    const highs = [["前日高 PDH", lv.PDH], ["夜盤高 ONH", lv.ONH]].concat(x.cm >= 604 ? [["開盤區間高", lv.ORH]] : []);
    for (const [name, L] of lows) if (L != null && lo < L - 2 && x.c > L && prev.c <= L) { out.push(mkt("M1", x, 1, `跌破${name} ${f2(L)} 到 ${f2(lo)} 後，${hm(x.s)} 的 5 分 K 收回 ${f2(x.c)}（破底翻）`, lo - 2)); break; }
    for (const [name, L] of highs) if (L != null && hi > L + 2 && x.c < L && prev.c >= L) { out.push(mkt("M1", x, -1, `突破${name} ${f2(L)} 到 ${f2(hi)} 後，${hm(x.s)} 的 5 分 K 收回 ${f2(x.c)}（破頂翻）`, hi + 2)); break; }
  }
  return out;
}

function M2(D) {   // VWAP 回測
  const out = [], { five } = D;
  for (let i = 6; i < five.length; i++) {
    const x = five[i]; if (!inWindow(x) || x.vwap == null) continue;
    const prev6 = five.slice(i - 6, i); if (prev6.some(y => y.vwap == null)) continue;
    const rising = x.vwap > five[i - 6].vwap, falling = x.vwap < five[i - 6].vwap;
    if (prev6.every(y => y.c > y.vwap) && rising && x.l <= x.vwap + 1 && x.c > x.vwap) out.push(mkt("M2", x, 1, `多頭：前 30 分鐘都站在 VWAP 上、VWAP 上升；${hm(x.s)} 回測 VWAP ${f2(x.vwap)} 守住，收 ${f2(x.c)}`));
    if (prev6.every(y => y.c < y.vwap) && falling && x.h >= x.vwap - 1 && x.c < x.vwap) out.push(mkt("M2", x, -1, `空頭：前 30 分鐘都在 VWAP 下、VWAP 下降；${hm(x.s)} 反彈 VWAP ${f2(x.vwap)} 被壓回，收 ${f2(x.c)}`));
  }
  return out;
}

function M3(D) {   // ICT 掃流動性＋FVG
  const out = [], { bars, at, lv } = D;
  const rth = bars.filter(x => x.m >= 570 && x.m <= 690);
  for (const [side, name, L] of [[1, "夜盤低 ONL", lv.ONL], [1, "前日低 PDL", lv.PDL], [-1, "夜盤高 ONH", lv.ONH], [-1, "前日高 PDH", lv.PDH]]) {
    if (L == null) continue;
    const t0 = rth.find(x => side > 0 ? x.l < L - 2 : x.h > L + 2); if (!t0) continue;
    let reclaim = null, ext = side > 0 ? t0.l : t0.h;
    for (let m = t0.m; m <= t0.m + 15; m++) { const x = at.get(m); if (!x) continue; ext = side > 0 ? Math.min(ext, x.l) : Math.max(ext, x.h); if (side > 0 ? x.c > L : x.c < L) { reclaim = x; break; } }
    if (!reclaim) continue;
    for (let m = reclaim.m; m <= reclaim.m + 20; m++) {
      const a = at.get(m - 2), c = at.get(m); if (!a || !c || m - 2 < t0.m) continue;
      const gap = side > 0 ? c.l > a.h : c.h < a.l;
      if (!gap) continue;
      const price = snap(side > 0 ? (a.h + c.l) / 2 : (a.l + c.h) / 2);
      out.push({ mod: "M3", t: m, side, type: "lmt", price, from: m + 1, to: m + 30, struct: side > 0 ? ext - 2 : ext + 2,
        why: `${hm(t0.m)} 掃過${name} ${f2(L)}（到 ${f2(ext)}），${hm(reclaim.m)} 收回；${hm(m)} 出現${side > 0 ? "多" : "空"}方 FVG，在中點 ${f2(price)} 掛${side > 0 ? "買" : "賣"}` });
      break;
    }
  }
  return out;
}

function M4(D) {   // 支撐壓力首次觸碰
  const out = [], { five, lv, open } = D;
  if (open == null) return out;
  for (const [name, L] of [["前日高 PDH", lv.PDH], ["前日低 PDL", lv.PDL], ["夜盤高 ONH", lv.ONH], ["夜盤低 ONL", lv.ONL]]) {
    if (L == null) continue;
    const resist = L > open;
    for (const x of five) {
      if (!inWindow(x)) continue;
      if (resist ? x.h >= L - 2 : x.l <= L + 2) {
        if (resist && x.h <= L + 5 && x.c <= L - 5) out.push(mkt("M4", x, -1, `第一次碰到壓力 ${name} ${f2(L)}（最高 ${f2(x.h)}），${hm(x.s)} 的 5 分 K 收在 ${f2(x.c)}，被壓回`));
        if (!resist && x.l >= L - 5 && x.c >= L + 5) out.push(mkt("M4", x, 1, `第一次碰到支撐 ${name} ${f2(L)}（最低 ${f2(x.l)}），${hm(x.s)} 的 5 分 K 收在 ${f2(x.c)}，被撐住`));
        break;
      }
    }
  }
  return out;
}

function M5(D) {   // 開盤區間突破＋VWAP
  const out = [], { five, lv } = D;
  if (lv.ORH == null) return out;
  let up = false, dn = false;
  for (const x of five) {
    if (!inWindow(x) || x.cm < 604 || x.vwap == null) continue;
    if (!up && x.c > lv.ORH && x.c > x.vwap) { up = true; out.push(mkt("M5", x, 1, `${hm(x.s)} 的 5 分 K 收 ${f2(x.c)}，突破開盤 30 分鐘高點 ${f2(lv.ORH)}，且在 VWAP ${f2(x.vwap)} 上方`)); }
    if (!dn && x.c < lv.ORL && x.c < x.vwap) { dn = true; out.push(mkt("M5", x, -1, `${hm(x.s)} 的 5 分 K 收 ${f2(x.c)}，跌破開盤 30 分鐘低點 ${f2(lv.ORL)}，且在 VWAP ${f2(x.vwap)} 下方`)); }
  }
  return out;
}

function M6(D) {   // MACD 即將交叉＋RSI＋VWAP
  const out = [], { five } = D;
  for (let i = 23; i < five.length; i++) {
    const x = five[i]; if (!inWindow(x) || x.vwap == null || x.rsi == null || five[i - 1].rsi == null) continue;
    const h = [0, 1, 2, 3].map(k => five[i - k].hist), maxAbs = Math.max(...five.slice(i - 20, i).map(y => Math.abs(y.hist)));
    const near = Math.abs(h[0]) < 0.25 * maxAbs;
    if (h[0] < 0 && h[0] > h[1] && h[1] > h[2] && h[2] > h[3] && near && x.rsi >= 45 && x.rsi <= 60 && x.rsi > five[i - 1].rsi && x.c > x.vwap)
      out.push(mkt("M6", x, 1, `${hm(x.s)} MACD 柱狀體連 3 根收斂（${h[0].toFixed(1)}），即將黃金交叉；RSI ${x.rsi.toFixed(1)} 上升；價格在 VWAP 上`));
    if (h[0] > 0 && h[0] < h[1] && h[1] < h[2] && h[2] < h[3] && near && x.rsi >= 40 && x.rsi <= 55 && x.rsi < five[i - 1].rsi && x.c < x.vwap)
      out.push(mkt("M6", x, -1, `${hm(x.s)} MACD 柱狀體連 3 根收斂（${h[0].toFixed(1)}），即將死亡交叉；RSI ${x.rsi.toFixed(1)} 下降；價格在 VWAP 下`));
  }
  return out;
}

function M7(D, others) {   // 綜合評估：10 分鐘內至少 2 個不同模組同方向
  const out = [], seen = new Set();
  for (const x of D.five) {
    if (!inWindow(x)) continue;
    for (const side of [1, -1]) {
      const hits = others.filter(s => s.side === side && s.t > x.cm - 10 && s.t <= x.cm);
      const mods = [...new Set(hits.map(s => s.mod))];
      const key = side + "@" + x.cm;
      if (mods.length >= 2 && !seen.has(key)) { seen.add(key); out.push(mkt("M7", x, side, `${mods.join("＋")} 同時${side > 0 ? "看多" : "看空"}：` + hits.map(s => s.mod + " " + s.why).join("；"))); }
    }
  }
  return out;
}

function signals(D) {
  const base = { M1: M1(D), M2: M2(D), M3: M3(D), M4: M4(D), M5: M5(D), M6: M6(D) };
  base.M7 = M7(D, Object.values(base).flat());
  return base;
}

const NAMES = { M1: "破底翻／破頂翻", M2: "VWAP 回測", M3: "ICT 掃流動性＋FVG", M4: "支撐壓力首次觸碰", M5: "開盤區間突破＋VWAP", M6: "MACD 即將交叉＋RSI", M7: "綜合評估（2 個以上模組同向）" };
module.exports = { prepare, signals, NAMES, TICK, snap, hm };
