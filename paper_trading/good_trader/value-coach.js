"use strict";

// I2 v1 reference rules from NQ_I2_價值區助手.pine and docs/03_交易邏輯設計.md.
// Consumers provide only bars available at the replay cursor. No daily outcomes are used.
(function (root) {
  function evaluate(day, visible, completedThrough) {
    const lv = day.lv || {};
    const base = { direction: 0, count: 0, signal: null, levels: lv };
    if (![lv.VAL, lv.VAH].every(Number.isFinite) || lv.VAL >= lv.VAH) {
      return { ...base, phase: "unavailable", title: "價值區資料不足", detail: "本日暫停 I2 提示。" };
    }
    if (day.sameContract !== true) {
      return { ...base, phase: "unavailable", title: day.sameContract === false ? "換月日，跳過 I2" : "前日合約尚未核對", detail: "價值區需要來自相同合約。" };
    }
    const opening = visible.find(bar => bar.m === 570);
    if (!opening) return { ...base, phase: "premarket", title: "先看區域，等 09:30 開盤", detail: "VAH 是價值區上緣、VAL 是下緣，POC 是成交最集中的價格。" };
    const direction = opening.o > lv.VAH ? -1 : opening.o < lv.VAL ? 1 : 0;
    if (!direction) return { ...base, phase: "skip", title: "開盤在區內，今天沒有 I2 進場點", detail: "等待也是決策。其他指標可供觀察。" };

    const completed = new Map(visible.filter(bar => bar.m <= completedThrough).map(bar => [bar.m, bar]));
    let count = 0;
    for (let closeMinute = 574; closeMinute <= Math.min(689, completedThrough); closeMinute += 5) {
      const group = Array.from({ length: 5 }, (_, index) => completed.get(closeMinute - 4 + index));
      if (group.some(bar => !bar)) return { ...base, direction, phase: "unavailable", title: "5 分 K 資料不完整", detail: "無法核對連續收回價值區的條件。" };
      const close = group[4].c;
      count = close >= lv.VAL && close <= lv.VAH ? count + 1 : 0;
      if (count < 2) continue;
      const entryMinute = closeMinute + 1;
      if (entryMinute >= 598 && entryMinute <= 602) {
        return { ...base, direction, count, phase: "blocked", title: "條件出現在避開時段，本日取消 I2", detail: "09:58–10:02 ET 不進場，這次訊號不延後補做。" };
      }
      const entryBar = visible.find(bar => bar.m === entryMinute);
      const entry = entryBar ? entryBar.o : null;
      return {
        ...base, direction, count, phase: "signal",
        title: direction > 0 ? "I2 做多條件成立" : "I2 做空條件成立",
        detail: "開盤在區外，連續兩根完整 5 分 K 收回區內。參考下一分鐘開盤，當日一次。",
        signal: { direction, confirmedMinute: closeMinute, minute: entryMinute, entry,
          tp: entry == null ? null : entry + direction * 55,
          sl: entry == null ? null : entry - direction * 145 }
      };
    }
    if (completedThrough >= 689) return { ...base, direction, count, phase: "expired", title: "I2 觀察時段結束", detail: "本日沒有出現符合條件的進場點。" };
    return { ...base, direction, count, phase: "waiting",
      title: direction > 0 ? "等收回價值區，再找多單" : "等收回價值區，再找空單",
      detail: "完整 5 分 K 連續收回區內 " + count + "/2。方向來自 09:30 開盤位置，仍在等待確認。" };
  }

  const api = { evaluate };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ValueCoach = api;
})(typeof window === "undefined" ? globalThis : window);
