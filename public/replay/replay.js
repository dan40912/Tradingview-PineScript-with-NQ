const scenarios = {...GoodTraderScenarios};
const requestedScenario = new URLSearchParams(location.search).get("scenario");
let imported = null;
if (requestedScenario === "import") {
  try {
    imported = JSON.parse(sessionStorage.getItem("goodTrader.import"));
    if (!imported?.id || !Array.isArray(imported.bars) || imported.bars.length < 2) throw Error("missing data");
  } catch {
    location.replace("/data/");
    throw Error("請先匯入有效行情。");
  }
  scenarios.import = { title: imported.symbol + " 自帶行情", question: "核對資料品質與交易計畫後再進場。" };
  const option = document.createElement("option");
  option.value = "import"; option.textContent = "自帶行情";
  document.querySelector("#scenario").append(option);
  document.querySelector(".eyebrow").textContent = "使用者自帶行情 · 虛擬資金";
}
const instrument = imported?.symbol || "MNQ";
const exchangeTime = new Intl.DateTimeFormat("zh-TW",{timeZone:"America/New_York",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23",timeZoneName:"short"});
const marketTime = minute => exchangeTime.format(new Date(minute * 60000)) + " / " + new Date(minute * 60000).toISOString();

const scenarioId = Object.hasOwn(scenarios, requestedScenario) ? requestedScenario : "opening";
const scenario = scenarios[scenarioId];
const requestedMode = new URLSearchParams(location.search).get("mode");
const mode = ["teach","ai"].includes(requestedMode) ? requestedMode : "exam";
const aiMode = mode === "ai";
let aiPending = false;
let aiDecisions = [];
let sessionId = crypto.randomUUID();
let parentSessionId = null;
let aiAbandoned = false;
window.addEventListener("pagehide", () => { aiAbandoned = true; });
window.addEventListener("pageshow", event => { if (event.persisted) location.reload(); });
document.querySelector("#mode").value = mode;
document.querySelector("#mode").onchange = event => {
  const url=new URL(location.href);url.searchParams.set("mode",event.target.value);location.href=url.href;
};
for (const tab of document.querySelectorAll(".mode-tabs [data-mode]")) {
  tab.setAttribute("aria-pressed", String(tab.dataset.mode === mode));
  tab.onclick = () => { if (tab.dataset.mode === mode) return; const select=document.querySelector("#mode"); select.value=tab.dataset.mode; select.onchange({target:select}); };
}
const teaching = mode === "teach";
// 三種交易模式：手動交易（面板可操作）、教練示範與 AI 操盤（面板唯讀，由教練／AI 自己判斷下單）。
const watchOnly = teaching || aiMode;
const AI = GoodTraderAITraders;
const requestedAIStrategy = new URLSearchParams(location.search).get("ai");
const aiStrategy = Object.hasOwn(AI.STRATEGIES, requestedAIStrategy || "") ? requestedAIStrategy : "auto";
const aiEngine = new URLSearchParams(location.search).get("engine") === "external" ? "external" : "builtin";
const builtinAI = aiMode && aiEngine === "builtin";
// AI 交易團隊：交易員的風格（承擔多少風險換取利潤）＋分析方法；下單前和審查角色討論。
const DESK = GoodTraderAIDesk;
const requestedStyle = new URLSearchParams(location.search).get("style");
const aiStyle = Object.hasOwn(DESK.STYLES, requestedStyle || "") ? requestedStyle : "balanced";
for (const [id, key, value] of [["aiStyle","style",aiStyle],["aiStrategy","ai",aiStrategy],["aiEngine","engine",aiEngine]]) {
  const select = document.getElementById(id);
  select.value = value;
  select.closest("label").hidden = !aiMode || (id !== "aiEngine" && !builtinAI);
  select.onchange = () => { const url=new URL(location.href); url.searchParams.set(key, select.value); location.href=url.href; };
}
let coachChecks = null;
const PORTRAITS = {"策略教練":"master-policy","市場觀察員":"market-scan","風控主管":"risk-manager","執行審查員":"execution","停利停損教練":"tp-sl","部位管理員":"position-manager","你的交易台":"heartbeat-reporter"};
const ACTION_TEXT = {wait:"觀望", long:"做多", short:"做空"};
const signedMoney = value => (value < 0 ? "−$" : "$") + Math.abs(value).toFixed(2);
const playButton = document.querySelector("#play");
const legacyAvailable = GoodTraderLegacy.available(imported?.strategyContext);
const requestedLegacy = new URLSearchParams(location.search).get("coach");
const legacyKey = teaching && legacyAvailable[requestedLegacy] ? requestedLegacy : null;
const coachSelector = document.querySelector("#coachStrategy");
coachSelector.parentElement.hidden = !teaching;
for (const key of ["hf","i2","rr"]) coachSelector.querySelector('[value="'+key+'"]').disabled = !legacyAvailable[key];
coachSelector.value = legacyKey || "demo";
coachSelector.onchange = () => {const url=new URL(location.href);url.searchParams.set("coach",coachSelector.value);location.href=url.href;};
const strategyKey = "goodTrader.rule.v1";
const defaultRule = { version: 1, model: "consecutive-candles", name: "同方向 K 棒", count: 2, tp: 10, sl: 10, author:"Good Trader",source:"內建合成教學範本",license:"待持有人設定",revision:"1",instruments:["NQ","MNQ"] };
function validateRule(rule) {
  const result = GoodTraderStrategy.validate(rule);
  if (!result.instruments.includes(instrument)) throw Error("策略不適用目前商品。");
  return result;
}
let rule = { ...defaultRule };
try { const value = localStorage.getItem(strategyKey); if (value) rule = validateRule(JSON.parse(value)); } catch {}


document.querySelector("#scenarioTitle").textContent = scenario.title;
if (imported) document.querySelector("#instrumentInfo").textContent = "固定 1 口 " + instrument + "，TP／SL 10 點。日損上限 $" + (instrument === "NQ" ? 1000 : 100) + "。單邊手續費 $" + (instrument === "NQ" ? 2.25 : 0.75) + "。";
document.querySelector("#scenarioQuestion").textContent = scenario.question;
document.querySelector("#scenario").value = scenarioId;
document.querySelector("#scenario").onchange = event => {
  location.href = "/replay/?scenario=" + encodeURIComponent(event.target.value) + "&mode=" + mode;
};
const bars = imported ? imported.bars.map(bar => ({ m: bar.timestamp / 60000, o: bar.open, h: bar.high, l: bar.low, c: bar.close })) : GoodTraderSyntheticBars(scenarioId);
const defaultDailyLimit = instrument === "NQ" ? 1000 : 100;
const requestedRisk = Number(new URLSearchParams(location.search).get("risk"));
const dailyLimit = Number.isFinite(requestedRisk) && requestedRisk>=1 && requestedRisk<=10000 ? requestedRisk : defaultDailyLimit;
document.querySelector("#dailyRisk").value=dailyLimit;
document.querySelector("#applyRisk").onclick=()=>{
  const value=Number(document.querySelector("#dailyRisk").value);
  if (!Number.isFinite(value)||value<1||value>10000) {document.querySelector("#orderNotice").textContent="日損額度需為 1 至 10000 美元。";return;}
  const url=new URL(location.href);url.searchParams.set("risk",String(value));location.href=url.href;
};
// 練習天梯帳戶：玩家＋模式各一個帳戶，$50,000 起始，一場就是一個交易日，任何一天虧損 $3,000 爆倉。三種模式都計入。
var player = GoodTraderLadder.getPlayer(localStorage);
var lane = aiMode ? (builtinAI ? "ai-" + aiStyle : "ai-external") : teaching ? "teach" : "exam";
var ladderAccount = null;
if (player) { try { const result = GoodTraderLadder.currentAccount(localStorage, {player, lane}); if (!result.error) ladderAccount = result.state; } catch {} }
var sessionAccountId = ladderAccount?.account.id || null;
document.querySelector("#playerName").textContent = player || "未登記";
document.querySelector("#playerLane").textContent = player ? "· 本局帳戶 " + player + "-" + GoodTraderLadder.laneLabel(lane) : "";
const registerDialog = document.querySelector("#register");
function openRegister(change) {
  document.querySelector("#playerInput").value = player || "";
  document.querySelector("#registerError").textContent = "";
  document.querySelector("#registerCancel").hidden = !change;
  document.querySelector("#registerPlayer").textContent = change ? "換成這個名字" : "開始交易";
  if (!registerDialog.open) registerDialog.showModal();
}
document.querySelector("#registerForm").onsubmit = event => {
  event.preventDefault();
  const result = GoodTraderLadder.setPlayer(localStorage, document.querySelector("#playerInput").value);
  if (!result.ok) { document.querySelector("#registerError").textContent = result.reason; return; }
  registerDialog.close();
  if (result.player !== player) location.reload();
};
registerDialog.addEventListener("cancel", event => { if (!player) event.preventDefault(); });
document.querySelector("#registerCancel").onclick = () => registerDialog.close();
document.querySelector("#changePlayer").onclick = () => openRegister(true);
const sessionLossLimit = ladderAccount ? Math.min(dailyLimit, ladderAccount.todaySettledRoom) : dailyLimit;
const sim = ExamSim.create({ inst: instrument, maxLoss: sessionLossLimit, comm: { NQ: 2.25, MNQ: 0.75 } });
let cursor = 0;
let ended = false;
let started = false;
let decisionPoints = [];
let coachMessage = "等候兩根已完成 K 棒，觀察是否同方向收盤。";
sim.tick(bars[0].o, bars[0].m, true);
const legacyCoach = legacyKey ? GoodTraderLegacy.create({key:legacyKey,sim,bars,instrument,context:imported.strategyContext,dailyLimit,
  beforeEntry(legacyState) {decisionPoints.push({cursor,time:sim.S.t,state:JSON.parse(JSON.stringify(sim.S)),rule:{...rule},legacyState});}
}) : null;
if (legacyCoach) coachMessage = legacyCoach.message;
document.querySelector("#legacyAvailability").hidden = !teaching;
document.querySelector("#legacyAvailability").textContent = legacyKey ? "原型規則 · 背景由使用者提供，尚未驗證來源計算。" : "目前為同方向示範。原型高頻／穩健需前日價值區與同合約背景；高 RR 另需前日收盤與 ATR。資料不足的選項停用。";
function draw() {
  document.querySelector("#instrumentInfo").textContent = "固定 1 口 " + instrument + "，TP " + rule.tp + "／SL " + rule.sl + " 點。日損上限 $" + dailyLimit + "。";
  document.querySelector("#ruleSummary").textContent = rule.name + " · 連續 " + rule.count + " 根確認 · TP " + rule.tp + "／SL " + rule.sl + " 點";
  document.querySelector("#ruleSummary").closest("details").hidden = !!legacyCoach;
  if (legacyCoach) document.querySelector("#instrumentInfo").textContent = "原型教學—"+legacyCoach.rule.name+" · 固定 1 口 "+instrument+" · 日損上限 $"+dailyLimit+" · TP／SL 依原規則，進場前另檢查含費風險。";
  if (builtinAI) document.querySelector("#instrumentInfo").textContent = "固定 1 口 " + instrument + " · 日損 $" + dailyLimit + " · " + DESK.STYLES[aiStyle].name + "：信心門檻 " + DESK.STYLES[aiStyle].threshold + "、一天最多 " + DESK.STYLES[aiStyle].maxTrades + " 筆、虧 " + DESK.STYLES[aiStyle].maxLosses + " 筆就停 · 出場仍經 ai-exits-v1 驗證。";
  else if (aiMode) document.querySelector("#instrumentInfo").textContent = "AI 提出 TP／SL，程式驗證 · 固定 1 口 · SL ≤160 點、TP ≤320 點、TP／SL ≥0.35 · 日損 $"+dailyLimit+" · 最多兩筆，虧損後停止新增交易。"+(sim.S.pos.qty?" 持倉 TP "+sim.S.pos.tp+"／SL "+sim.S.pos.sl:"");
  for (const id of ["scenario","mode","applyRule","importRule"]) document.getElementById(id).disabled = aiPending;
  for (const id of ["coachStrategy","aiStyle","aiStrategy","aiEngine","dailyRisk","applyRisk"]) document.getElementById(id).disabled = started || ended || aiPending;
  document.querySelector("#ticket").hidden = watchOnly;
  document.querySelector("#workingOrders").textContent = sim.S.orders.length ? sim.S.orders.map(order => (order.side > 0 ? "買進 " : "賣出 ") + order.type + " @ " + order.price).join(" · ") : "目前沒有掛單。";
  document.querySelector("#cancelOrders").disabled = ended || !sim.S.orders.length;
  document.querySelector("#coach").hidden = !watchOnly;
  document.querySelector("#coach").textContent = coachMessage;
  drawPanel();
  const canvas = document.querySelector("#chart"), ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const visible = bars.slice(0, cursor);
  const table = document.querySelector("#visibleBars");
  table.replaceChildren();
  for (const [index, bar] of visible.slice(-10).entries()) {
    const row = document.createElement("tr");
    for (const value of [Math.max(0,cursor-10)+index+1,bar.o,bar.h,bar.l,bar.c]) {
      const cell = document.createElement("td");cell.textContent=String(value);row.append(cell);
    }
    table.append(row);
  }
  document.querySelector("#currentOpen").textContent = "第 " + (cursor+1) + " 根開盤 " + bars[cursor].o;

  const pos = sim.S.pos;
  const levels = pos.qty ? [pos.avg, pos.tp, pos.sl].filter(Number.isFinite) : [];
  const values = visible.flatMap(b => [b.h, b.l]).concat(bars[cursor].o, levels);
  const low = Math.min(...values) - 3, high = Math.max(...values) + 3;
  const y = price => canvas.height - 25 - (price - low) / (high - low) * (canvas.height - 50);
  const width = canvas.width / Math.max(65, cursor + 5);
  ctx.font = "14px system-ui";
  for (const [i, bar] of visible.entries()) {
    ctx.strokeStyle = ctx.fillStyle = bar.c >= bar.o ? "#297453" : "#bd4b3f";
    ctx.beginPath(); ctx.moveTo((i + 1) * width, y(bar.h)); ctx.lineTo((i + 1) * width, y(bar.l)); ctx.stroke();
    ctx.fillRect((i + 1) * width - 4, Math.min(y(bar.o), y(bar.c)), 8, Math.max(2, Math.abs(y(bar.c) - y(bar.o))));
  }
  drawMarks(ctx, canvas, y, width);
  ctx.fillStyle = "#182e45"; ctx.fillText("當根開盤 " + bars[cursor].o.toFixed(2), 15, 20);
  document.querySelector("#state").textContent = (imported ? marketTime(bars[cursor].m) + " · " : "") + "第 " + (cursor + 1) + " 根 · 部位 " + sim.S.pos.qty + " · 淨損益 $" + sim.dayPnl().toFixed(2) + (sim.S.locked ? " · 已觸及日損上限" : "");
  for (const id of ["advance", "buy", "sell", "flat", "finish"]) document.getElementById(id).disabled = !player || ended || aiPending || (sim.S.locked && id !== "finish") || (watchOnly && ["buy","sell","flat"].includes(id));
  document.querySelector("#play").disabled = !player || ended || (sim.S.locked && !playTimer);
  if (ended || sim.S.locked) setPlaying(false);
  updateLiveLadder();
}
document.querySelector("#advance").onclick = () => advanceStep();
function advanceStep() {
  if (aiPending || ended || aiAbandoned) return;
  started = true;
  for (const point of ExamSim.barPath(bars[cursor], 30).slice(1)) {sim.tick(point.p, bars[cursor].m + point.f * 0.999, false);legacyCoach?.sync();}
  legacyCoach?.close(cursor);
  if (cursor < bars.length - 1) { cursor++; sim.tick(bars[cursor].o, bars[cursor].m, true); } else finish();
  if (teaching && !ended) {
    if (legacyCoach) {legacyCoach.open(cursor);coachMessage=legacyCoach.message;}
    else coachStep();
  }
  if (aiMode && !ended) { if (builtinAI) builtinAIStep(); else requestAI(); }
  draw();
}
function placePracticeOrder(side, exits = null) {
  const notice = document.querySelector("#orderNotice");
  if (ended || sim.S.locked) {
    notice.textContent = "這一場已停止新增交易。";
    return;
  }
  if (sim.S.pos.qty || sim.S.orders.length) {
    notice.textContent = "每次最多持有 1 口，請先平倉並取消委託。";
    return;
  }
  const tp = aiMode ? exits?.tpPoints : rule.tp;
  const sl = aiMode ? exits?.slPoints : rule.sl;
  const remainingRisk = Math.max(0, dailyLimit + Math.min(0, sim.dayPnl()));
  if (aiMode) {
    const check=GoodTraderAIRisk.validate(exits,instrument,remainingRisk);
    if(!check.ok){notice.textContent=check.reason;return;}
    if(!builtinAI && (sim.S.closed.length>=2 || sim.S.closed.some(t=>t.pnl-t.comm<0))){notice.textContent="AI 已達兩筆上限或虧損停手條件。";return;}
  }
  const plannedRisk = sl * (instrument === "NQ" ? 20 : 2) + (instrument === "NQ" ? 2.25 : 0.75) * 2;
  if (plannedRisk > remainingRisk) {
    notice.textContent = "止損含手續費需要 $" + plannedRisk.toFixed(2) + "，剩餘日損額度 $" + remainingRisk.toFixed(2) + "，本次觀望。";
    return;
  }
  const type = teaching || aiMode ? "MKT" : document.querySelector("#orderType").value;
  const price = type === "MKT" ? null : Number(document.querySelector("#orderPrice").value);
  if (type !== "MKT" && (!Number.isFinite(price) || price <= 0 || Math.abs(price * 4 - Math.round(price * 4)) > 1e-8)) {
    notice.textContent = "委託價格必須為正數且符合 0.25 tick。";
    return;
  }
  decisionPoints.push({cursor,time:sim.S.t,state:JSON.parse(JSON.stringify(sim.S)),rule:{...rule}});
  started = true;
  const result = sim.place(side, type, 1, price, tp, sl);
  notice.textContent = result.ok ? (result.filled ? "已成交 1 口 " : "已掛出 1 口 ") + instrument + "，附帶 TP／SL。" : result.why;
  draw();
  return result;
}
for (const [id, side] of [["buy", 1], ["sell", -1]]) {
  document.getElementById(id).onclick = () => placePracticeOrder(side);
}
document.querySelector("#flat").onclick = () => { sim.flatten("手動平倉"); draw(); };
function finish() {
  if (ended) return;
  sim.flatten("練習結算"); sim.cancelAll(); ended = true;
  legacyCoach?.sync();
  document.querySelector("#review").hidden = false;
  document.querySelector("#summary").textContent = (aiMode ? "AI 操盤" + (builtinAI ? "（" + DESK.STYLES[aiStyle].name + " · " + AI.STRATEGIES[aiStrategy].name + "）" : "（外部模型）") + " · " : teaching ? "教練示範 · " : "手動交易 · ") + sim.S.closed.length + " 筆平倉 · 淨損益 $" + sim.dayPnl().toFixed(2) + " · 初始停損依本局策略設定";
  const stats = GoodTraderStats.summarize(sim.S.closed);
  document.querySelector("#statistics").textContent = stats.trades
    ? stats.wins + " 勝 / " + stats.losses + " 負 / " + stats.breakeven + " 打平 · 勝率 " + (stats.winRate * 100).toFixed(1) + "% · 扣費後每筆 $" + stats.avgNet.toFixed(2)
    : "資料不足：本局沒有平倉交易。";
  const assessment = document.querySelector("#assessment");
  assessment.replaceChildren();
  const fills = sim.S.fills;
  const hasTrades = fills.length > 0;
  const outcomes = [
    ["初始停損", hasTrades ? "符合：本局每次進場附帶策略指定的止損。" : "不適用：本局沒有成交。"],
    ["最大口數", hasTrades ? "符合：新增交易前限制為 1 口。" : "不適用：本局沒有成交。"],
    ["日損控管", sim.S.locked ? "已觸發：引擎平倉並停止新增交易。跳價可能使實際損失超過上限。" : "未觸發：本局未達每日虧損上限。"],
    ["策略確認", aiMode ? (builtinAI ? "AI 交易團隊：每根完整 5 分 K 收盤，" + DESK.STYLES[aiStyle].name + "交易員和審查角色逐一討論（分析方法「" + AI.STRATEGIES[aiStrategy].name + "」），紀錄見下方決策來源。" : "AI 示範：請對照本局模型決策紀錄。") : teaching ? "示範規則依本局策略確認根數與方向執行。" : "無法評估：本局尚未綁定可執行的個人策略。請在反思寫下當時的確認條件。"]
  ];
  for (const [label, outcome] of outcomes) {
    const item = document.createElement("li");
    item.textContent = label + " · " + outcome;
    assessment.append(item);
  }
  const aiReview = document.querySelector("#aiReview");
  aiReview.replaceChildren();
  for (const item of aiDecisions) {
    const entry = document.createElement("li");
    entry.textContent = "第 " + (item.cursor + 1) + " 根 · " + item.meta.provider + "／" + item.meta.model + " · " + item.decision.action + " · " + item.decision.reason;
    aiReview.append(entry);
  }
  addDecisionRetries();
  const list = document.querySelector("#trades"); list.replaceChildren();
  for (const trade of sim.S.closed) { const item = document.createElement("li"); item.textContent = "進場 " + trade.entry + " → 出場 " + trade.exit + " · " + trade.why + " · 淨損益 $" + (trade.pnl - trade.comm).toFixed(2); list.append(item); }
  draw();
  if (typeof recordLadder === "function" && ladderReady) recordLadder();
}
document.querySelector("#finish").onclick = finish;
document.querySelector("#save").onclick = () => {
  try { localStorage.setItem("goodTrader.reflection", document.querySelector("#reflection").value); document.querySelector("#saved").textContent = "已儲存在這個瀏覽器"; }
  catch { document.querySelector("#saved").textContent = "儲存失敗，請先複製反思內容"; }
};
draw();
const baseArchive = imported ? "goodTrader.importPractice." + imported.id : scenarioId === "opening" ? "goodTrader.practice.v1" : "goodTrader.practice.v1." + scenarioId;
const archive = baseArchive + (aiMode ? ".ai" + (builtinAI ? "." + aiStyle + (aiStrategy !== "auto" ? "." + aiStrategy : "") : "") : teaching ? ".teach" : "") + (legacyKey ? "."+legacyKey : "") + (dailyLimit!==defaultDailyLimit ? ".risk"+dailyLimit : "");
const attemptsKey = archive + ".attempt";
let attempt = 1;
try { attempt = Math.max(1, Number(localStorage.getItem(attemptsKey)) || 1); } catch {}
const attemptNotice = document.createElement("p");
attemptNotice.textContent = attempt > 1 ? "重練第 " + attempt + " 次 · 已看過情境結果" : "首次練習";
document.querySelector("#scenarioTitle").after(attemptNotice);
function persistPractice() {
  try {
    localStorage.setItem(archive, JSON.stringify({version:1,sessionId,parentSessionId,accountId:sessionAccountId,cursor,ended,rule,legacyKey,legacyState:legacyCoach?.state,started,aiDecisions,decisionPoints,state:sim.S,reflection:document.querySelector("#reflection").value}));
  } catch {
    document.querySelector("#saved").textContent = "無法保存進度，請先複製反思內容。";
  }
}
const initialState = JSON.parse(JSON.stringify(sim.S));
const initialRule = { ...rule };
let recoveryData = null;
try {
  let rawSaved = localStorage.getItem(archive);
  try {
    const owner = JSON.parse(rawSaved)?.accountId;
    const ownerState = typeof owner === "string" ? GoodTraderLadder.accountStatus(localStorage, owner) : null;
    if (ownerState && ownerState.account.player !== player) rawSaved = null;
  } catch {}
  recoveryData = rawSaved;
  const saved = JSON.parse(rawSaved);
  if (saved && (saved.version !== 1 || !Number.isInteger(saved.cursor) || saved.cursor < 0 || saved.cursor >= bars.length || saved.state?.inst !== instrument)) throw Error("續玩版本或游標不符。");

  if (saved?.version === 1 && Number.isInteger(saved.cursor) && saved.cursor >= 0 && saved.cursor < bars.length && saved.state?.inst === instrument) {
    const state = saved.state;
    if (legacyCoach && saved.started && !saved.legacyState) throw Error("教練續玩資料缺漏。");
    if (!state.pos || !Number.isInteger(state.pos.qty) || Math.abs(state.pos.qty) > 1 ||
        !["orders","fills","closed","events"].every(key => Array.isArray(state[key])) ||
        !["realized","commPaid","seq","peak","maxDD","last","t"].every(key => Number.isFinite(state[key])) ||
        !state.comm || !Number.isFinite(state.comm[instrument]) ||
        !Number.isFinite(state.pos.avg) || (state.pos.qty && ![state.pos.tp,state.pos.sl,state.pos.t].every(Number.isFinite)) ||
        !(state.maxLoss > 0 && state.maxLoss <= dailyLimit)) throw Error("帳本資料不完整。");
    if (saved.rule) rule = validateRule(saved.rule);
    started = saved.started ?? true;
    aiDecisions = Array.isArray(saved.aiDecisions) ? saved.aiDecisions : [];
    if (typeof saved.sessionId === "string" && /^[a-f0-9-]{36}$/i.test(saved.sessionId)) sessionId = saved.sessionId;
    parentSessionId = typeof saved.parentSessionId === "string" ? saved.parentSessionId : null;
    if (typeof saved.accountId === "string") sessionAccountId = saved.accountId;
    decisionPoints = Array.isArray(saved.decisionPoints) ? saved.decisionPoints : [];
    cursor = saved.cursor;
    Object.assign(sim.S, saved.state);
    if (legacyCoach && saved.legacyState) {legacyCoach.restore(saved.legacyState);coachMessage=legacyCoach.message;}
    ended = false;
    document.querySelector("#reflection").value = saved.reflection || "";
    if (saved.ended) finish();
    else draw();
  }
} catch {
  Object.assign(sim.S, initialState);
  legacyCoach?.reset();
  rule = initialRule; cursor = 0; ended = false; started = false; aiDecisions = [];
  draw();
  document.querySelector("#saved").textContent = "舊進度無法讀取，已開始新練習。可先匯出原始紀錄。";
  if (recoveryData) {
    const recover = document.createElement("button");
    recover.textContent = "下載無法恢復的原始紀錄";
    recover.onclick = () => {
      const url = URL.createObjectURL(new Blob([recoveryData],{type:"application/json"}));
      const link=document.createElement("a");link.href=url;link.download="good-trader-recovery.json";link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    document.querySelector("#state").after(recover);
  }
}
for (const id of ["advance","buy","sell","flat","finish","save"]) {
  document.getElementById(id).addEventListener("click", persistPractice);
}
document.querySelector("#reflection").addEventListener("input", persistPractice);
const restart = document.createElement("button");
restart.textContent = "重新練習";
restart.onclick = () => {
  if (!confirm("重新練習會重設本局進度。繼續？")) return;
  localStorage.setItem(attemptsKey, String(attempt + 1));
  localStorage.removeItem(archive);
  GoodTraderLadder.clearLive(localStorage, archive);
  location.reload();
};
document.querySelector("#review").append(restart);
const reviewCanvas = document.createElement("canvas");
reviewCanvas.width = 1000;
reviewCanvas.height = 280;
reviewCanvas.style.width = "100%";
reviewCanvas.setAttribute("aria-label", "結算後交易時點回看");
const reviewStatus = document.createElement("p");
reviewStatus.setAttribute("role", "status");
document.querySelector("#trades").after(reviewStatus, reviewCanvas);
function showReviewMinute(minute) {
  const found = bars.findIndex(bar => bar.m > minute);
  const index = Math.max(0, Math.min(cursor, found < 0 ? bars.length - 1 : found - 1));
  const context = reviewCanvas.getContext("2d");
  const visible = bars.slice(0, index + 1);
  const low = Math.min(...visible.map(bar => bar.l)) - 2;
  const high = Math.max(...visible.map(bar => bar.h)) + 2;
  const y = price => 255 - (price - low) / (high - low) * 230;
  context.clearRect(0, 0, 1000, 280);
  context.strokeStyle = "#297453";
  context.beginPath();
  visible.forEach((bar, i) => {
    const x = 20 + i * 15;
    if (i === 0) context.moveTo(x, y(bar.c));
    else context.lineTo(x, y(bar.c));
  });
  context.stroke();
  reviewStatus.textContent = "結算後回看 · 第 " + (index + 1) + " 根 · " + (imported ? marketTime(bars[index].m) + " · " : "") + "收盤 " + bars[index].c;
}
function addReviewLinks() {
  document.querySelectorAll("#trades li").forEach((item, index) => {
    const trade = sim.S.closed[index];
    for (const [label, minute] of [["回看進場", trade.tIn], ["回看出場", trade.tOut]]) {
      const button = document.createElement("button");
      button.textContent = label;
      button.onclick = () => showReviewMinute(minute);
      item.append(button);
    }
  });
  if (ended) showReviewMinute(bars[cursor].m);
}
document.querySelector("#finish").addEventListener("click", addReviewLinks);
document.querySelector("#advance").addEventListener("click", () => { if (ended) addReviewLinks(); });
if (ended) addReviewLinks();

function coachStep() {
  if (sim.S.locked) { coachMessage = "日損已觸發，停止新增部位。"; return; }
  if (sim.S.pos.qty) { coachMessage = "已有部位，依固定 TP／SL 等待出場。"; return; }
  if (cursor < rule.count) return;
  if (bars[cursor - 1].m - bars[cursor - 2].m !== 1 || bars[cursor].m - bars[cursor - 1].m !== 1) { coachMessage = "資料有缺棒，等待連續完成的 K 棒。"; return; }
  const completed = bars.slice(cursor - rule.count, cursor);
  if (completed.some((bar, index) => index > 0 && bar.m - completed[index - 1].m !== 1)) { coachMessage = "確認區段有缺棒，觀望。"; return; }
  const up = completed.every(bar => bar.c > bar.o);
  const down = completed.every(bar => bar.c < bar.o);
  coachChecks = [
    {label:"最近 " + rule.count + " 根已完成 K 棒連續", ok:true, detail:"沒有缺棒"},
    {label:"方向一致", ok:up || down, detail:completed.map(bar => bar.c > bar.o ? "紅" : bar.c < bar.o ? "黑" : "平").join("、")}
  ];
  if (!up && !down) { coachMessage = "兩根完成 K 棒方向不一致，觀望。"; return; }
  placePracticeOrder(up ? 1 : -1);
  coachMessage = sim.S.pos.qty
    ? "已完成 K 棒符合本局確認根數，在當根開盤模擬進場，使用本局 TP／SL。"
    : document.querySelector("#orderNotice").textContent;
}

document.querySelector("#planFromReview").onclick = event => {
  const reflection = document.querySelector("#reflection").value.trim();
  try {
    localStorage.setItem("goodTrader.planImprovement", JSON.stringify({ scenario: scenario.title, reflection }));
  } catch {
    event.preventDefault();
    document.querySelector("#saved").textContent = "無法帶入計畫，請先複製反思內容。";
  }
};

document.querySelector("#orderType").onchange = event => {
  document.querySelector("#priceLabel").hidden = event.target.value === "MKT";
};
document.querySelector("#cancelOrders").onclick = () => {
  if (ended) return;
  sim.cancelAll();
  document.querySelector("#orderNotice").textContent = "已取消全部委託。";
  draw();
  persistPractice();
};

document.querySelector("#exportRule").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(rule, null, 2)], {type:"application/json"}));
  const link = document.createElement("a"); link.href=url; link.download="good-trader-rule.json"; link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
