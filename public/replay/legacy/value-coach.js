"use strict";

// I2 v1 reference rules from NQ_I2_價值區助手.pine and docs/03_交易邏輯設計.md.
// Consumers provide only bars available at the replay cursor. No daily outcomes are used.
(function (root) {
  // opts（高頻策略用）：from＝只計算從這個分鐘開始的 5 分 K（出場後重新數）；k＝要幾根；
  //   skipBlock＝條件落在 09:58–10:02 時不取消當天，而是重新數；tp／sl＝點數
  function evaluate(day, visible, completedThrough, opts) {
    const o = Object.assign({ from: 570, k: 2, skipBlock: false, tp: 55, sl: 145 }, opts || {});
    const lv = day.lv || {};
    const base = { direction: 0, count: 0, signal: null, levels: lv, checks: [] };
    if (![lv.VAL, lv.VAH].every(Number.isFinite) || lv.VAL >= lv.VAH) {
      return { ...base, phase: "unavailable", title: "價值區資料不足", detail: "今天不交易。" };
    }
    if (day.sameContract !== true) {
      return { ...base, phase: "unavailable", title: day.sameContract === false ? "換月日，今天不交易" : "前日合約未核對，今天不交易", detail: "價值區必須來自同一個合約。" };
    }
    const opening = visible.find(bar => bar.m === 570);
    const checks = [];
    if (!opening) return { ...base, phase: "premarket", title: "等 09:30 開盤", detail: "開盤在 VAH 上方只做空，在 VAL 下方只做多。" };
    const direction = opening.o > lv.VAH ? -1 : opening.o < lv.VAL ? 1 : 0;
    base.open = opening.o;
    if (!direction) return { ...base, phase: "skip", title: "開盤在價值區內，今天不交易", detail: "I2 只做開盤在區外、再收回區內的走勢。" };
    base.checks = checks;

    const completed = new Map(visible.filter(bar => bar.m <= completedThrough).map(bar => [bar.m, bar]));
    let count = 0;
    for (let closeMinute = 574; closeMinute <= Math.min(689, completedThrough); closeMinute += 5) {
      if (closeMinute - 4 < o.from) continue;
      const group = Array.from({ length: 5 }, (_, index) => completed.get(closeMinute - 4 + index));
      if (group.some(bar => !bar)) return { ...base, direction, phase: "unavailable", title: "5 分 K 資料不完整", detail: "無法核對收回條件，今天不交易。" };
      const close = group[4].c;
      const inside = close >= lv.VAL && close <= lv.VAH;
      count = inside ? count + 1 : 0;
      checks.push({ m: closeMinute, close, inside, count });
      if (count < o.k) continue;
      const entryMinute = closeMinute + 1;
      if (entryMinute >= 598 && entryMinute <= 602) {
        if (o.skipBlock) { count = 0; continue; }
        return { ...base, direction, count, phase: "blocked", title: "條件落在 09:58–10:02，今天取消", detail: "避開時段不進場，也不延後補做。" };
      }
      const entryBar = visible.find(bar => bar.m === entryMinute);
      const entry = entryBar ? entryBar.o : null;
      return {
        ...base, direction, count, phase: "signal",
        title: direction > 0 ? "做多條件成立" : "做空條件成立",
        detail: "開盤在區外，連續 " + o.k + " 根 5 分 K 收回區內。下一分鐘開盤進場。",
        signal: { direction, confirmedMinute: closeMinute, minute: entryMinute, entry,
          tp: entry == null ? null : entry + direction * o.tp,
          sl: entry == null ? null : entry - direction * o.sl }
      };
    }
    if (completedThrough >= 689) return { ...base, direction, count, phase: "expired", title: "11:29 前沒有收回，今天不交易", detail: "觀察時段結束，沒有符合條件的進場點。" };
    return { ...base, direction, count, phase: "waiting",
      title: direction > 0 ? "等收回價值區，只找多單" : "等收回價值區，只找空單",
      detail: "5 分 K 收回區內 " + count + "/" + o.k + "。" };
  }

  const api = { evaluate };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ValueCoach = api;
})(typeof window === "undefined" ? globalThis : window);
