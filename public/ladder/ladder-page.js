const status = document.querySelector("#status"), dataStatus = document.querySelector("#dataStatus");
const output = document.querySelector("#ladder"), overview = document.querySelector("#overview"), coachNote = document.querySelector("#coachNote");
const money = value => (value < 0 ? "−$" : "$") + Math.abs(value).toFixed(2);
const when = iso => new Date(iso).toLocaleString("zh-TW", {hour12:false, month:"numeric", day:"numeric", hour:"2-digit", minute:"2-digit"});
function el(tag, value, parent, className) { const node = document.createElement(tag); if (value !== undefined) node.textContent = value; if (className) node.className = className; parent?.append(node); return node; }
function downloadText(textValue, name) {
  const url = URL.createObjectURL(new Blob([textValue], {type:"application/json"}));
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function current() {
  const result = GoodTraderLadder.load(localStorage);
  if (result.error && !document.querySelector("#recovery")) {
    dataStatus.textContent = "天梯資料無法讀取：" + result.error + " 為避免遺失，沒有覆寫。可下載原始資料後清除。";
    const download = el("button", "下載無法讀取的原始資料"); download.id = "recovery";
    download.onclick = () => downloadText(result.raw || "", "good-trader-ladder-recovery.json");
    dataStatus.after(download);
  }
  return result;
}
function card(label, title, body, parent) {
  const article = el("article", undefined, parent);
  el("span", label, article); el("h3", title, article); if (body) el("p", body, article);
  return article;
}
function replayLink(group) {
  const url = new URL("/replay/", location.origin);
  url.searchParams.set("scenario", group.scenario); url.searchParams.set("risk", String(group.dailyLimit));
  return url.pathname + url.search;
}
function rungs(title, hint, rows, parent) {
  const box = el("div", undefined, parent, "board");
  el("h3", title, box); el("p", hint, box, "board-hint");
  if (!rows.length) { el("p", "資料不足：還沒有紀錄。", box, "board-empty"); return; }
  const list = el("ol", undefined, box, "rungs"); list.setAttribute("aria-label", title);
  for (const row of rows) {
    const item = el("li", undefined, list, "rung" + (row.rank === 1 ? " best" : ""));
    el("span", String(row.rank), item, "place").setAttribute("aria-label", "第 " + row.rank + " 名");
    const body = el("div", undefined, item);
    const net = el("strong", money(row.net), body, "net " + (row.net > 0 ? "gain" : row.net < 0 ? "loss" : ""));
    if (row.live) el("em", "進行中", net, "tag live");
    else if (row.rank === 1 && rows.length > 1) el("em", "個人最佳", net, "tag");
    el("p", (row.live ? "即時更新 " + when(row.savedAt) + " · 含未平倉" : when(row.savedAt)) + " · 第 " + row.attempt + " 次 · " + row.trades + " 筆（" + row.wins + " 勝 " + row.losses + " 負 " + row.breakeven + " 平）· 最大回撤 " + money(row.maxDrawdown) + (row.dailyLossHit ? " · 觸發日損" : ""), body, "meta");
  }
}
function adviceFor(group) {
  const first = group.first.find(entry => !entry.live), best = group.repeat.find(entry => !entry.live), latest = group.latestRepeat;
  if (group.live) return "「" + group.scenarioTitle + "」有一場正在進行，位置會即時更新。守住日損上限，爆倉就會移出天梯。";
  if (!first && !best) return group.blownUp ? "「" + group.scenarioTitle + "」上一場爆倉了。下一場先把停手條件寫進交易計畫。" : "";
  if (!best || !latest) return "「" + group.scenarioTitle + "」首次 " + money(first.net) + "。打開複盤找出一個決策，從那根 K 棒前重練一次。";
  if (latest.dailyLossHit) return "「" + group.scenarioTitle + "」最近一次重練觸發了日損。下一場先把停手條件寫進交易計畫。";
  if (first && best.net > first.net) return "「" + group.scenarioTitle + "」重練最佳比首次多 " + money(best.net - first.net) + "。把這次改善的做法寫進交易計畫，換一個情境驗證。";
  return "「" + group.scenarioTitle + "」重練還沒有超過首次。回到複盤，先只改一個決策。";
}
function render() {
  output.replaceChildren(); overview.replaceChildren();
  const {entries, error} = current();
  if (error) return;
  const live = GoodTraderLadder.loadLive(localStorage);
  const groups = GoodTraderLadder.board(entries, live);
  const blownUp = entries.filter(entry => entry.dailyLossHit).length;
  const latest = [...entries].sort((a, b) => Date.parse(b.savedAt) - Date.parse(a.savedAt))[0];
  card("已完成", entries.length + " 場手動練習", "教學與全 AI 示範不計入。", overview);
  card("進行中", live.length + " 場", "即時列入排名；觸發日損（爆倉）立即移出。", overview);
  card("爆倉移出", blownUp + " 場", "觸發本局日損上限的場次不列入排名。", overview);
  card("最近一場", latest ? money(latest.net) : "資料不足", latest ? latest.scenarioTitle + " · " + (latest.repeat ? "重練" : "首次") : "完成一場手動練習並結算後出現。", overview);
  if (!groups.length) {
    status.textContent = "還沒有紀錄。";
    coachNote.textContent = "完成第一場手動練習後，我會在這裡告訴你下一次最值得重練的地方。";
    return;
  }
  status.textContent = "共 " + entries.length + " 場已結算、" + live.length + " 場進行中的手動練習，分成 " + groups.length + " 個天梯" + (blownUp ? "；爆倉 " + blownUp + " 場已移出" : "") + "。";
  coachNote.textContent = adviceFor(groups[0]) || "完成一場手動練習後，我會在這裡告訴你下一次最值得重練的地方。";
  for (const group of groups) {
    const section = el("section", undefined, output, "ladder-group");
    el("p", (group.datasetSource === "synthetic" ? "合成行情" : "自帶行情") + " · " + group.instrument + " · 固定 1 口 · 日損 $" + group.dailyLimit + " · 單邊費用 $" + group.commissionPerSide, section, "eyebrow");
    el("h2", group.scenarioTitle, section);
    const summary = el("div", undefined, section, "cards");
    const first = group.first.find(entry => !entry.live), best = group.repeat.find(entry => !entry.live), last = group.latestRepeat;
    card("首次成績", first ? money(first.net) : "資料不足", first ? when(first.savedAt) : "", summary);
    card("重練最佳", best ? money(best.net) : "資料不足", group.repeat.filter(entry => !entry.live).length + " 場重練" + (group.live ? " · " + group.live + " 場進行中" : ""), summary);
    card("最近一次重練", last ? money(last.net) : "資料不足", last ? when(last.savedAt) : "", summary);
    if (group.blownUp) el("p", "爆倉 " + group.blownUp + " 場：觸發日損上限 $" + group.dailyLimit + "，已移出這個天梯。", section, "loss");
    const boards = el("div", undefined, section, "boards");
    rungs("首次練習", "看到結果前的判斷", group.first, boards);
    rungs("重練（已知結局）", "看熟練度有沒有進步", group.repeat, boards);
    const actions = el("div", undefined, section, "actions");
    if (group.datasetSource === "synthetic") { const link = el("a", "再練一次這個情境 ↗", actions, "primary"); link.href = replayLink(group); }
    const plan = el("a", "把發現寫進交易計畫 →", actions); plan.href = "/plan/";
    el("p", "行情指紋 " + group.datasetHash.slice(0, 12) + "…", section, "note");
  }
}
document.querySelector("#export").onclick = () => {
  const {entries, error} = current();
  if (error) return;
  downloadText(JSON.stringify(JSON.parse(GoodTraderLadder.serialize(entries)), null, 2), "good-trader-ladder.json");
};
document.querySelector("#import").onchange = async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  try {
    if (file.size > 2 * 1024 * 1024) throw Error("檔案超過 2 MB。");
    const incoming = GoodTraderLadder.parseStore(await file.text());
    const {entries, error} = current();
    if (error) return;
    const result = GoodTraderLadder.merge(entries, incoming);
    GoodTraderLadder.save(localStorage, result.entries);
    render();
// 即時：在另一個分頁練習時，天梯跟著更新。
window.addEventListener("storage", event => { if ([GoodTraderLadder.KEY, GoodTraderLadder.LIVE_KEY, null].includes(event.key)) render(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden) render(); });
    dataStatus.textContent = "已匯入 " + result.added + " 場；重複 " + result.duplicates + " 場" + (result.conflicts ? "；" + result.conflicts + " 場與既有紀錄衝突，保留既有紀錄" : "") + (result.dropped ? "；超過上限，移除最舊 " + result.dropped + " 場" : "") + "。";
  } catch (error) { dataStatus.textContent = "匯入失敗：" + error.message + " 既有天梯沒有變更。"; }
};
document.querySelector("#clear").onclick = () => {
  if (!confirm("清除後無法復原。建議先匯出天梯 JSON。確定清除？")) return;
  localStorage.removeItem(GoodTraderLadder.KEY);
  render();
// 即時：在另一個分頁練習時，天梯跟著更新。
window.addEventListener("storage", event => { if ([GoodTraderLadder.KEY, GoodTraderLadder.LIVE_KEY, null].includes(event.key)) render(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden) render(); });
  dataStatus.textContent = "已清除天梯。";
};
render();
// 即時：在另一個分頁練習時，天梯跟著更新。
window.addEventListener("storage", event => { if ([GoodTraderLadder.KEY, GoodTraderLadder.LIVE_KEY, null].includes(event.key)) render(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden) render(); });