let pendingRule = null;
document.querySelector("#importRule").onchange = async event => {
  const status = document.querySelector("#ruleStatus");
  const file = event.target.files[0];
  pendingRule = null;
  document.querySelector("#confirmRule").hidden = true;
  document.querySelector("#rulePreview").textContent = "";
  if (!file) return;
  if (started || ended || aiPending) { status.textContent = "本局已開始，請重新練習後再設定策略。"; return; }
  try {
    if (file.size > 10000) throw Error("策略檔案過大。");
    const nextRule = validateRule(JSON.parse(await file.text()));
    if (event.target.files[0] !== file) return;
    if (started || ended) throw Error("本局已開始，請重新練習後再設定策略。");
    pendingRule = nextRule;
    document.querySelector("#rulePreview").textContent = JSON.stringify(nextRule,null,2);
    document.querySelector("#confirmRule").hidden = false;
    status.textContent = "請核對預覽。來源與授權為檔案提供者自述，尚未驗證。確認後才套用。";
  } catch(error) { status.textContent = error.message; }
};
document.querySelector("#confirmRule").onclick = () => {
  if (!pendingRule || started || ended || aiPending) return;
  localStorage.setItem(strategyKey,JSON.stringify(pendingRule));
  rule = pendingRule; pendingRule = null;
  document.querySelector("#confirmRule").hidden = true;
  fillRuleEditor(); persistPractice(); draw();
  document.querySelector("#ruleStatus").textContent = "已套用匯入策略。";
};

