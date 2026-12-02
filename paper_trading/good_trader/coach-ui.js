"use strict";

// 教練團：每位教練負責一件事，畫面上由負責的人說話
window.MENTORS = {
  "market-scan": "市場觀察員", "master-policy": "策略教練", "execution": "下單員", "tp-sl": "止盈止損教練",
  "risk-manager": "風控教練", "position-manager": "持倉教練", "heartbeat-reporter": "複盤教練", "safety": "安全官", "authorization": "授權官"
};
window.agentHTML = (key, size) => '<span class="agent ' + (size || "sm") + '" data-agent="' + key + '" title="' + window.MENTORS[key] + '"><img src="assets/agents/' + key + '-agent.png" alt="' + window.MENTORS[key] + '"></span>';
// 兩種策略的回測成績（research/coach_winrate，1 口 NQ、遊戲手續費）
const STRAT_INFO = {
  i2: { line: "一天最多 1 筆，等大行情；勝率較低，但總獲利較高", rules: "止盈 55 點 · 止損 145 點 · 12:29 出場 · 一天最多 1 筆", record: "回測 2024-01～2026-11：168 筆、勝率 69%、每筆 +$207｜2026：51 筆、勝率 78%、每筆 +$351" },
  ai: { line: "GPT‑6 Luna High 每根 K 棒收盤看一次盤，參考三位教練的條件和研究成績決定做不做、方向和止盈止損", rules: "09:35～11:59 判斷 · 止損範圍由程式限制（平均振幅 3%～15%）· 止盈 1～4 倍 · 一天最多 2 筆、虧損即停 · 15:55 出場", record: "尚無經模型完成的回測勝率。需要本機 AI 伺服器（見 ai/README.md）。" },
  rr: { line: "實驗：跳空不回補才進場，順勢追一段（風報比 1:2）。勝率約 4 成，大約 4 天一筆", rules: "開盤跳空 ≥ 1/4 平均振幅、前 30 分鐘沒回補、突破開盤區間 · 停損＝平均振幅 10% · 止盈 2 倍 · 15:55 出場 · 一天最多 1 筆", record: "回測 2024-01～2026-11：185 筆、勝率 38%、實際風報比 1:2.1、每筆 +$131（含滑價 +$87），三年都賺；樣本外 120 筆每筆 +$77，但筆數還不足以排除運氣（t 值 0.67，research/high_rr）" },
  hf: { line: "一天最多 5 筆，小賺多次；虧一筆當天就停。勝率高，但每筆賺得少", rules: "止盈 20 點 · 止損 100 點 · 14:59 出場 · 一天最多 5 筆", record: "回測 2024-01～2026-11：396 筆、勝率 88%、每筆 +$119｜2026：133 筆、勝率 87%、每筆 +$89（總獲利低於穩健）" }
};
const RULE_LABEL = { hf: "高頻", i2: "穩健", rr: "高 RR（實驗）" };
window.tradeModeLabel = record => {
  if (record.mode === "mixed") return "混合模式";
  if (record.mode === "ai") return record.aiProvider === "mock" ? "全 AI（模擬）" : "全 AI";
  if (record.mode === "teach") return RULE_LABEL[record.strategy] ? "教學（" + RULE_LABEL[record.strategy] + "）" : "舊教練紀錄（未標策略）";
  if (record.coach && !record.closedTrades?.some(trade => trade.mode)) return "舊教練紀錄（未標策略）";
  return "手動";
};
const LOG_MENTOR = { rearm: "master-policy", open: "market-scan", check: "market-scan", reset: "market-scan", watch: "market-scan", status: "tp-sl", entry: "execution", risk: "risk-manager", warn: "safety", win: "tp-sl", loss: "tp-sl", stop: "master-policy", handover: "authorization" };

