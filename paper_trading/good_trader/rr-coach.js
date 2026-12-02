"use strict";

// 高 RR 教練（實驗）：跳空不回補（C1）＋停損＝平均振幅 10%＋止盈 2 倍
// 規則與 research/high_rr/continuation.js 的 C1 相同（research/high_rr 第 2 輪；遊戲自我檢查逐筆核對）：
//   09:30 開盤和前日收盤的差 ≥ 0.25 × ATR（前 10 個交易日 09:30–16:00 平均振幅）；
//   09:30–09:59 沒有回補缺口（跳空向上時最低 > 前日收盤）；
//   10:00 之後、11:59 以前第一根 5 分 K 收盤突破開盤區間同方向邊界 → 下一分鐘開盤順勢進場；
//   停損＝0.1 × ATR（最少 4 點），止盈＝停損 × 2，15:55 時間出場，一天最多一筆。
// 只讀取回放游標之前的 K 棒。研究用途，不是投資建議。
(function (root) {
  const f2 = v => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const hm = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, "0") + ":" + String(x % 60).padStart(2, "0"); };
  const snap = p => Math.round(p / 0.25) * 0.25;
  const RULE = { gapAtr: 0.25, slAtr: 0.1, r: 2, minSl: 4 };

  function evaluate(day, visible, completedThrough, opts) {
    const o = Object.assign({ after: -Infinity }, opts || {});
    const atr = day.atr ?? ((root.CoachATR || {})[day.td]);
    const lv = { ...(day.lv || {}), atr };
    const base = { direction: 0, count: 0, signal: null, levels: lv, checks: [], notes: [], open: null };
    if (day.sameContract !== true) return { ...base, phase: "unavailable", title: day.sameContract === false ? "換月日，今天不交易" : "前日合約未核對，今天不交易", detail: "前日收盤必須來自同一個合約。" };
    if (!(atr > 0) || !Number.isFinite(lv.PDC)) return { ...base, phase: "unavailable", title: "平均振幅或前日收盤資料不足", detail: "今天不交易。" };
    const sl = Math.max(RULE.minSl, snap(RULE.slAtr * atr)), tp = sl * RULE.r;
    lv.slPts = sl; lv.tpPts = tp;
    const openBar = visible.find(b => b.m === 570);
    if (!openBar) return { ...base, phase: "premarket", title: "等 09:30 開盤", detail: "看開盤有沒有跳空：至少 " + f2(RULE.gapAtr * atr) + " 點（平均振幅 " + f2(atr) + " 的 1/4）。" };
    const gap = openBar.o - lv.PDC, up = gap > 0, d = up ? 1 : -1;
    base.open = openBar.o; lv.gap = gap;
    if (Math.abs(gap) < RULE.gapAtr * atr) return { ...base, phase: "skip", title: "開盤沒有明顯跳空，今天不做", detail: "跳空 " + (gap >= 0 ? "+" : "−") + f2(Math.abs(gap)) + " 點，不到門檻 " + f2(RULE.gapAtr * atr) + " 點。" };
    const done = visible.filter(b => b.m <= completedThrough && b.c != null), at = new Map(done.map(b => [b.m, b]));
    const gapText = "開盤跳空 " + (up ? "+" : "−") + f2(Math.abs(gap)) + " 點（前日收 " + f2(lv.PDC) + "）";
    if (completedThrough < 599) {
      const sofar = done.filter(b => b.m >= 570);
      const filled = sofar.length && (up ? Math.min(...sofar.map(b => b.l)) <= lv.PDC : Math.max(...sofar.map(b => b.h)) >= lv.PDC);
      return { ...base, direction: d, phase: "waiting", title: gapText + "，看前 30 分鐘會不會回補", detail: filled ? "已經碰到前日收盤，缺口回補了，今天大概不會做。" : "到 10:00 都沒回補，再等突破開盤區間" + (up ? "高點" : "低點") + "。" };
    }
    const or = done.filter(b => b.m >= 570 && b.m < 600);
    lv.ORH = Math.max(...or.map(b => b.h)); lv.ORL = Math.min(...or.map(b => b.l));
    if (up ? lv.ORL <= lv.PDC : lv.ORH >= lv.PDC) return { ...base, direction: d, phase: "skip", title: "前 30 分鐘回補了缺口，今天不做", detail: gapText + "，開盤區間 " + f2(lv.ORL) + "～" + f2(lv.ORH) + " 碰到了前日收盤。" };
    const edge = up ? lv.ORH : lv.ORL;
    // 5 分 K（從 18:00 起對齊，和研究相同）
    const notes = [];
    for (let s = 600; s + 4 <= Math.min(completedThrough, 719); s += 5) {
      const g = []; for (let j = 0; j < 5; j++) { const x = at.get(s + j); if (x) g.push(x); }
      if (g.length < 3) continue;
      const c = g.at(-1).c, cm = s + 4;
      if (cm < 604) continue;
      const broke = up ? c > lv.ORH : c < lv.ORL;
      if (!broke) { notes.push({ m: cm + 1, text: hm(s) + " 的 5 分 K 收 " + f2(c) + "，離開盤區間" + (up ? "高點 " : "低點 ") + f2(edge) + " 還差 " + f2(Math.abs(edge - c)) + " 點。" }); continue; }
      if (cm + 1 <= o.after) return { ...base, levels: lv, notes, direction: d, phase: "expired", title: "今天的跳空突破已經做過", detail: "一天最多一筆。" };
      const entryBar = visible.find(b => b.m === cm + 1);
      const reason = gapText + "、前 30 分鐘沒回補；" + hm(s) + " 的 5 分 K 收 " + f2(c) + "，突破開盤區間" + (up ? "高點 " : "低點 ") + f2(edge);
      return { ...base, levels: lv, notes, direction: d, phase: "signal", title: up ? "跳空向上、突破開盤區間" : "跳空向下、跌破開盤區間",
        detail: reason + "。下一分鐘開盤順勢進場，停損 " + f2(sl) + " 點、止盈 " + f2(tp) + " 點（1:" + RULE.r + "）。",
        signal: { direction: d, confirmedMinute: cm, minute: cm + 1, entry: entryBar ? entryBar.o : null, slPts: sl, tpPts: tp, reason } };
    }
    if (completedThrough >= 719) return { ...base, levels: lv, notes, direction: d, phase: "expired", title: "11:59 前沒有突破開盤區間，今天不交易", detail: gapText + "，但沒有延續。" };
    return { ...base, levels: lv, notes, direction: d, phase: "waiting", title: gapText + "、沒回補，等突破開盤區間" + (up ? "高點" : "低點"),
      detail: "開盤區間 " + f2(lv.ORL) + "～" + f2(lv.ORH) + "。5 分 K 收盤" + (up ? "高於 " : "低於 ") + f2(edge) + " 就順勢進場。" };
  }

  const api = { evaluate, RULE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RRCoach = api;
})(typeof window === "undefined" ? globalThis : window);
