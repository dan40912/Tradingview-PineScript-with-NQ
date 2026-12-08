// 內建 AI 交易員：在瀏覽器執行的策略模型，不呼叫外部服務。
// 只讀游標之前已完成的 1 分 K（不含當根），每根完整 5 分 K 收盤判斷一次。
// 每種策略回傳：動作、信心、理由、逐項檢查、TP／SL（點數，0.25 tick，符合 ai-exits-v1 範圍）。
(function(root) {
  const VERSION = "ai-traders-v1";
  const LOOKBACK = 10;
  const THRESHOLD = 60;
  const TICK = 0.25;
  const snap = value => Math.round(value / TICK) * TICK;
  const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));
  const fmt = (value, digits = 2) => Number.isFinite(value) ? value.toFixed(digits) : "—";

  const STRATEGIES = {
    auto:{key:"auto", name:"自動選擇", persona:"策略教練", summary:"先判斷現在是趨勢、盤整還是轉換期，再挑最適合的策略。"},
    trend:{key:"trend", name:"趨勢跟隨", persona:"市場觀察員", summary:"均線同向、走勢有效率時，順著方向進場。"},
    reversion:{key:"reversion", name:"區間反轉", persona:"風控主管", summary:"盤整時價格離均值太遠，賭它回到中間。"},
    breakout:{key:"breakout", name:"突破追價", persona:"執行審查員", summary:"收盤突破前 10 根高低點且實體夠大，跟著突破方向。"}
  };

  function ema(values, period) {
    const k = 2 / (period + 1);
    let out = values[0];
    for (const value of values.slice(1)) out = value * k + out * (1 - k);
    return out;
  }
  function indicators(bars) {
    if (bars.length < LOOKBACK + 1) return null;
    const last = bars.at(-1), window = bars.slice(-LOOKBACK), closes = bars.map(bar => bar.c);
    const ranges = window.map((bar, i) => {
      const prev = bars[bars.length - LOOKBACK + i - 1];
      return Math.max(bar.h - bar.l, Math.abs(bar.h - prev.c), Math.abs(bar.l - prev.c));
    });
    const atr = ranges.reduce((a, b) => a + b, 0) / LOOKBACK;
    const path = window.reduce((sum, bar, i) => sum + Math.abs(bar.c - (i ? window[i - 1].c : bars[bars.length - LOOKBACK - 1].c)), 0);
    const er = path ? Math.abs(last.c - bars[bars.length - LOOKBACK - 1].c) / path : 0;
    const fast = ema(closes, 5), slow = ema(closes, 13), fastBefore = ema(closes.slice(0, -3), 5);
    const sma = window.reduce((sum, bar) => sum + bar.c, 0) / LOOKBACK;
    const sd = Math.sqrt(window.reduce((sum, bar) => sum + (bar.c - sma) ** 2, 0) / LOOKBACK);
    const prior = bars.slice(-LOOKBACK - 1, -1);
    const prevHigh = Math.max(...prior.map(bar => bar.h)), prevLow = Math.min(...prior.map(bar => bar.l));
    const body = Math.abs(last.c - last.o), range = Math.max(TICK, last.h - last.l);
    return {last, atr, er, fast, slow, slope:fast - fastBefore, sma, sd, z:sd ? (last.c - sma) / sd : 0, prevHigh, prevLow, bodyRatio:body / range};
  }
  const stopFrom = atr => snap(clamp(1.5 * atr, 2, 40));
  const check = (label, ok, detail) => ({label, ok:!!ok, detail});
  const waitResult = (key, confidence, reason, checks) => ({action:"wait", confidence:Math.round(clamp(confidence, 0, 59)), reason, checks, tpPoints:null, slPoints:null, strategy:key});

  function trend(x) {
    const dir = x.fast > x.slow ? 1 : x.fast < x.slow ? -1 : 0;
    const checks = [
      check("走勢效率 ≥ 0.35", x.er >= 0.35, "效率 " + fmt(x.er)),
      check("快慢均線同向", dir !== 0, dir > 0 ? "EMA5 在 EMA13 之上" : dir < 0 ? "EMA5 在 EMA13 之下" : "均線糾結"),
      check("收盤在快線同側", dir !== 0 && Math.sign(x.last.c - x.fast) === dir, "收盤 " + fmt(x.last.c) + "／EMA5 " + fmt(x.fast)),
      check("快線斜率同向", dir !== 0 && Math.sign(x.slope) === dir, "3 根斜率 " + fmt(x.slope))
    ];
    const passed = checks.filter(item => item.ok).length;
    if (passed < 4) return waitResult("trend", 20 + passed * 10, "趨勢條件 " + passed + "／4，還不夠明確，先觀望。", checks);
    const sl = stopFrom(x.atr);
    return {action:dir > 0 ? "long" : "short", confidence:Math.round(clamp(55 + x.er * 50, 60, 95)), reason:(dir > 0 ? "多頭" : "空頭") + "趨勢成立（效率 " + fmt(x.er) + "），順勢" + (dir > 0 ? "做多" : "做空") + "，止損 1.5 倍波動、目標 2 倍風險。", checks, slPoints:sl, tpPoints:snap(sl * 2), strategy:"trend"};
  }
  function reversion(x) {
    const dir = x.z <= -1.2 ? 1 : x.z >= 1.2 ? -1 : 0;
    const checks = [
      check("走勢效率 ≤ 0.30（盤整）", x.er <= 0.30, "效率 " + fmt(x.er)),
      check("偏離均值 ≥ 1.2 個標準差", dir !== 0, "z 值 " + fmt(x.z)),
      check("最後一根沒有繼續擴大", dir !== 0 && (dir > 0 ? x.last.c >= x.last.o : x.last.c <= x.last.o), dir > 0 ? "收紅或平" : dir < 0 ? "收黑或平" : "—")
    ];
    const passed = checks.filter(item => item.ok).length;
    if (passed < 3) return waitResult("reversion", 20 + passed * 12, "區間反轉條件 " + passed + "／3，價格還沒偏離到值得反向。", checks);
    const sl = stopFrom(x.atr);
    const tp = snap(clamp(Math.abs(x.last.c - x.sma), Math.max(TICK, sl * 0.5), sl * 3));
    return {action:dir > 0 ? "long" : "short", confidence:Math.round(clamp(50 + (Math.abs(x.z) - 1.2) * 30 + (0.30 - x.er) * 60, 60, 90)), reason:"盤整中偏離均值 " + fmt(Math.abs(x.z)) + " 個標準差，" + (dir > 0 ? "做多" : "做空") + "等它回到均值 " + fmt(x.sma) + "。", checks, slPoints:sl, tpPoints:tp, strategy:"reversion"};
  }
  function breakout(x) {
    const dir = x.last.c > x.prevHigh ? 1 : x.last.c < x.prevLow ? -1 : 0;
    const checks = [
      check("收盤突破前 10 根高低點", dir !== 0, "高 " + fmt(x.prevHigh) + "／低 " + fmt(x.prevLow) + "／收 " + fmt(x.last.c)),
      check("實體佔整根 ≥ 50%", x.bodyRatio >= 0.5, "實體比 " + fmt(x.bodyRatio)),
      check("走勢效率 ≥ 0.25", x.er >= 0.25, "效率 " + fmt(x.er))
    ];
    const passed = checks.filter(item => item.ok).length;
    if (passed < 3) return waitResult("breakout", 20 + passed * 12, "突破條件 " + passed + "／3，沒有有效突破。", checks);
    const sl = stopFrom(x.atr);
    return {action:dir > 0 ? "long" : "short", confidence:Math.round(clamp(55 + x.bodyRatio * 20 + x.er * 20, 60, 92)), reason:"收盤" + (dir > 0 ? "突破前高" : "跌破前低") + "、實體夠大，跟著突破方向" + (dir > 0 ? "做多" : "做空") + "，目標 2 倍風險。", checks, slPoints:sl, tpPoints:snap(sl * 2), strategy:"breakout"};
  }
  const RUN = {trend, reversion, breakout};

  function regimeOf(x) {
    if (x.er >= 0.4) return {key:"trend", name:"趨勢盤", order:["trend","breakout"]};
    if (x.er <= 0.25) return {key:"range", name:"盤整", order:["reversion"]};
    return {key:"transition", name:"轉換期", order:["breakout","trend","reversion"]};
  }

  // ctx: {strategy, bars: 已完成 1 分 K, instrument, remainingRisk}
  function decide(ctx) {
    const key = STRATEGIES[ctx.strategy] ? ctx.strategy : "auto";
    const x = indicators(ctx.bars || []);
    if (!x) return {...waitResult(key, 0, "已完成 K 棒不足 " + (LOOKBACK + 1) + " 根，先觀察。", [check("資料足夠", false, (ctx.bars || []).length + " 根")]), regime:null, version:VERSION};
    let result, regime = null;
    if (key === "auto") {
      regime = regimeOf(x);
      const tries = regime.order.map(name => RUN[name](x));
      result = tries.find(item => item.action !== "wait") || tries[0];
      const used = STRATEGIES[result.strategy].name;
      result = {...result, reason:"判斷為" + regime.name + "（效率 " + fmt(x.er) + "），選用「" + used + "」：" + result.reason,
        checks:[check("盤勢判斷：" + regime.name, true, "效率 " + fmt(x.er) + " → 優先 " + regime.order.map(name => STRATEGIES[name].name).join("、")), ...result.checks]};
    } else result = RUN[key](x);
    const threshold = Number.isFinite(ctx.threshold) ? ctx.threshold : THRESHOLD;
    if (result.action !== "wait" && result.confidence < threshold) result = waitResult(result.strategy, result.confidence, "信心 " + result.confidence + " 不足 " + threshold + "，觀望。", result.checks);
    const metrics = {atr:+fmt(x.atr), efficiency:+fmt(x.er), z:+fmt(x.z), emaFast:+fmt(x.fast), emaSlow:+fmt(x.slow)};
    return {...result, selected:key, regime:regime?.name || null, metrics, version:VERSION};
  }

  root.GoodTraderAITraders = {VERSION, LOOKBACK, THRESHOLD, STRATEGIES, indicators, decide};
})(globalThis);
