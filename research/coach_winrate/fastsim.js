// 價值區教練規則族的快速模擬器（和遊戲撮合引擎同一套慣例）
//   K 棒內路徑：收紅 開→低→高→收、收黑 開→高→低→收；市價買在 ask（+1 tick）、賣在 bid
//   止損先於止盈；跳空越過用開盤價；時間出場用該分鐘收盤（多單 bid、空單 ask）
// 研究用途，不是投資建議。
"use strict";
const TICK = 0.25;
const snap = p => Math.max(TICK, Math.round(p / TICK) * TICK);

const CACHE = new WeakMap();
function decode(day) {
  if (CACHE.has(day)) return CACHE.get(day);
  const b = day.base;
  const bars = day.bars.map(r => ({ m: r[0], o: b + r[1] / 4, h: b + r[2] / 4, l: b + r[3] / 4, c: b + r[4] / 4 }));
  CACHE.set(day, { bars, at: new Map(bars.map(x => [x.m, x])) });
  return CACHE.get(day);
}

// 規則參數
//   k：連續幾根完整 5 分 K 收回區內才進場（I2 = 2）
//   tp／sl：點數；lastEntry：最後可進場的 5 分 K 收盤分鐘（I2 = 689，即 11:29）
//   exitMin：時間出場那根 1 分 K（I2 = 749，即 12:29 收盤）
//   maxTrades：一天最多幾筆；stopAfterLoss：虧損後當天停止
//   block：避開的進場分鐘區間 [598, 602]
const I2 = { k: 2, tp: 55, sl: 145, lastEntry: 689, exitMin: 749, maxTrades: 1, stopAfterLoss: true, block: [598, 602] };

// 回傳當天所有交易 [{ side, tIn, entry, exit, why, pts, mae, mfe }]
function simDay(day, P) {
  const lv = day.lv;
  if (day.sameContract !== true || !(lv.VAL < lv.VAH)) return [];
  if ((P.tpAtr || P.slAtr) && !(day.atr > 0)) return [];
  const { bars, at } = decode(day);
  const open = at.get(570); if (!open) return [];
  const dir = open.o > lv.VAH ? -1 : open.o < lv.VAL ? 1 : 0;
  if (!dir) return [];
  const trades = [];
  let count = 0, armedFrom = 570, pos = null;   // armedFrom：只計算這個分鐘之後開始的 5 分 K
  const inside = c => c >= lv.VAL && c <= lv.VAH;
  for (const x of bars) {
    if (x.m < 570) continue;
    // 1) 持倉：用 K 棒路徑檢查止損／止盈
    if (pos) {
      const path = x.c >= x.o ? [x.o, x.l, x.h, x.c] : [x.o, x.h, x.l, x.c];
      let prev = x.m === pos.tIn ? x.o : null, done = null;
      for (let i = 0; i < 4 && !done; i++) {
        const p = path[i]; if (x.m === pos.tIn && i === 0) { prev = p; continue; }
        const gap = prev === null, lo = Math.min(prev ?? p, p), hi = Math.max(prev ?? p, p);
        const mark = pos.side > 0 ? p : p + TICK;   // 多單看 bid、空單看 ask
        pos.mae = Math.max(pos.mae, (pos.entry - mark) * pos.side); pos.mfe = Math.max(pos.mfe, (mark - pos.entry) * pos.side);
        if ((pos.side > 0 ? p <= pos.slPx : p >= pos.slPx) && (gap || (pos.slPx >= lo && pos.slPx <= hi))) done = { why: "止損", exit: gap ? p : pos.slPx };
        else if ((pos.side > 0 ? p >= pos.tpPx : p <= pos.tpPx) && (gap || (pos.tpPx >= lo && pos.tpPx <= hi))) done = { why: "止盈", exit: gap ? p : pos.tpPx };
        prev = p;
      }
      if (!done && x.m >= P.exitMin) done = { why: "時間出場", exit: pos.side > 0 ? x.c : x.c + TICK };
      if (done) {
        const t = { ...pos, ...done, pts: (done.exit - pos.entry) * pos.side, tOut: x.m };
        trades.push(t); pos = null; count = 0; armedFrom = x.m + 1;
        if ((t.pts < 0 && P.stopAfterLoss) || trades.length >= P.maxTrades) break;
      }
    }
    // 2) 每根 5 分 K 收盤時計數
    if (!pos && (x.m - 570) % 5 === 4 && x.m <= P.lastEntry) {
      const start = x.m - 4;
      if (start >= armedFrom) {
        const group = [0, 1, 2, 3, 4].map(j => at.get(start + j));
        if (group.some(g => !g)) return trades;   // 資料不完整就停
        count = inside(x.c) ? count + 1 : 0;
        if (count >= P.k) {
          const em = x.m + 1;
          if (P.block && em >= P.block[0] && em <= P.block[1]) { if (P.maxTrades === 1) return trades; count = 0; continue; }
          const eb = at.get(em); if (!eb) continue;
          const entry = eb.o + (dir > 0 ? TICK : 0);
          const tp = P.tpAtr ? snap(P.tpAtr * day.atr) : P.tp, sl = P.slAtr ? snap(P.slAtr * day.atr) : P.sl;
          pos = { side: dir, tIn: em, entry, tp, sl, tpPx: entry + dir * tp, slPx: entry - dir * sl, mae: 0, mfe: 0 };
          // 進場那根 K 棒在下一圈處理（從開盤開始走路徑）
        }
      }
    }
  }
  return trades;
}

// 前 10 個交易日 09:30–16:00 平均振幅（只用過去資料）
function addAtr(days, n = 10) {
  const range = days.map(d => { const r = decode(d).bars.filter(x => x.m >= 570 && x.m < 960); return r.length ? Math.max(...r.map(x => x.h)) - Math.min(...r.map(x => x.l)) : null; });
  days.forEach((d, i) => { const prev = range.slice(Math.max(0, i - n), i).filter(v => v != null); d.atr = prev.length >= n ? prev.reduce((a, b) => a + b, 0) / prev.length : null; });
  return days;
}

module.exports = { simDay, decode, addAtr, I2, TICK, snap };
