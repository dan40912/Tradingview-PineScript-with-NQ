// AI 交易團隊：交易員依選定的交易風格做最後決定，下單前和 Good Trader 的審查角色逐一討論。
// 角色代表審查職責（見 docs/GOOD-TRADER-SPEC.md）：每個角色只負責自己的檢查，任何一個否決就不下單。
// 判斷只用游標之前已完成的 1 分 K；分析由 GoodTraderAITraders 提供，出場經 GoodTraderAIRisk 驗證。
(function(root) {
  const VERSION = "ai-desk-v1";
  const TICK = 0.25;
  const snap = value => Math.round(value / TICK) * TICK;
  const clamp = (value, lo, hi) => Math.min(hi, Math.max(lo, value));
  const money = value => (value < 0 ? "−$" : "$") + Math.abs(value).toFixed(2);

  // 交易風格：交易員願意承擔多少風險換取利潤。
  const STYLES = {
    steady:{key:"steady", name:"穩健型", tagline:"先保住本金", summary:"信心 75 以上才出手，止損較緊、目標較近；一天最多 1 筆。",
      threshold:75, slScale:0.8, tpScale:0.75, maxTrades:1, maxLosses:1, riskShare:0.5},
    balanced:{key:"balanced", name:"平衡型", tagline:"風險和報酬各半", summary:"信心 60 以上出手，止損 1.5 倍波動、目標 2 倍風險；一天最多 2 筆，虧一筆就停。",
      threshold:60, slScale:1, tpScale:1, maxTrades:2, maxLosses:1, riskShare:0.8},
    aggressive:{key:"aggressive", name:"積極型", tagline:"承擔風險，追求利潤", summary:"信心 60 以上出手，止損放寬、目標拉到約 2.7 倍風險；一天最多 4 筆，虧兩筆才停。",
      threshold:60, slScale:1.3, tpScale:1.75, maxTrades:4, maxLosses:2, riskShare:1}
  };
  // 團隊成員：交易員＋九個審查角色（沿用首頁的教練團人物）。
  const TEAM = {
    trader:{name:"交易員", asset:null},
    safety:{name:"安全守門員", asset:"safety"},
    position:{name:"部位管理員", asset:"position-manager"},
    market:{name:"市場觀察員", asset:"market-scan"},
    policy:{name:"策略教練", asset:"master-policy"},
    authorization:{name:"授權確認員", asset:"authorization"},
    tpsl:{name:"停利停損教練", asset:"tp-sl"},
    risk:{name:"風控主管", asset:"risk-manager"},
    execution:{name:"執行審查員", asset:"execution"},
    review:{name:"複盤教練", asset:"heartbeat-reporter"}
  };
  const say = (who, text, verdict = "info") => ({who, role:TEAM[who].name, text, verdict});

  // ctx: {style, strategy, bars（已完成 1 分 K）, instrument, remainingRisk, closed（本場已平倉，含 pnl、comm）}
  function deliberate(ctx) {
    const style = STYLES[ctx.style] || STYLES.balanced;
    const AI = root.GoodTraderAITraders;
    const strategy = AI.STRATEGIES[ctx.strategy] ? ctx.strategy : "auto";
    const instrument = ctx.instrument === "NQ" ? "NQ" : "MNQ";
    const pointValue = instrument === "NQ" ? 20 : 2, fee = instrument === "NQ" ? 2.25 : 0.75;
    const bars = ctx.bars || [], closed = ctx.closed || [];
    const remaining = Math.max(0, Number(ctx.remainingRisk) || 0);
    const talk = [];
    const base = {style:style.key, styleName:style.name, strategy, version:VERSION, tpPoints:null, slPoints:null};
    const finish = (action, confidence, reason, extra = {}) => {
      talk.push(say("trader", action === "wait" ? "決定：觀望。" + reason : "決定：" + (action === "long" ? "做多" : "做空") + " 1 口 " + instrument + "。" + reason, action === "wait" ? "wait" : "go"));
      return {...base, ...extra, action, confidence, reason, discussion:talk, checks:talk.filter(item => item.who !== "trader").map(item => ({label:item.role, ok:item.verdict !== "veto", detail:item.text}))};
    };

    if (closed.length) {
      const net = closed.reduce((sum, trade) => sum + trade.pnl - trade.comm, 0), last = closed.at(-1);
      talk.push(say("review", "今天已平倉 " + closed.length + " 筆，淨 " + money(net) + "；上一筆" + (last.why || "出場") + " " + money(last.pnl - last.comm) + "。"));
    }
    talk.push(say("safety", bars.length > AI.LOOKBACK ? "資料檢查通過：只用到已完成的第 " + bars.length + " 根，沒有當根或未來資料。" : "已完成 K 棒只有 " + bars.length + " 根，至少要 " + (AI.LOOKBACK + 1) + " 根。", bars.length > AI.LOOKBACK ? "ok" : "veto"));
    if (bars.length <= AI.LOOKBACK) return finish("wait", 0, "資料還不夠，先觀察。");

    const losses = closed.filter(trade => trade.pnl - trade.comm < 0).length;
    if (closed.length >= style.maxTrades || losses >= style.maxLosses) {
      talk.push(say("position", "今天 " + closed.length + " 筆、虧損 " + losses + " 筆，已達" + style.name + "上限（" + style.maxTrades + " 筆／虧 " + style.maxLosses + " 筆就停）。", "veto"));
      return finish("wait", 0, "已達" + style.name + "今天的交易上限，停止新增。");
    }
    talk.push(say("position", "空手，今天第 " + (closed.length + 1) + " 筆，" + style.name + "上限 " + style.maxTrades + " 筆。", "ok"));

    const decision = AI.decide({strategy, bars, instrument, remainingRisk:remaining, threshold:style.threshold});
    const m = decision.metrics || {};
    const regime = m.efficiency >= 0.4 ? "趨勢盤" : m.efficiency <= 0.25 ? "盤整" : "轉換期";
    talk.push(say("market", "盤勢看起來是" + regime + "：走勢效率 " + m.efficiency + "，EMA5 " + m.emaFast + (m.emaFast > m.emaSlow ? " 在 EMA13 之上" : m.emaFast < m.emaSlow ? " 在 EMA13 之下" : " 與 EMA13 糾結") + "，偏離均值 " + m.z + " 個標準差，波動 ATR " + m.atr + " 點。"));
    const passed = decision.checks.filter(item => item.ok).length;
    const used = AI.STRATEGIES[decision.strategy]?.name || AI.STRATEGIES[strategy].name;
    const why = decision.reason.replace(/^判斷為.*?選用「[^」]*」：/, "");
    if (decision.action === "wait") {
      talk.push(say("policy", "「" + used + "」條件 " + passed + "／" + decision.checks.length + "：" + decision.reason, "wait"));
      return finish("wait", decision.confidence, "沒有足夠的進場理由。", {decision});
    }
    talk.push(say("policy", "建議" + (decision.action === "long" ? "做多" : "做空") + "：用「" + used + "」，條件 " + passed + "／" + decision.checks.length + "，信心 " + decision.confidence + "。" + why, "ok"));
    talk.push(say("authorization", "信心 " + decision.confidence + (decision.confidence >= style.threshold ? " ≥ " : " < ") + style.name + "門檻 " + style.threshold + "。", decision.confidence >= style.threshold ? "ok" : "veto"));
    if (decision.confidence < style.threshold) return finish("wait", decision.confidence, "信心不夠" + style.name + "出手。", {decision});

    const sl = snap(clamp(decision.slPoints * style.slScale, 1, 160));
    const tp = snap(clamp(decision.tpPoints * style.tpScale, Math.max(TICK, sl * 0.35), 320));
    talk.push(say("tpsl", style.name + "：止損 " + sl + " 點、止盈 " + tp + " 點，報酬約 " + (tp / sl).toFixed(1) + " 倍風險。", "ok"));
    const risk = sl * pointValue + fee * 2, budget = remaining * style.riskShare;
    const riskOk = risk <= budget + 1e-9;
    talk.push(say("risk", "這筆最多虧 " + money(risk) + "（含手續費），今天還能虧 " + money(remaining) + "，" + style.name + "單筆最多用 " + Math.round(style.riskShare * 100) + "%（" + money(budget) + "）。" + (riskOk ? "同意。" : "否決：風險太大。"), riskOk ? "ok" : "veto"));
    if (!riskOk) return finish("wait", decision.confidence, "風控主管否決。", {decision});
    const proposal = {action:decision.action, tpPoints:tp, slPoints:sl};
    const valid = root.GoodTraderAIRisk ? root.GoodTraderAIRisk.validate(proposal, instrument, remaining) : {ok:true};
    talk.push(say("execution", valid.ok ? "委託檢查通過：市價 1 口，附帶止盈止損，0.25 tick。" : "委託檢查不通過：" + valid.reason, valid.ok ? "ok" : "veto"));
    if (!valid.ok) return finish("wait", decision.confidence, "執行審查員否決。", {decision});
    return finish(decision.action, decision.confidence, "團隊同意，止盈 " + tp + "／止損 " + sl + " 點。", {decision, tpPoints:tp, slPoints:sl});
  }

  root.GoodTraderAIDesk = {VERSION, STYLES, TEAM, deliberate};
})(globalThis);
