"use strict";
// 延續型進場（高 RR 第 2 輪）：C1 跳空不回補、C2 趨勢日。研究與遊戲自我檢查共用
const f2 = v => v.toFixed(2), hm = m => String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0");
// C1 跳空不回補
function C1(D, atr) {
  const { lv, five, bars } = D, open = D.open; if (open == null || lv.ORH == null || !Number.isFinite(lv.PDC)) return [];
  const gap = open - lv.PDC; if (Math.abs(gap) < 0.25 * atr) return [];
  const up = gap > 0; if (up ? lv.ORL <= lv.PDC : lv.ORH >= lv.PDC) return [];
  const x = five.find(y => y.cm >= 604 && y.cm <= 719 && (up ? y.c > lv.ORH : y.c < lv.ORL)); if (!x) return [];
  return [{ mod: "C1", t: x.cm, side: up ? 1 : -1, type: "mkt", m: x.cm + 1, struct: null,
    why: `開盤跳空 ${gap > 0 ? "+" : "−"}${f2(Math.abs(gap))} 點（≥ 0.25 ATR）、前 30 分鐘沒回補；${hm(x.s)} 的 5 分 K 收 ${f2(x.c)} 突破開盤區間${up ? "高" : "低"}` }];
}
// C2 趨勢日
function C2(D) {
  const { lv, five } = D; if (lv.ORH == null) return [];
  const first = five.filter(y => y.cm >= 574 && y.cm <= 629); if (first.length < 10 || first.some(y => y.vwap == null)) return [];
  const bull = first.every(y => y.c > y.vwap), bear = first.every(y => y.c < y.vwap); if (!bull && !bear) return [];
  const x = five.find(y => y.cm >= 634 && y.cm <= 719 && (bull ? y.c > lv.ORH : y.c < lv.ORL)); if (!x) return [];
  return [{ mod: "C2", t: x.cm, side: bull ? 1 : -1, type: "mkt", m: x.cm + 1, struct: null,
    why: `09:30–10:29 每根 5 分 K 都收在 VWAP ${bull ? "上" : "下"}方（趨勢日）；${hm(x.s)} 收 ${f2(x.c)} 突破開盤區間${bull ? "高" : "低"}` }];
}

module.exports = { C1, C2 };
