"use strict";

// 高 RR 教練（實驗）：破底翻／破頂翻＋結構停損＋止盈 5 倍風險
// 規則與 research/strategy_modules/modules.js 的 M1 相同（research/high_rr 逐筆核對）：
//   關鍵低點 L ∈ {前日低 PDL, 夜盤低 ONL, 開盤 30 分鐘低（10:00 後）}；
//   最近 3 根 5 分 K 內有一根最低 < L − 2，這根 5 分 K 收盤 > L、前一根收盤 ≤ L → 下一分鐘開盤做多；
//   停損放在這段最低點下方 2 點（最多 30 點，超過不做），止盈＝風險 × 5。高點對稱做空。
// 只讀取回放游標之前的 K 棒。研究用途，不是投資建議。
(function (root) {
  const f2 = v => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const hm = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, "0") + ":" + String(x % 60).padStart(2, "0"); };

  // opts.after：上一筆出場的分鐘，新訊號的進場分鐘要晚於它
  function evaluate(day, visible, completedThrough, opts) {
    const o = Object.assign({ after: -Infinity }, opts || {});
    const lv = { ...(day.lv || {}) };
    const base = { direction: 0, count: 0, signal: null, levels: lv, checks: [], notes: [], open: null };
    if (day.sameContract !== true) return { ...base, phase: "unavailable", title: day.sameContract === false ? "換月日，今天不交易" : "前日合約未核對，今天不交易", detail: "前日高低點必須來自同一個合約。" };
    if (![lv.PDH, lv.PDL].every(Number.isFinite)) return { ...base, phase: "unavailable", title: "前日高低點資料不足", detail: "今天不交易。" };
    const done = visible.filter(b => b.m <= completedThrough && b.c != null), at = new Map(done.map(b => [b.m, b]));
    const pre = done.filter(b => b.m < 570);
    lv.ONH = pre.length ? Math.max(...pre.map(b => b.h)) : null;
    lv.ONL = pre.length ? Math.min(...pre.map(b => b.l)) : null;
    if (completedThrough < 573) return { ...base, phase: "premarket", title: "等 09:30 開盤", detail: "盯前日高低、夜盤高低：跌破再收回做多，突破再收回做空。" };
    const or = done.filter(b => b.m >= 570 && b.m < 600);
    if (completedThrough >= 599 && or.length) { lv.ORH = Math.max(...or.map(b => b.h)); lv.ORL = Math.min(...or.map(b => b.l)); }
    // 5 分 K（從 18:00 起對齊，和研究相同）
    const five = [];
    for (let s = -360; s + 4 <= completedThrough; s += 5) {
      const g = []; for (let j = 0; j < 5; j++) { const x = at.get(s + j); if (x) g.push(x); }
      if (g.length < 3) continue;
      five.push({ s, cm: s + 4, h: Math.max(...g.map(x => x.h)), l: Math.min(...g.map(x => x.l)), c: g.at(-1).c });
    }
    const notes = [];
    for (let i = 3; i < five.length; i++) {
      const x = five[i]; if (x.cm < 574 || x.cm > 719) continue;
      const last3 = five.slice(i - 2, i + 1), lo = Math.min(...last3.map(y => y.l)), hi = Math.max(...last3.map(y => y.h)), prev = five[i - 1];
      const lows = [["前日低 PDL", lv.PDL], ["夜盤低 ONL", lv.ONL]].concat(x.cm >= 604 ? [["開盤區間低", lv.ORL]] : []);
      const highs = [["前日高 PDH", lv.PDH], ["夜盤高 ONH", lv.ONH]].concat(x.cm >= 604 ? [["開盤區間高", lv.ORH]] : []);
      // 盯盤回報：這根 5 分 K 收盤離最近的關鍵價位多遠
      const near = lows.concat(highs).filter(([, L]) => L != null).map(([n, L]) => [n, L, Math.abs(x.c - L)]).sort((a, b) => a[2] - b[2])[0];
      if (near) notes.push({ m: x.cm + 1, text: hm(x.s) + " 的 5 分 K 收 " + f2(x.c) + "；最近的關鍵價位是" + near[0] + " " + f2(near[1]) + "（差 " + f2(near[2]) + " 點）。" });
      if (x.cm + 1 <= o.after) continue;
      let sig = null;
      for (const [name, L] of lows) if (L != null && lo < L - 2 && x.c > L && prev.c <= L) { sig = { direction: 1, name, L, ext: lo, struct: lo - 2 }; break; }
      if (!sig) for (const [name, L] of highs) if (L != null && hi > L + 2 && x.c < L && prev.c >= L) { sig = { direction: -1, name, L, ext: hi, struct: hi + 2 }; break; }
      if (!sig) continue;
      const entryBar = visible.find(b => b.m === x.cm + 1), d = sig.direction;
      const reason = (d > 0 ? "跌破" : "突破") + sig.name + " " + f2(sig.L) + " 到 " + f2(sig.ext) + " 後，" + hm(x.s) + " 的 5 分 K 收回 " + f2(x.c) + "（" + (d > 0 ? "破底翻" : "破頂翻") + "）";
      return { ...base, levels: lv, notes, direction: d, phase: "signal", title: d > 0 ? "破底翻成立" : "破頂翻成立", detail: reason + "。下一分鐘開盤進場，停損放在" + (d > 0 ? "最低點下方" : "最高點上方") + " 2 點。",
        signal: { direction: d, confirmedMinute: x.cm, minute: x.cm + 1, entry: entryBar ? entryBar.o : null, struct: sig.struct, reason, level: sig.name } };
    }
    if (completedThrough >= 719) return { ...base, levels: lv, notes, phase: "expired", title: "11:59 前沒有破底翻／破頂翻，今天不交易", detail: "觀察時段結束。" };
    return { ...base, levels: lv, notes, phase: "waiting", title: "盯關鍵價位：跌破再收回做多，突破再收回做空",
      detail: "前日低 " + f2(lv.PDL) + " · 夜盤低 " + (lv.ONL != null ? f2(lv.ONL) : "—") + (lv.ORL != null ? " · 開盤區間低 " + f2(lv.ORL) : "") + "｜前日高 " + f2(lv.PDH) + " · 夜盤高 " + (lv.ONH != null ? f2(lv.ONH) : "—") + (lv.ORH != null ? " · 開盤區間高 " + f2(lv.ORH) : "") };
  }

  const api = { evaluate };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RRCoach = api;
})(typeof window === "undefined" ? globalThis : window);