function fillRuleEditor() {
  for (const key of ["author","source","license","revision"]) document.querySelector("#rule_"+key).value = rule[key] || "未提供";
  document.querySelector("#ruleCount").value = rule.count;
  document.querySelector("#ruleTp").value = rule.tp;
  document.querySelector("#ruleSl").value = rule.sl;
}
fillRuleEditor();
document.querySelector("#applyRule").onclick = () => {
  const status = document.querySelector("#ruleStatus");
  if (started || ended || aiPending) { status.textContent = "本局已開始，請重新練習後再設定策略。"; return; }
  try {
    const metadata = Object.fromEntries(["author","source","license","revision"].map(key=>[key,document.querySelector("#rule_"+key).value]));
    const nextRule = validateRule({ ...rule,...metadata, count:Number(document.querySelector("#ruleCount").value), tp:Number(document.querySelector("#ruleTp").value), sl:Number(document.querySelector("#ruleSl").value) });
    localStorage.setItem(strategyKey, JSON.stringify(nextRule));
    rule = nextRule;
    persistPractice(); draw();
    status.textContent = "已套用本局策略。";
  } catch(error) { status.textContent = error.message; }
};

const retryAI = document.querySelector("#retryAI");
retryAI.hidden = !aiMode;
retryAI.onclick = () => requestAI();
async function requestAI() {
  if (!aiMode || aiPending || aiAbandoned || ended || sim.S.locked || sim.S.pos.qty || sim.S.orders.length) return;
  if(sim.S.closed.length>=2 || sim.S.closed.some(t=>t.pnl-t.comm<0)){coachMessage="AI 已達兩筆上限或虧損停手條件，停止新增交易。";draw();return;}
  const completedFive = GoodTraderTimeframe.completedFiveMinuteBars(bars, cursor);
  if (cursor < 1 || bars[cursor].m % 5 !== 0 || bars[cursor - 1].m !== bars[cursor].m - 1 || completedFive.at(-1)?.m !== bars[cursor].m - 5) {
    coachMessage = "AI 每根完整 5 分 K 收盤判斷；尚未到判斷時點，或最新區段有缺棒。"; draw(); return;
  }
  if (completedFive.length < 2) { coachMessage = "等待至少兩根完整 5 分 K。"; draw(); return; }
  if (!document.querySelector("#aiConsent").checked) { coachMessage = "請先同意將快照送到模型服務。"; draw(); return; }
  if (aiDecisions.some(item => item.cursor === cursor && !item.retryable)) return;
  const at = cursor;
  const decisionId = crypto.randomUUID();
  const basePrice = bars[0].o;
  const snapshot = {
    instrument, price:bars[cursor].o-basePrice,
    intervalMinutes:5,
    completedBars:completedFive.slice(-30).map(bar=>({o:bar.o-basePrice,h:bar.h-basePrice,l:bar.l-basePrice,c:bar.c-basePrice})),
    remainingRisk:Math.max(0,dailyLimit+Math.min(0,sim.dayPnl())),
    stopPoints:rule.sl,confirmationBars:rule.count
  };
  aiPending = true; retryAI.disabled = true;
  coachMessage = "AI 判斷中，回放暫停…"; draw();
  try {
    const response = await fetch("/api/ai/decide",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({snapshot}),signal:AbortSignal.timeout(70000)});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || "AI 未完成判斷。");
    if (ended || aiAbandoned || at !== cursor) return;
    const decision = result.decision;
    if (!decision || !["wait","long","short"].includes(decision.action) || !Number.isInteger(decision.confidence) || decision.confidence < 0 || decision.confidence > 100 || typeof decision.reason !== "string") throw Error("AI 回應無效。");
    const entry={id:decisionId,sessionId,cursor:at,intervalMinutes:5,strategy:{...rule},decision,proposal:result.proposal,meta:result.meta,retryable:!!result.retryable};
    aiDecisions.push(entry);
    coachMessage = result.meta.provider + " · " + result.meta.model + " · " + decision.reason;
    if (!result.retryable && decision.action !== "wait") {
      const order=placePracticeOrder(decision.action === "long" ? 1 : -1,decision);
      entry.execution={placed:!!order?.ok,reason:document.querySelector("#orderNotice").textContent};
      coachMessage+=" · TP "+decision.tpPoints+"／SL "+decision.slPoints+" · "+entry.execution.reason;
    }
  } catch(error) {
    aiDecisions.push({id:decisionId,sessionId,cursor:at,intervalMinutes:5,strategy:{...rule},decision:{action:"wait",confidence:0,reason:"連線未完成。"},meta:{provider:"unavailable",model:"unavailable"},retryable:true});
    coachMessage = "AI 未完成，可在本根重試：" + error.message;
  } finally {
    aiPending = false; retryAI.disabled = false; draw(); persistPractice();
  }
}
document.querySelector("#aiConsentLabel").hidden = !aiMode || builtinAI;
retryAI.hidden = !aiMode || builtinAI;
if (aiMode) retryAI.textContent = "5 分 K 收盤判斷／重試";