window.createCoachUI = function (bridge) {
  const $ = selector => document.querySelector(selector);
  const escape = value => String(value).replace(/[&<>"']/g, character => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character]));
  const number = value => Number(value).toLocaleString("en-US", { maximumFractionDigits: 2 });
  const dollars = value => (value < 0 ? "−$" : "$") + number(Math.abs(value));
  const signed = value => (value < 0 ? "−$" : "+$") + Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const price = value => Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const whole = value => "$" + Math.round(value).toLocaleString("en-US");
  const time = minute => String(Math.floor(minute / 60)).padStart(2, "0") + ":" + String(Math.floor(minute % 60)).padStart(2, "0");
  let currentReview = null, tutorialStep = 0, logShown = -1, modeNotice = null;
  const reviewChart = window.createTradeReviewChart({
    canvas: $("#reviewCanvas"), range: $("#reviewRange"), time: $("#reviewChartTime"),
    entry: $("#reviewAtEntry"), exit: $("#reviewAtExit")
  });
  const lessons = [
    { mentor: "master-policy", title: "三種模式", body: "<p><b>手動</b>：你下模擬單。</p><p><b>教學</b>：規則教練依指標操作並解說。</p><p><b>全 AI</b>：AI 判斷是否進場，程式處理風控與模擬撮合。</p><p class='coach-muted'>三種都計入挑戰。</p>" },
    { mentor: "execution", title: "教練怎麼下單", body: "<p>開盤在前日價值區外 → 等 2 根 5 分 K 收回區內 → 下一分鐘開盤進場。</p><p><b>高頻</b>（預設）：止盈 20、止損 100，出場後條件再成立就再進場，一天最多 5 筆，虧一筆當天停。勝率約 88%、進出多，但每筆賺得少。</p><p><b>穩健</b>：止盈 55、止損 145、12:29 出場，一天最多 1 筆。勝率約 69%，每筆賺得多，總獲利較高。</p>" },
    { mentor: "risk-manager", title: "風險先算好", body: "<p>NQ 每點 $20，MNQ 每點 $2。觸及每日虧損上限會全部平倉，這一輪結束。</p><div class='coach-warning'>這是歷史行情模擬，不連券商。跳價可能讓虧損超過上限。</div>" },
    { mentor: "heartbeat-reporter", title: "收盤後複盤", body: "<p>按「今天收手」結算。複盤列出每筆進出場，點一下就能在圖上回看。</p>" }
  ];

  function openTutorial() {
    bridge.pause();
    $("#moreMenu").open = false;
    tutorialStep = 0;
    showLesson();
    $("#onboarding").showModal();
  }
  function showLesson() {
    const lesson = lessons[tutorialStep];
    $("#lessonProgress").innerHTML = lessons.map((_, i) => "<i class='" + (i <= tutorialStep ? "on" : "") + "'></i>").join("");
    $("#lessonMentor").innerHTML = window.agentHTML(lesson.mentor, "lg") + "<span><b>" + window.MENTORS[lesson.mentor] + "</b>" + (tutorialStep + 1) + " / " + lessons.length + "</span>";
    $("#lessonTitle").textContent = lesson.title;
    $("#lessonBody").innerHTML = lesson.body;
    $("#lessonBack").hidden = tutorialStep === 0;
    $("#lessonNext").textContent = tutorialStep === lessons.length - 1 ? "開始" : "下一步";
  }
  $("#helpCoach").onclick = openTutorial;
  $("#lessonBack").onclick = () => { tutorialStep--; showLesson(); };
  $("#lessonNext").onclick = () => {
    if (tutorialStep < lessons.length - 1) { tutorialStep++; showLesson(); }
    else { bridge.store.set("tutorialSeen", true); $("#onboarding").close(); }
  };
  $("#skipLesson").onclick = () => { bridge.store.set("tutorialSeen", true); $("#onboarding").close(); };

  function switchMode(mode) {
    const result = bridge.setMode(mode);
    modeNotice = result === true ? null : { text: result, until: Date.now() + 5000 };
    logShown = -1;
    render(); bridge.redraw();
  }
  for (const button of document.querySelectorAll("#modeSeg [data-mode]")) button.onclick = () => switchMode(button.dataset.mode);
  $("#coachTakeOver").onclick = () => switchMode("exam");
  $("#coachNext").onclick = () => bridge.coachNext();
  $("#aiEvery").onchange = () => bridge.setAiEvery(Number($("#aiEvery").value));
  for (const button of document.querySelectorAll("[data-strat]")) button.onclick = () => {
    const result = bridge.setStrategy(button.dataset.strat);
    modeNotice = result === true ? null : { text: result, until: Date.now() + 5000 };
    logShown = -1; render(); bridge.redraw();
  };
  for (const button of document.querySelectorAll("[data-cinst]")) button.onclick = () => bridge.setCoachSize({ ...bridge.getCoachSize(), inst: button.dataset.cinst });
  for (const button of document.querySelectorAll("[data-cq]")) button.onclick = () => { const v = bridge.getCoachSize(); bridge.setCoachSize({ ...v, qty: v.qty + Number(button.dataset.cq) }); };
  $("#coachQty").onchange = () => bridge.setCoachSize({ ...bridge.getCoachSize(), qty: Number($("#coachQty").value) });
  function setAvatar(el, key) {
    if (el.dataset.agent === key) return;
    el.dataset.agent = key; el.title = window.MENTORS[key];
    el.querySelector("img").src = "assets/agents/" + key + "-agent.png";
  }
  for (const button of document.querySelectorAll("[data-close-coach]")) {
    button.onclick = () => $("#" + button.dataset.closeCoach).close();
  }

  function phaseOf(view) {
    const { r, state } = view, T = state.trade;
    if (T && !T.result) return T.handedOver ? ["done", "已交給你"] : ["live", "持倉中"];
    if ((T && T.result) || (state.trades.length && (state.done || r.phase === "expired"))) return ["done", "已結束"];
    if (state.done || ["skip", "blocked", "expired", "unavailable"].includes(r.phase)) return ["done", "今天不交易"];
    if (r.phase === "premarket") return ["", "等開盤"];
    return ["watch", "觀察中"];
  }

  function renderCoach(context) {
    const view = bridge.coachView();
    if (!view) return;
    const { r, state, checks } = view, T = state.trade;
    const [phase, phaseText] = phaseOf(view);
    const speaker = T && !T.result ? (T.handedOver ? "authorization" : "tp-sl") : T ? "heartbeat-reporter" : phase === "done" ? "master-policy" : "market-scan";
    setAvatar($("#coachAvatar"), speaker); $("#coachSpeaker").textContent = window.MENTORS[speaker];
    $("#coachPhase").dataset.phase = phase; $("#coachPhase").textContent = phaseText;
    let headline = r.title, detail = r.detail;
    const exitAt = time(view.rule.exitMinute), done = state.trades.filter(t => t.result), dayNet = done.reduce((a, t) => a + t.result.net, 0);
    if (T && !T.result) { headline = (view.rule.maxTrades > 1 ? "第 " + T.n + " 筆 · " : "") + (T.side > 0 ? "多單" : "空單") + "持有中"; detail = T.handedOver ? "這筆由你管理。" : "等價格碰到止盈或止損，或 " + exitAt + " 時間出場。"; }
    else if (!T && done.length && (state.done || r.phase === "expired")) { headline = "今天 " + done.length + " 筆 · 合計 " + signed(dayNet); detail = (view.rule.kind === "c1" ? "11:59" : "11:29") + " 後不再開新倉，今天的交易結束。"; }
    else if (!T && done.length) detail = r.detail + " 今天已做 " + done.length + " 筆，合計 " + signed(dayNet) + "。";
    else if (T && T.result) { headline = done.length > 1 ? "今天 " + done.length + " 筆 · 合計 " + signed(dayNet) : (T.result.why === "時間出場" ? exitAt + " 時間出場 " : T.result.why + "出場 ") + signed(T.result.net); detail = "今天的交易結束。"; }
    $("#coachTitle").textContent = headline;
    $("#coachDetail").textContent = detail;
    $("#coachChecks").innerHTML = checks.map(c => '<li data-state="' + c.state + '"><b>' + escape(c.label) + '</b><span>' + escape(c.value) + '</span></li>').join("");

    const card = $("#coachTrade");
    card.hidden = !T;
    if (T) {
      const acct = view.portfolio[T.inst], pt = T.inst === "NQ" ? 20 : 2;
      const exit = T.result ? T.result.exit : acct.last;
      const pts = (exit - T.entry) * T.side, pnl = T.result ? T.result.net : pts * pt * T.qty;
      const pct = Math.max(0, Math.min(100, (exit - T.sl) / (T.tp - T.sl) * 100));
      const tpPts = Math.abs(T.tp - T.entry), slPts = Math.abs(T.sl - T.entry);
      card.innerHTML = '<div class="ct-head">' + window.agentHTML("tp-sl") + '<b class="' + (T.side > 0 ? "up" : "dn") + '">' + (T.side > 0 ? "多 " : "空 ") + T.qty + " " + escape(T.inst) + '</b><span class="num muted">@ ' + price(T.entry) + '</span><span class="ct-pnl ' + (pnl >= 0 ? "up" : "dn") + '">' + signed(pnl) + '</span></div>'
        + '<dl class="ct-grid"><div><dt>止盈</dt><dd class="up">' + price(T.tp) + '</dd><small>' + tpPts + ' 點</small><small>+' + whole(tpPts * pt * T.qty) + '</small></div>'
        + '<div><dt>止損</dt><dd class="dn">' + price(T.sl) + '</dd><small>' + slPts + ' 點</small><small>−' + whole(slPts * pt * T.qty) + '</small></div>'
        + '<div><dt>' + (T.result ? "出場" : "時間出場") + '</dt><dd>' + (T.result ? price(T.result.exit) : exitAt) + '</dd><small>' + (T.result ? time(T.result.t) : "收盤價") + '</small><small>' + (T.result ? escape(T.result.why) : "未結束就出場") + '</small></div></dl>'
        + '<div class="ct-range" role="img" aria-label="價格在止損和止盈之間的位置"><i style="left:' + pct.toFixed(1) + '%"></i></div>'
        + '<div class="ct-range-l"><span>SL</span><span>' + (pts >= 0 ? "+" : "−") + price(Math.abs(pts)) + ' 點</span><span>TP</span></div>'
        + '<p class="ct-why"><b>進場原因</b>：' + escape(T.reason) + '（' + time(T.confirmed) + ' 確認，' + time(T.t) + ' 開盤進場）</p>';
    }
    if (state.log.length !== logShown) {
      const fresh = logShown >= 0 ? logShown : state.log.length;
      $("#coachLog").innerHTML = state.log.map((item, i) => '<li data-kind="' + item.kind + '"' + (i >= fresh ? ' class="fresh"' : "") + '>' + window.agentHTML(LOG_MENTOR[item.kind] || "master-policy") + '<time>' + time(item.t) + '</time><span class="t">' + escape(item.text) + '</span></li>').join("") || '<li>' + window.agentHTML("market-scan") + '<time></time><span class="t coach-muted">按 ▶ 播放，教練會即時說明每一步。</span></li>';
      $("#coachLog").scrollTop = $("#coachLog").scrollHeight;
      logShown = state.log.length;
    }
    const live = T && !T.result && !T.handedOver;
    $("#coachNext").textContent = live ? "快轉到出場" : state.done || T ? "快轉到收盤" : "快轉到下一步";
    $("#coachNext").disabled = !!context.ended;
    $("#mBuy").textContent = $("#coachNext").textContent;
    // 策略：今天下過單就鎖定
    const strat = bridge.getStrategy(), info = STRAT_INFO[strat], stratLocked = (!!T || state.trades.length > 0) && !context.ended;
    for (const button of document.querySelectorAll("[data-strat]")) { button.classList.toggle("on", button.dataset.strat === strat); button.disabled = stratLocked && button.dataset.strat !== strat; }
    $("#coachStratInfo").textContent = info.line;
    $("#coachPanelTitle").textContent = context.mode === "ai" ? "全 AI · 歷史回放" : "教學模式 · 規則教練";
    $("#coachTag").textContent = view.rule.kind === "ai" ? "Codex CLI" : view.rule.kind === "c1" ? "跳空不回補規則" : "I2 價值區規則";
    // AI 伺服器狀態
    const isAI = context.mode === "ai";
    $("#aiBar").hidden = !isAI;
    $("#coachStrat").hidden = isAI;
    $("#aiLatest").hidden = !isAI || !context.aiLatest;
    $("#aiLatest").textContent = isAI && context.aiLatest ? "最近判斷理由：" + context.aiLatest.reason : "";
    if (isAI) {
      const a = bridge.aiView();
      $("#aiDot").dataset.state = a.pending ? "busy" : a.server ? (a.error ? "error" : "ok") : a.server === false ? "error" : "";
      $("#aiStatus").textContent = a.pending ? "AI 思考中…（" + time(a.pending.m) + " 這根）" : a.server === false ? "沒有連上本機 AI 伺服器：請用 node ai/server.mjs 開啟（見 ai/README.md）" : a.server ? (a.mock ? "模擬 AI（不呼叫 API）" : (a.model + (a.effort ? " · " + a.effort : ""))) + " · 已判斷 " + a.calls + " 次 · " + (a.mock ? "費用 $0" : "費用未提供") + (a.lastMs != null ? " · 上次 " + (a.lastMs / 1000).toFixed(1) + " 秒" : "") + (a.error ? " · " + a.error : "") : "檢查 AI 伺服器…";
      $("#aiEvery").disabled = !!a.pending;
      if (document.activeElement !== $("#aiEvery")) $("#aiEvery").value = String(a.every);
    }
    $("#coachRules").innerHTML = escape(info.rules) + "<br>" + escape(info.record);
    // 商品與口數：進場後鎖定
    const size = bridge.getCoachSize(), locked = !!T || !!context.ended || (isAI && !!bridge.aiView().pending), pt = size.inst === "NQ" ? 20 : 2, fee = view.comm[size.inst] * 2;
    for (const button of document.querySelectorAll("[data-cinst]")) { button.classList.toggle("on", button.dataset.cinst === size.inst); button.disabled = locked; }
    for (const button of document.querySelectorAll("[data-cq]")) button.disabled = locked;
    $("#coachQty").disabled = locked;
    if (document.activeElement !== $("#coachQty")) $("#coachQty").value = T ? T.qty : size.qty;
    const risk = (view.rule.sl * pt + fee) * size.qty, reward = (view.rule.tp * pt - fee) * size.qty, over = !T && risk > view.remaining;
    $("#coachSizeHint").innerHTML = T ? "已進場，口數鎖定。" : (view.rule.kind === "ai" ? "止損由 AI 決定，限制在 " + bridge.aiView().limits.slMin + "～" + bridge.aiView().limits.slMax + " 點（最多約 −" + whole((bridge.aiView().limits.slMax * pt + fee) * size.qty) + "）" : view.rule.kind === "c1" ? (view.r.levels.slPts ? "今天停損 " + view.r.levels.slPts + " 點（最多 −" + whole((view.r.levels.slPts * pt + fee) * size.qty) + "）· 止盈 " + view.r.levels.tpPts + " 點" : "停損＝平均振幅 10% · 止盈＝停損 × " + view.rule.r) + "（含手續費）" : "止損 −" + whole(risk) + " · 止盈 +" + whole(reward) + "（含手續費）") + (over ? '<br><span class="warn">超過今日額度 ' + whole(view.remaining) + '，虧到上限會被強制平倉。</span>' : "");
  }

  function render() {
    const context = bridge.context();
    if (!context.day) return;
    const teaching = context.mode === "teach" || context.mode === "ai";
    for (const button of document.querySelectorAll("#modeSeg [data-mode]")) button.classList.toggle("on", button.dataset.mode === context.mode);
    $("#currentReviewButton").hidden = !context.ended;
    $("#coachPane").hidden = !teaching;
    $("#ticketPane").hidden = teaching;
    $("#posCard").hidden = teaching;
    $("#eventsCard").hidden = teaching;
    if (teaching) renderCoach(context);
    let warning = "";
    if (modeNotice && modeNotice.until > Date.now()) warning = modeNotice.text;
    else if (context.ended) warning = context.locked ? "這一輪已結算。行情繼續播放，成績不變。" : "今天已結算。可以先複盤，再進入下一天。";
    else if (!teaching) {
      const positions = Object.values(context.portfolio);
      const unprotected = positions.filter(account => account.pos.qty && account.pos.sl == null).map(account => account.inst);
      const plannedRisk = context.plannedRisk;
      if (unprotected.length) warning = unprotected.join("、") + " 沒有止損。先決定在哪裡認錯。";
      else if (plannedRisk != null && plannedRisk > context.remainingRisk) warning = "這張單的止損 " + dollars(plannedRisk) + " 大於今日剩餘額度 " + dollars(context.remainingRisk) + "。";
      else if (context.pnl >= context.goal) warning = "已達今日目標。可以按「今天收手」結算。";
    }
    $("#riskNotice").hidden = !warning;
    const noticeBy = modeNotice && modeNotice.until > Date.now() ? "authorization" : context.ended ? "heartbeat-reporter" : "risk-manager";
    if ($("#riskNotice").dataset.text !== warning + noticeBy) { $("#riskNotice").dataset.text = warning + noticeBy; $("#riskNotice").innerHTML = window.agentHTML(noticeBy) + "<span>" + escape(warning) + "</span>"; }
    $("#riskNotice").dataset.kind = context.ended ? "neutral" : "attention";
  }

  function buildRecord(record) {
    const context = bridge.context();
    const signal = bridge.signal();
    const fills = context.fills.map(fill => ({ ...fill }));
    const openingOrders = context.decisions.filter(decision => decision.ok);
    const closedTrades = context.closed.map(trade => {
      const source = context.coachTrades.find(t => t.inst === trade.inst && t.t === trade.tIn && t.side === trade.side);
      if (!source) return { ...trade, mode: "exam" };
      const ai = source.rule === "ai" ? context.aiDecisions[source.t]?.meta : null;
      return { ...trade, mode: source.rule === "ai" ? "ai" : "teach", strategy: source.rule,
        aiProvider: ai?.provider, aiModel: ai?.model, aiEffort: ai?.effort, aiPromptVersion: ai?.promptVersion, handedOver: !!source.handedOver };
    });
    const modes = new Set(closedTrades.map(trade => trade.mode));
    const mode = modes.size > 1 ? "mixed" : (closedTrades[0]?.mode ?? context.mode);
    const strategy = closedTrades.find(trade => trade.mode === "teach")?.strategy ?? (mode === "teach" ? context.strategy : undefined);
    return {
      ...record,
      mode,
      strategy,
      aiProvider: mode === "ai" ? closedTrades[0]?.aiProvider : undefined,
      coach: !!context.coachUsed,
      goal: context.goal,
      endMinute: context.minute,
      fills,
      closedTrades,
      barAtEnd: { ...context.barAtEnd },
      valueArea: { ...signal.levels },
      reference: signal.signal ? { ...signal.signal } : null,
      referenceStatus: signal.title,
      referenceDetail: signal.detail,
      noStopOrders: openingOrders.filter(decision => !decision.sl).length,
      submittedOrders: openingOrders.length,
      reflection: "",
      nextAction: ""
    };
  }

  function persistReview(record) {
    const reviews = bridge.store.get("reviews", []);
    const index = reviews.findIndex(item => item.at === record.at && item.td === record.td);
    if (index < 0) reviews.unshift(record);
    else reviews[index] = record;
    return bridge.store.set("reviews", reviews);
  }

  function showInsights(record) {
    const list = $("#reviewInsights");
    list.replaceChildren();
    const cards = [];
    const add = (id,title,body,minute) => cards.push({id,title,body,minute});
    const trades = (record.closedTrades || []).filter(t => Number.isFinite(t.pnl) && Number.isFinite(t.comm));
    const fills = (record.fills || []).slice().sort((a,b) => a.t-b.t || a.id-b.id);
    const net = t => t.pnl-t.comm;
    const dollars = value => (value < 0 ? "−$" : "$") + number(Math.abs(value));

    if (record.locked) add("daily-loss","觸及每日虧損上限",
      "回到最後一次增加曝險的位置。若價格再走到原定停損，當時剩餘的日損空間足夠嗎？");
    else if (record.goal > 0 && record.pnl >= record.goal) add("daily-goal","達成每日目標",
      "收手時淨利 " + dollars(record.pnl) + "，超過目標 " + dollars(record.pnl-record.goal) + "。是哪個條件讓你決定今天停止承擔風險？");

    if (record.noStopOrders > 0) add("no-initial-stop","進場委託未附初始停損",
      "有 " + record.noStopOrders + " 筆委託沒有初始 SL。挑一筆回到進場前，指出你當時打算在哪裡承認這個想法失效。");

    if (fills.length > 1) {
      const additions=[];
      for (const fill of fills) {
        if (fill.why === "平倉" || fill.why === "停損" || fill.why === "停利" || fill.why === "當日結算") continue;
        const previous=fills.slice(0,fills.indexOf(fill)).reverse().find(item=>item.inst===fill.inst);
        if (previous && previous.side===fill.side && (fill.side>0 ? fill.price<previous.price : fill.price>previous.price)) additions.push({fill,previous});
      }
      if (additions.length) {
        const item=additions.at(-1);
        add("adverse-add","同方向部位在不利價格增加",
          item.fill.inst+" 在 "+time(item.fill.t)+" ET 再次"+(item.fill.side>0?"買進":"賣出")+"，成交價 "+number(item.fill.price)+"，前一筆 "+number(item.previous.price)+"。這次加碼前，除了價格變得更有利，圖上新增了什麼證據？",item.fill.t);
      }
      const reversals=[];
      for(let i=1;i<fills.length;i++) if(fills[i].inst===fills[i-1].inst && fills[i].side!==fills[i-1].side && fills[i].t-fills[i-1].t<=2) reversals.push(fills[i]);
      if(reversals.length) {
        const fill=reversals.at(-1);
        add("rapid-reversal","短時間內改變交易方向",
          fill.inst+" 在 "+time(fill.t)+" ET 反向成交，距前一筆方向相反的成交不超過 2 分鐘。這次反向依據是新形成的價格訊號，還是前一筆交易的結果？",fill.t);
      }
    }

    if (trades.length) {
      const worst=trades.reduce((a,b)=>net(a)<=net(b)?a:b);
      const best=trades.reduce((a,b)=>net(a)>=net(b)?a:b);
      if(net(worst)<0) add("largest-loss","最大單筆淨損",
        time(worst.tOut)+" ET 出場的 "+worst.inst+" "+worst.qty+" 口，扣費淨損 "+dollars(net(worst))+"。回看這筆：進場理由在哪個價位失效？",worst.tIn);
      if(net(best)>0 && trades.length>1 && record.pnl-net(best)<=0) add("profit-concentration","當日獲利集中在一筆",
        time(best.tOut)+" ET 的 "+best.inst+" 獲利 "+dollars(net(best))+"。扣除這筆後其餘交易合計 "+dollars(record.pnl-net(best))+"。兩種進場當時的條件有何不同？",best.tIn);
      const gross=trades.reduce((sum,t)=>sum+t.pnl,0),fees=trades.reduce((sum,t)=>sum+t.comm,0);
      if(gross>0 && gross-fees<=0) add("fees-consumed-edge","毛利被交易成本抵銷",
        "價格損益 "+dollars(gross)+"，費用 "+dollars(fees)+"。挑一筆預期空間最小的交易，估算進場前至少要有多少點空間才值得承擔成本。");
    } else if(!fills.length) {
      add("no-trade","今天沒有成交",
        "記下一個你等待的進場條件，以及盤面少了哪項證據。下次遇到相似走勢時，可以對照這次選擇。");
    } else {
      add("fills-only","成交紀錄缺少完整平倉配對",
        "這份舊紀錄無法可靠還原每次進出場。先選一筆成交，記下當時看見的依據與原定失效價。");
    }

    if (!cards.length) add("review-one","挑一筆交易重看",
      "選擇一筆交易，先停在進場時刻，寫下當時能看到的理由，再播放到出場核對。");
    for(const card of cards.slice(0,3)) {
      const item=document.createElement("li");
      const title=document.createElement("strong");
      title.textContent=card.title;
      const body=document.createElement("p");
      body.textContent=card.body;
      item.append(title,body);
      if(Number.isFinite(card.minute)) {
        const button=document.createElement("button");
        button.type="button";button.textContent="回到進場前";
        button.onclick=()=>reviewChart.seek(card.minute);
        item.append(button);
      }
      list.append(item);
    }
  }

  function openReview(record) {
    if (!record) return;
    bridge.pause();
    const context = bridge.context();
    // Older saved records contain fills only. Use matching current-session closed
    // trades when available, otherwise show the stored fills without guessing pairs.
    if (!record.closedTrades && record.td === context.day.td && record.fills?.length === context.fills.length &&
        record.fills.every((fill,index) => ["t","inst","side","qty","price"].every(key => fill[key] === context.fills[index][key]))) {
      record.closedTrades = context.closed.map(trade => ({ ...trade }));
      record.barAtEnd = { ...context.barAtEnd };
      persistReview(record);
    }
    currentReview = record;
    showInsights(record);
    $("#reviewTitle").textContent = record.td + " · " + window.tradeModeLabel(record) + "複盤";
    $("#reviewSummary").innerHTML = '<div class="review-stat"><span>淨損益</span><b class="' + (record.pnl >= 0 ? "up" : "dn") + '">' + dollars(record.pnl) + '</b></div><div class="review-stat"><span>最大回撤</span><b>' + dollars(-record.dd) + '</b></div><div class="review-stat"><span>勝率</span><b>' + (record.n ? Math.round(record.wins / record.n * 100) + "%" : "—") + '</b></div>';
    $("#reviewFacts").textContent = (record.locked ? "這一輪觸及每日虧損上限。" : "") + "點一筆交易，在圖上對照進出場。";
    const trades = record.closedTrades || [];
    const fills = record.fills || [];
    const legacy = !record.closedTrades && fills.length > 0;
    const selections = legacy ? fills.map(fill => ({ inst: fill.inst, side: fill.side, qty: fill.qty, entry: fill.price, exit: null, tIn: fill.t, tOut: fill.t, why: fill.why })) : trades;
    $("#reviewTradesTitle").textContent = legacy ? "舊紀錄成交明細" : "交易 · " + trades.length + " 筆";
    $("#reviewLegacyNotice").hidden = !legacy;
    $("#reviewChartPanel").hidden = !selections.length;
    $("#reviewSelected").hidden = !selections.length;
    $("#reviewFills").innerHTML = selections.length ? selections.map((trade,index) => {
      const net = legacy ? null : trade.pnl - trade.comm;
      return '<li><button type="button" class="review-trade" data-review-trade="' + index + '" aria-pressed="false"><span class="trade-top"><b>' + escape(trade.inst) + " · " + (trade.side > 0 ? "多單" : "空單") + " · " + trade.qty + ' 口</b><strong class="' + (net == null ? "" : net >= 0 ? "up" : "dn") + '">' + (net == null ? "成交" : dollars(net)) + '</strong></span><span class="trade-time">' + time(trade.tIn) + (legacy ? "" : " — " + time(trade.tOut)) + ' ET</span><span class="trade-prices">' + number(trade.entry) + (legacy ? "" : " ／ " + number(trade.exit)) + '</span><span class="trade-reason">' + escape((trade.mode ? window.tradeModeLabel(trade) + (trade.handedOver ? "（人工接手）" : "") + " · " : "") + trade.why) + '</span></button></li>';
    }).join("") : '<li class="review-empty">今天沒有交易。記下你在等什麼。</li>';
    const chartRecord = { ...record, endMinute: record.endMinute ?? Math.max(0,...fills.map(fill => fill.t)) };
    reviewChart.setRecord(chartRecord,bridge.getDay(record.td));
    function selectTrade(index) {
      const trade = selections[index];
      for (const button of document.querySelectorAll("[data-review-trade]")) button.setAttribute("aria-pressed",String(Number(button.dataset.reviewTrade) === index));
      const duration = Math.max(0,Math.round((trade.tOut - trade.tIn) * 60));
      const durationText = Math.floor(duration/60) + " 分 " + duration%60 + " 秒";
      $("#reviewSelected").innerHTML = '<strong>' + escape(trade.inst) + " · " + (trade.side > 0 ? "多單" : "空單") + " " + trade.qty + ' 口</strong><dl><div><dt>進場均價</dt><dd>' + number(trade.entry) + '</dd></div><div><dt>出場價</dt><dd>' + (legacy ? "—" : number(trade.exit)) + '</dd></div><div><dt>持有時間</dt><dd>' + (legacy ? "—" : durationText) + '</dd></div><div><dt>出場原因</dt><dd>' + escape(trade.why) + '</dd></div></dl>';
      reviewChart.select(trade);
      $("#reviewAtExit").disabled = legacy;
    }
    for (const button of document.querySelectorAll("[data-review-trade]")) button.onclick = () => selectTrade(Number(button.dataset.reviewTrade));
    $("#reviewReflection").value = record.reflection || "";
    $("#reviewNextAction").value = record.nextAction || "";
    $("#reviewSaved").textContent = record.reflection || record.nextAction ? "已保存在這個瀏覽器" : "";
    $("#reviewRetry").hidden=true;
    $("#reviewDialog").showModal();
    if (selections.length) selectTrade(selections.length - 1);
    requestAnimationFrame(reviewChart.draw);
  }
  $("#currentReviewButton").onclick = () => {
    const context=bridge.context();
    const record=bridge.store.get("reviews",[]).find(item=>item.td===context.day.td);
    openReview(record);
  };

  for (const input of [$("#reviewReflection"), $("#reviewNextAction")]) input.oninput = () => {
    if (!currentReview) return;
    currentReview.reflection = $("#reviewReflection").value;
    currentReview.nextAction = $("#reviewNextAction").value;
    const ok=persistReview(currentReview);
    $("#reviewSaved").textContent = ok ? "已保存在這個瀏覽器" : "儲存失敗；內容仍保留在此欄位。";
    $("#reviewRetry").hidden=ok;
  };
  $("#reviewRetry").onclick=()=>{if(!currentReview)return;const ok=persistReview(currentReview);$("#reviewSaved").textContent=ok?"已保存在這個瀏覽器":"仍未儲存，請確認瀏覽器本機儲存空間後重試。";$("#reviewRetry").hidden=ok;};

  $("#reviewArchiveButton").onclick = () => {
    bridge.pause(); $("#moreMenu").open = false;
    const reviews = bridge.store.get("reviews", []);
    $("#reviewArchiveList").innerHTML = reviews.length ? reviews.map((record, index) =>
      '<button type="button" data-archive-index="' + index + '">' + escape(record.td) + ' · ' + dollars(record.pnl) + ' · ' + escape(window.tradeModeLabel(record)) + '</button>').join("") : '<p class="coach-muted">結算後，複盤紀錄會存在這裡。</p>';
    for (const button of document.querySelectorAll("[data-archive-index]")) button.onclick = () => {
      $("#reviewArchive").close();
      openReview(reviews[Number(button.dataset.archiveIndex)]);
    };
    $("#reviewArchive").showModal();
  };

  function requestRestart() {
    bridge.pause(); $("#moreMenu").open = false;
    $("#restartSummary").textContent = "資金與達標進度會歸零，複盤紀錄會保留。";
    $("#restartConfirm").showModal();
  }
  $("#restartCancel").onclick = () => $("#restartConfirm").close();
  $("#restartAccept").onclick = () => {
    $("#restartConfirm").close();
    if ($("#dEnd").open) $("#dEnd").close();
    bridge.restart();
  };

  return { render, openTutorial, buildRecord, persistReview, openReview, requestRestart };
};
