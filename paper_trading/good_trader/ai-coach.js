"use strict";

// AI 判斷教練（Codex CLI）：瀏覽器和 Node 共用
// - snapshot()：把「游標之前」的盤勢整理成 AI 看的資料。日期不給、價格一律換成「相對 09:30 開盤的點數」，
//   避免模型認出歷史上的某一天（盲測）。
// - evaluate()：和其他教練一樣的介面；AI 的決定由主程式非同步取得後放進 decisions，這裡只負責轉成進場訊號。
// - 風控在程式裡：止損點數有上下限、一天最多 2 筆、虧損即停、每日虧損上限，AI 只決定「做不做、方向、止盈止損、原因」。
// 研究用途，不是投資建議。
(function (root) {
  const f2 = v => Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const hm = m => { const x = ((m % 1440) + 1440) % 1440; return String(Math.floor(x / 60)).padStart(2, "0") + ":" + String(x % 60).padStart(2, "0"); };
  const snap = p => Math.round(p / 0.25) * 0.25;
  const LAST_DECISION = 720;   // 11:59 那根 5 分 K 收盤後最後一次判斷（12:00 開盤進場）

  // 止損點數的範圍（跟著當天平均振幅），止盈 1～4 倍止損
  function limits(atr) {
    const a = atr > 0 ? atr : 300;
    const slMin = Math.max(6, snap(0.03 * a)), slMax = Math.max(slMin, Math.min(120, snap(0.15 * a)));
    return { slMin, slMax, rrMin: 1, rrMax: 4 };
  }

  // 該不該在 minute m 的開盤詢問 AI（m 是剛收完一根 K 棒後的下一分鐘）
  function isDecisionMinute(m, every) {
    if (m < 575 || m > LAST_DECISION) return false;
    return every === 1 ? true : (m - 570) % 5 === 0;
  }

  // 整理給 AI 的盤勢（只用 m 之前完成的 K 棒，加上 m 這根的開盤價）
  function snapshot(day, visible, m, ctx) {
    const done = visible.filter(b => b.m < m && b.c != null), cur = visible.find(b => b.m === m);
    const openBar = visible.find(b => b.m === 570); if (!openBar) return null;
    const o0 = openBar.o, rel = p => p == null || !Number.isFinite(p) ? null : Math.round((p - o0) * 100) / 100;
    const at = new Map(done.map(b => [b.m, b]));
    const pre = done.filter(b => b.m < 570), rth = done.filter(b => b.m >= 570);
    const or = rth.filter(b => b.m < 600);
    let pv = 0, vv = 0; for (const b of rth) { const w = Math.max(b.v || 0, 1); pv += (b.h + b.l + b.c) / 3 * w; vv += w; }
    const five = [];
    for (let s = -360; s + 4 < m; s += 5) {
      const g = []; for (let j = 0; j < 5; j++) { const x = at.get(s + j); if (x) g.push(x); }
      if (g.length < 3) continue;
      five.push({ t: hm(s), o: rel(g[0].o), h: rel(Math.max(...g.map(x => x.h))), l: rel(Math.min(...g.map(x => x.l))), c: rel(g.at(-1).c) });
    }
    const lv = day.lv || {}, atr = ctx.atr, lim = limits(atr);
    return {
      note: "價格都是相對今天 09:30 開盤價的點數（開盤＝0）。日期不提供。NQ 每點 $20、MNQ 每點 $2。",
      time_et: hm(m), minutes_to_last_entry: Math.max(0, LAST_DECISION - m),
      price_now: rel(cur ? cur.o : done.at(-1)?.c),
      avg_daily_range_points: atr ? Math.round(atr) : null,
      today_range_so_far: rth.length ? Math.round(Math.max(...rth.map(b => b.h)) - Math.min(...rth.map(b => b.l))) : 0,
      vwap: vv ? rel(pv / vv) : null,
      levels: {
        prev_day_high: rel(lv.PDH), prev_day_low: rel(lv.PDL), prev_day_close: rel(lv.PDC),
        prev_value_area_high: rel(lv.VAH), prev_poc: rel(lv.POC), prev_value_area_low: rel(lv.VAL),
        overnight_high: pre.length ? rel(Math.max(...pre.map(b => b.h))) : null, overnight_low: pre.length ? rel(Math.min(...pre.map(b => b.l))) : null,
        opening_range_high: m >= 600 && or.length ? rel(Math.max(...or.map(b => b.h))) : null, opening_range_low: m >= 600 && or.length ? rel(Math.min(...or.map(b => b.l))) : null,
      },
      bars_5m_recent: five.slice(-18),
      closes_1m_recent: done.slice(-10).map(b => rel(b.c)),
      coaches: ctx.coaches,
      account: ctx.account,
      limits: { stop_points_min: lim.slMin, stop_points_max: lim.slMax, take_profit_multiple_of_stop_min: lim.rrMin, take_profit_multiple_of_stop_max: lim.rrMax },
    };
  }

  // AI 該不該在 minute m 被詢問（遊戲和回測共用同一套條件）
  function shouldAsk(m, st) {
    const cs = st.coachState, R = st.rule;
    if ((cs.trade && !cs.trade.result) || cs.trades.length >= R.maxTrades || (cs.trades.length && R.stopAfterLoss && cs.trades.at(-1).result.net < 0) || st.locked) return false;
    return isDecisionMinute(m, st.every) && m > cs.after && !st.decided;
  }

  // 組出快照需要的教練狀態與帳戶資料（遊戲和回測共用）
  function context(day, vis, m, st) {
    const sum = r => ({ phase: r.phase, title: r.title, direction: r.direction || 0, count: r.count || 0, signal: r.signal ? { direction: r.signal.direction, minute: hm(r.signal.minute) } : null });
    const cs = st.coachState;
    return { atr: st.atr,
      coaches: { i2: sum(st.ValueCoach.evaluate(day, vis, m - 1)), c1: sum(st.RRCoach.evaluate({ ...day, atr: st.atr }, vis, m - 1)) },
      account: { pnl_today: Math.round(st.pnl), remaining_loss_allowance: st.remaining, roundtrip_commission_per_contract: st.comm[st.size.inst] * 2, max_trades_today: st.rule.maxTrades, stop_after_a_loss: true,
        trades_today: cs.trades.map(t => ({ side: t.side > 0 ? "long" : "short", points: t.result.pts, exit: t.result.why })), contracts: st.size.qty + " " + st.size.inst } };
  }

  // 把 AI 回來的決定修正到允許範圍（程式負責風控）
  function clampDecision(d, atr) {
    const lim = limits(atr);
    const action = ["long", "short", "wait"].includes(d && d.action) ? d.action : "wait";
    let sl = Number(d && d.sl_points), tp = Number(d && d.tp_points);
    if (!Number.isFinite(sl)) sl = lim.slMin; if (!Number.isFinite(tp)) tp = sl * 2;
    sl = Math.min(lim.slMax, Math.max(lim.slMin, snap(sl)));
    tp = Math.min(sl * lim.rrMax, Math.max(sl * lim.rrMin, snap(tp)));
    const adjusted = action !== "wait" && (sl !== snap(Number(d.sl_points)) || tp !== snap(Number(d.tp_points)));
    return { action, confidence: Math.max(0, Math.min(100, Math.round(Number(d && d.confidence) || 0))), sl_points: sl, tp_points: tp,
      reason: String((d && d.reason) || "").slice(0, 300), checks: Array.isArray(d && d.checks) ? d.checks.slice(0, 8) : [], adjusted };
  }

  // 教練介面：decisions 是 { minute: decision }（主程式填入），只讀 m 之前的資料
  function evaluate(day, visible, completedThrough, opts) {
    const o = Object.assign({ after: -Infinity, decisions: {}, every: 5 }, opts || {});
    const m = completedThrough + 1, lv = { ...(day.lv || {}) };
    const base = { direction: 0, count: 0, signal: null, levels: lv, checks: [], notes: [], open: null, aiChecks: [] };
    if (day.sameContract !== true) return { ...base, phase: "unavailable", title: day.sameContract === false ? "換月日，今天不交易" : "前日合約未核對，今天不交易", detail: "價位必須來自同一個合約。" };
    const keys = Object.keys(o.decisions).map(Number).filter(k => k <= m).sort((a, b) => a - b);
    const notes = keys.map(k => { const d = o.decisions[k]; return { m: k, text: "AI 判斷：" + (d.action === "long" ? "做多" : d.action === "short" ? "做空" : "觀望") + (d.error ? "（" + d.error + "）" : "（信心 " + d.confidence + "）") + "。" + d.reason }; });
    const last = keys.length ? o.decisions[keys.at(-1)] : null;
    const aiChecks = last ? last.checks : [];
    if (m < 575) return { ...base, notes, phase: "premarket", title: "等 09:35 第一根 5 分 K 收盤", detail: "之後每根" + (o.every === 1 ? " 1 分 K" : " 5 分 K") + "收盤，AI 看一次盤決定要不要進場。" };
    const d = o.decisions[m];
    if (d && d.action !== "wait" && !d.error && m > o.after) {
      const entryBar = visible.find(b => b.m === m), dir = d.action === "long" ? 1 : -1;
      return { ...base, notes, aiChecks, direction: dir, phase: "signal", title: "AI 決定" + (dir > 0 ? "做多" : "做空") + "（信心 " + d.confidence + "）", detail: d.reason,
        signal: { direction: dir, confirmedMinute: m - 1, minute: m, entry: entryBar ? entryBar.o : null, slPts: d.sl_points, tpPts: d.tp_points, reason: "AI（信心 " + d.confidence + "）：" + d.reason } };
    }
    if (m > LAST_DECISION) return { ...base, notes, aiChecks, phase: "expired", title: "11:59 後 AI 不再開新倉", detail: last ? "最後一次判斷：" + last.reason : "" };
    return { ...base, notes, aiChecks, phase: "waiting", title: last ? "AI：" + (last.action === "wait" ? "觀望" : last.action === "long" ? "看多" : "看空") + (last.error ? "（" + last.error + "）" : "（信心 " + last.confidence + "）") : "等 AI 第一次判斷",
      detail: last ? last.reason : "每根" + (o.every === 1 ? " 1 分 K" : " 5 分 K") + "收盤問一次 AI。" };
  }

  const api = { snapshot, context, shouldAsk, clampDecision, evaluate, isDecisionMinute, limits, LAST_DECISION };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.AICoach = api;
})(typeof window === "undefined" ? globalThis : window);