const exportSession = document.createElement("button");
exportSession.textContent = "匯出本局紀錄";
async function buildSessionRecord() {
  const dataset = await GoodTraderContracts.dataset({
    id:imported?.id || "synthetic-"+scenarioId+"-v1",bars,instrument,
    source:imported ? {type:"user-file",license:"user-supplied-unverified"} : {type:"synthetic",generator:scenarioId,version:1},
    warnings:imported?.warnings || []
  });
  const record = {
    type:"good-trader-session",version:1,sessionId,parentSessionId,scenario:scenarioId,attempt,repeat:attempt > 1,
    instrument,simulation:{version:1,quantity:1,dailyLimit,commissionPerSide:sim.S.comm[instrument]},
    dataset,
    strategyContext:imported?.strategyContext || null,
    fills:sim.S.fills.map(fill=>({...fill,id:sessionId+":fill:"+fill.id,sessionId})),
    events:sim.S.events,
    source:imported ? {type:"user-file",datasetId:imported.id} : {type:"synthetic",version:1},
    mode,rule,cursor,ended,aiDecisions,
    legacyStrategy:legacyKey ? {key:legacyKey,sourceCommit:"44d55182a5d2500c0bd758c0ba0b010a1e58f6f3",rule:legacyCoach.rule,state:legacyCoach.state} : null,
    closed:sim.S.closed,statistics:GoodTraderStats.summarize(sim.S.closed),reflection:document.querySelector("#reflection").value,
    scenarioTitle:scenario.title,maxDrawdown:sim.S.maxDD,dailyLossHit:!!sim.S.locked,accountId:sessionAccountId,player,lane
  };
  return record;
}
exportSession.onclick = async () => {
  exportSession.disabled = true;
  try {
  const record = await buildSessionRecord();
  const url=URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:"application/json"}));
  const link=document.createElement("a"); link.href=url;link.download="good-trader-session.json";link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
  } catch {
    document.querySelector("#saved").textContent = "紀錄匯出失敗，請重試。";
  } finally { exportSession.disabled = false; }
};
document.querySelector("#review").append(exportSession);
const compareLink=document.createElement("a");compareLink.href="/results/";compareLink.textContent="匯入紀錄比較各模式 →";
document.querySelector("#review").append(compareLink);
const ladderLink=document.createElement("a");ladderLink.href="/ladder/";ladderLink.textContent="看我的練習天梯 →";
document.querySelector("#review").append(ladderLink);
var ladderRecorded=false;
async function recordLadder() {
  if (ladderRecorded || !ended) return;
  ladderRecorded=true;
  const status=document.querySelector("#ladderStatus");
  if (!sessionAccountId) { status.textContent="練習天梯：尚未登記名字，本局不計入。"; return; }
  try {
    GoodTraderLadder.clearLive(localStorage,archive);
    document.querySelector("#ladderLive").textContent="";
    const result=GoodTraderLadder.record(localStorage,await buildSessionRecord());
    if (!result.saved) { status.textContent="練習天梯："+result.reason; return; }
    if (result.blownUp) { status.textContent=blownText; status.className="loss"; return; }
    const place=result.placement;
    status.textContent=accountLine(result.account)+"。已記入練習天梯："+(place.board==="first"?"首次練習":"重練（已知結局）")+"第 "+place.rank+" 名，共 "+place.total+" 場"+(place.personalBest&&place.total>1?" · 個人最佳":"")+"。只存在這個瀏覽器。";
  } catch {
    ladderRecorded=false;
    status.textContent="練習天梯：無法寫入這個瀏覽器，請匯出本局紀錄保存。";
  }
}
var ladderDatasetHash=null;
function liveSessionRecord() {
  return {type:"good-trader-session",version:1,ended:false,mode,sessionId,parentSessionId,scenario:scenarioId,scenarioTitle:scenario.title,attempt,repeat:attempt>1,
    instrument,dataset:{hash:ladderDatasetHash,source:{type:imported?"user-file":"synthetic"}},
    simulation:{version:1,quantity:1,dailyLimit,commissionPerSide:sim.S.comm[instrument]},
    closed:sim.S.closed,maxDrawdown:sim.S.maxDD,dailyLossHit:!!sim.S.locked,equity:sim.dayPnl(),accountId:sessionAccountId,player,lane};
}
// 即時天梯：每次畫面更新時，把進行中的手動練習（含未平倉損益）寫入天梯；爆倉立即移出。
const money = value => (value < 0 ? "−$" : "$") + Math.abs(value).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
const blownText = "帳戶已爆倉：這一天（本場）虧損達 $"+GoodTraderLadder.MAX_DAILY_LOSS.toLocaleString("en-US")+"，這個帳戶已從天梯移除，不能再交易。下一場會開新帳戶（$"+GoodTraderLadder.STARTING_BALANCE.toLocaleString("en-US")+"）。";
function accountLine(state) {
  return state.label+" · 帳戶 "+money(state.equity)+" · 累計盈利 "+money(state.profit)+" · 第 "+Math.max(1,state.tradingDays+(started||ended?0:1))+" 天 · 本場 "+money(state.todayPnl)+" · 本場再虧 "+money(state.todayRoom)+" 就爆倉";
}
// 即時天梯：每次畫面更新時，把進行中的手動練習（含未平倉損益）寫入天梯；當天虧損達上限立即爆倉。
function updateLiveLadder() {
  if (!ladderReady || ended || !sessionAccountId) return;
  const status=document.querySelector("#ladderLive");
  try {
    if (!started) {
      GoodTraderLadder.clearLive(localStorage,archive);
      const state=GoodTraderLadder.accountStatus(localStorage,sessionAccountId);
      if (state?.blown) { status.textContent=blownText; status.className="loss"; setTimeout(finish); return; }
      status.className="";
      status.textContent=state ? accountLine(state)+"。開始交易後即時顯示天梯位置。" : "";
      return;
    }
    if (!ladderDatasetHash) return;
    const result=GoodTraderLadder.setLive(localStorage,archive,liveSessionRecord());
    if (result.blownUp) { status.textContent=blownText; status.className="loss"; setTimeout(finish); return; }
    if (!result.live) { status.textContent="練習天梯："+(result.reason||"暫時無法更新。"); return; }
    const place=result.placement;
    status.className="";
    status.textContent=accountLine(result.account)+(place ? " · "+(place.board==="first"?"首次練習":"重練（已知結局）")+"暫列第 "+place.rank+" 名，共 "+place.total+" 場" : "");
  } catch { status.textContent="練習天梯：無法寫入這個瀏覽器。"; }
}
var ladderReady=true;
if (sessionAccountId) GoodTraderContracts.dataset({
  id:imported?.id || "synthetic-"+scenarioId+"-v1",bars,instrument,
  source:imported ? {type:"user-file",license:"user-supplied-unverified"} : {type:"synthetic",generator:scenarioId,version:1},
  warnings:imported?.warnings || []
}).then(dataset=>{ladderDatasetHash=dataset.hash;updateLiveLadder();}).catch(()=>{});
if (ended) recordLadder();
else updateLiveLadder();

function addDecisionRetries() {
  const list = document.querySelector("#decisionRetries");
  list.replaceChildren();
  for (const [index, point] of decisionPoints.entries()) {
    const button = document.createElement("button");
    button.textContent = "從第 " + (point.cursor + 1) + " 根進場前重練";
    button.onclick = () => {
      if (!confirm("這會建立已看過結果的重練，恢復此決策前的帳本。繼續？")) return;
      const next = {
        version:1,sessionId:crypto.randomUUID(),parentSessionId:sessionId,accountId:sessionAccountId,cursor:point.cursor,ended:false,rule:point.rule,started:true,
        aiDecisions:aiDecisions.filter(item=>item.cursor < point.cursor),
        decisionPoints:decisionPoints.slice(0,index),
        state:point.state,legacyKey,legacyState:point.legacyState,reflection:document.querySelector("#reflection").value
      };
      try {
        localStorage.setItem(archive,JSON.stringify(next));
        localStorage.setItem(attemptsKey,String(attempt+1));
        location.reload();
      } catch {
        document.querySelector("#saved").textContent = "無法保存重練進度，請先匯出本局紀錄。";
      }
    };
    list.append(button);
  }
}


// ── 交易台：右側面板、圖上標記、自動播放、內建 AI 操盤 ──
var playTimer = null;
function pilotInfo() {
  if (aiMode && builtinAI) {
    const style = DESK.STYLES[aiStyle];
    return {role:"交易員 · " + style.tagline, name:"AI 交易團隊 · " + style.name, team:true,
      summary:style.summary + "分析方法：" + AI.STRATEGIES[aiStrategy].name + "。（2024–2026 NQ 歷史回測三種風格都沒有統計上穩定的獲利，是示範不是賺錢工具。）"};
  }
  if (aiMode) return {role:"策略教練", name:"AI 操盤 · 外部模型", summary:"每根完整 5 分 K 收盤，把去日期的相對價格快照送到你設定的模型服務，由程式驗證 TP／SL 後下單。"};
  if (teaching) return legacyCoach
    ? {role:"部位管理員", name:"教練示範 · " + legacyCoach.rule.name, summary:"原型規則教練依背景資料判斷，你只觀察它怎麼進出場。"}
    : {role:"停利停損教練", name:"教練示範 · " + rule.name, summary:"連續 " + rule.count + " 根同方向收盤就在下一根開盤進場，TP " + rule.tp + "／SL " + rule.sl + " 點。"};
  return {role:"你的交易台", name:"手動交易", summary:"自己判斷、自己下單：每次 1 口，進場自動附帶 TP " + rule.tp + "／SL " + rule.sl + " 點。"};
}
function drawPanel() {
  const panel = document.querySelector("#panel");
  panel.inert = watchOnly;
  panel.classList.toggle("locked", watchOnly);
  panel.classList.toggle("ai", aiMode);
  const lock = document.querySelector("#panelLock");
  lock.hidden = !watchOnly;
  lock.textContent = aiMode ? (ended ? "AI 已結束這一場 · 面板僅供觀看" : (builtinAI ? "AI 交易團隊操盤中 · 面板僅供觀看，由交易員和團隊討論後決定" : "AI 操盤中 · 面板僅供觀看，交易全部由 AI 自己決定")) : "教練示範中 · 面板僅供觀看，交易由教練依規則執行";
  const info = pilotInfo();
  const img = document.querySelector("#pilotImg");
  const src = "/assets/agents/" + (PORTRAITS[info.role] || "heartbeat-reporter") + "-agent.png";
  if (img.getAttribute("src") !== src) img.setAttribute("src", src);
  img.hidden = !!info.team;
  document.querySelector("#pilotBadge").hidden = !info.team;
  drawTeam();
  document.querySelector("#pilotRole").textContent = info.role;
  document.querySelector("#pilotName").textContent = info.name;
  document.querySelector("#pilotSummary").textContent = info.summary;
  const checks = aiMode && !builtinAI ? aiDecisions.at(-1)?.decision?.checks : teaching ? coachChecks : null;
  const list = document.querySelector("#aiChecks");
  list.hidden = !watchOnly || builtinAI;
  list.replaceChildren();
  if (watchOnly && !builtinAI && !checks?.length) {
    const item = document.createElement("li"); item.className = "pending";
    item.textContent = aiMode ? "等待第一根完整 5 分 K 收盤後開始逐項檢查。" : "等待已完成 K 棒，逐項檢查進場條件。";
    list.append(item);
  }
  for (const check of checks || []) {
    const item = document.createElement("li");
    item.className = check.ok ? "ok" : "no";
    const label = document.createElement("span"); label.textContent = (check.ok ? "✓ " : "✗ ") + check.label;
    const detail = document.createElement("small"); detail.textContent = check.detail || "";
    item.append(label, detail); list.append(item);
  }
  const pos = sim.S.pos, unrealized = sim.dayPnl() - (sim.S.realized - sim.S.commPaid);
  const rows = [
    ["部位", pos.qty ? (pos.qty > 0 ? "多 " : "空 ") + Math.abs(pos.qty) + " 口 " + instrument : "空手"],
    ["均價", pos.qty ? pos.avg.toFixed(2) : "—"],
    ["止盈／止損", pos.qty ? (pos.tp ?? "—") + "／" + (pos.sl ?? "—") : "—"],
    ["未實現", pos.qty ? signedMoney(unrealized) : "—"],
    ["本場淨損益", signedMoney(sim.dayPnl())],
    ["已平倉", sim.S.closed.length + " 筆"]
  ];
  const card = document.querySelector("#position");
  card.replaceChildren();
  card.classList.toggle("long", pos.qty > 0); card.classList.toggle("short", pos.qty < 0);
  for (const [term, value] of rows) {
    const wrap = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = term; dd.textContent = value;
    if (term === "未實現" || term === "本場淨損益") dd.className = value.startsWith("−") ? "loss" : value === "—" || value === "$0.00" ? "" : "gain";
    wrap.append(dt, dd); card.append(wrap);
  }
  const log = document.querySelector("#deskLog");
  const items = sim.S.events.map(event => ({t:event.t, kind:"event " + (event.kind || ""), text:event.text}));
  for (const entry of aiDecisions) {
    const decision = entry.decision;
    items.push({t:bars[entry.cursor]?.m ?? 0, order:-1, kind:"decision " + decision.action, text:"第 " + (entry.cursor + 1) + " 根 · " + (ACTION_TEXT[decision.action] || decision.action) + " · 信心 " + decision.confidence + " · " + decision.reason + (entry.execution && !entry.execution.placed ? "（未下單：" + entry.execution.reason + "）" : "")});
  }
  items.sort((a, b) => (b.t - a.t) || ((b.order || 0) - (a.order || 0)));
  log.replaceChildren();
  if (!items.length) { const item = document.createElement("li"); item.textContent = watchOnly ? "還沒有動作。按「自動播放」或「下一根 K 棒」開始。" : "還沒有動作。"; log.append(item); }
  for (const entry of items.slice(0, 14)) { const item = document.createElement("li"); item.className = entry.kind; item.textContent = entry.text; log.append(item); }
}
function drawMarks(ctx, canvas, y, width) {
  const indexAt = minute => { let found = 0; for (let i = 0; i <= cursor; i++) if (bars[i].m <= minute) found = i; return found; };
  const pos = sim.S.pos;
  ctx.save();
  ctx.setLineDash([6, 5]); ctx.lineWidth = 1.5; ctx.font = "13px system-ui";
  if (pos.qty) for (const [price, color, label] of [[pos.avg,"#182e45","均價"],[pos.tp,"#297453","止盈"],[pos.sl,"#bd4b3f","止損"]]) {
    if (!Number.isFinite(price)) continue;
    ctx.strokeStyle = ctx.fillStyle = color;
    ctx.beginPath(); ctx.moveTo(0, y(price)); ctx.lineTo(canvas.width, y(price)); ctx.stroke();
    ctx.fillText(label + " " + price.toFixed(2), canvas.width - 130, y(price) - 5);
  }
  ctx.setLineDash([]);
  for (const fill of sim.S.fills) {
    const x = (indexAt(fill.t) + 1) * width, py = y(fill.price), up = fill.side > 0;
    ctx.fillStyle = up ? "#1f6b4a" : "#a83a2f";
    ctx.beginPath();
    if (up) { ctx.moveTo(x, py + 4); ctx.lineTo(x - 7, py + 15); ctx.lineTo(x + 7, py + 15); }
    else { ctx.moveTo(x, py - 4); ctx.lineTo(x - 7, py - 15); ctx.lineTo(x + 7, py - 15); }
    ctx.closePath(); ctx.fill();
  }
  ctx.restore();
}
function setPlaying(on) {
  if (on && (ended || sim.S.locked)) on = false;
  if (playTimer) clearInterval(playTimer);
  playTimer = on ? setInterval(() => {
    if (aiPending) return;
    if (ended || sim.S.locked || document.querySelector("#advance").disabled) { setPlaying(false); return; }
    document.querySelector("#advance").click();
  }, Number(document.querySelector("#speed").value) || 900) : null;
  playButton.textContent = on ? "❚❚ 暫停" : "▶ 自動播放";
  playButton.setAttribute("aria-pressed", String(!!on));
}
playButton.onclick = () => setPlaying(!playTimer);
document.querySelector("#speed").onchange = () => { if (playTimer) setPlaying(true); };
window.addEventListener("pagehide", () => setPlaying(false));
// AI 交易團隊：每根完整 5 分 K 收盤，交易員和審查角色只用游標之前已完成的 1 分 K 討論，任何角色否決就不下單。
function drawTeam() {
  const team = document.querySelector("#team"), talk = document.querySelector("#aiTalk");
  team.hidden = talk.hidden = document.querySelector("#talkTitle").hidden = !builtinAI;
  if (!builtinAI) return;
  if (!team.childElementCount) for (const [key, member] of Object.entries(DESK.TEAM)) {
    if (!member.asset) continue;
    const item = document.createElement("li"); item.dataset.who = key;
    const img = document.createElement("img"); img.src = "/assets/agents/" + member.asset + "-agent.png"; img.alt = "";
    const name = document.createElement("span"); name.textContent = member.name;
    item.append(img, name); team.append(item);
  }
  const last = aiDecisions.at(-1)?.decision;
  const spoke = new Set((last?.discussion || []).map(item => item.who));
  for (const item of team.children) item.classList.toggle("spoke", spoke.has(item.dataset.who));
  talk.replaceChildren();
  if (!last?.discussion) {
    const item = document.createElement("li"); item.className = "pending";
    item.textContent = "團隊在每根完整 5 分 K 收盤時討論。先觀察盤勢。";
    talk.append(item); return;
  }
  const head = document.createElement("li"); head.className = "when";
  head.textContent = "第 " + (aiDecisions.at(-1).cursor + 1) + " 根收盤後的討論";
  talk.append(head);
  for (const line of last.discussion) {
    const item = document.createElement("li"); item.className = "say " + line.verdict + (line.who === "trader" ? " trader" : "");
    const member = DESK.TEAM[line.who];
    if (member?.asset) { const img = document.createElement("img"); img.src = "/assets/agents/" + member.asset + "-agent.png"; img.alt = ""; item.append(img); }
    else { const badge = document.createElement("span"); badge.className = "talk-badge"; badge.textContent = "交易員"; badge.setAttribute("aria-hidden", "true"); item.append(badge); }
    const body = document.createElement("div");
    const who = document.createElement("b"); who.textContent = line.role + ({ok:" · 同意", veto:" · 否決", wait:" · 觀望", go:" · 下單"}[line.verdict] || "");
    const text = document.createElement("p"); text.textContent = line.text;
    body.append(who, text); item.append(body); talk.append(item);
  }
}
function builtinAIStep() {
  if (!builtinAI || ended || sim.S.locked) return;
  if (sim.S.pos.qty || sim.S.orders.length) { coachMessage = "交易員持有部位中，依團隊設定的止盈止損等待出場。"; return; }
  if (cursor < 1 || bars[cursor].m % 5 !== 0) { coachMessage = "團隊觀察中：等待 5 分 K 收盤（再 " + (5 - bars[cursor].m % 5) + " 根）。"; return; }
  if (aiDecisions.some(item => item.cursor === cursor)) return;
  const remainingRisk = Math.max(0, dailyLimit + Math.min(0, sim.dayPnl()));
  const decision = DESK.deliberate({style:aiStyle, strategy:aiStrategy, bars:bars.slice(0, cursor), instrument, remainingRisk, closed:sim.S.closed});
  const entry = {id:crypto.randomUUID(), sessionId, cursor, intervalMinutes:5, strategy:{key:aiStrategy, name:AI.STRATEGIES[aiStrategy].name, style:aiStyle, styleName:DESK.STYLES[aiStyle].name}, decision,
    meta:{provider:"good-trader-builtin", model:DESK.VERSION + "/" + aiStyle + "/" + (decision.decision?.strategy || aiStrategy), effort:"rules", promptVersion:DESK.VERSION + "+" + AI.VERSION}, retryable:false};
  aiDecisions.push(entry);
  coachMessage = ACTION_TEXT[decision.action] + "（信心 " + decision.confidence + "）：" + decision.reason;
  if (decision.action !== "wait") {
    const order = placePracticeOrder(decision.action === "long" ? 1 : -1, decision);
    entry.execution = {placed:!!order?.ok, reason:document.querySelector("#orderNotice").textContent};
    if (!order?.ok) coachMessage += " 未下單：" + entry.execution.reason;
  }
}
if (builtinAI && aiDecisions.length && !ended) { const last = aiDecisions.at(-1).decision; coachMessage = ACTION_TEXT[last.action] + "（信心 " + last.confidence + "）：" + last.reason; }
draw();
if (!player) openRegister(false);
