const status = document.querySelector("#status"), output = document.querySelector("#ladder");
const money = value => (value < 0 ? "−$" : "$") + Math.abs(value).toFixed(2);
const when = iso => new Date(iso).toLocaleString("zh-TW", {hour12:false});
function el(tag, value, parent) { const node = document.createElement(tag); if (value !== undefined) node.textContent = value; parent?.append(node); return node; }

function current() {
  const result = GoodTraderLadder.load(localStorage);
  if (result.error) {
    status.textContent = "天梯資料無法讀取：" + result.error + " 為避免遺失，沒有覆寫。可下載原始資料後清除。";
    const download = el("button", "下載無法讀取的原始資料", null);
    download.onclick = () => downloadText(result.raw || "", "good-trader-ladder-recovery.json");
    status.after(download);
  }
  return result;
}
function downloadText(textValue, name) {
  const url = URL.createObjectURL(new Blob([textValue], {type:"application/json"}));
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function table(caption, rows, parent) {
  if (!rows.length) { el("p", caption + "：資料不足，還沒有紀錄。", parent); return; }
  const wrapper = el("div", undefined, parent); wrapper.style.overflow = "auto";
  const t = el("table", undefined, wrapper); t.style.width = "100%"; t.style.minWidth = "720px";
  el("caption", caption, t);
  const head = el("tr", undefined, el("thead", undefined, t));
  for (const title of ["名次", "完成時間", "淨損益", "筆數（勝／負／平）", "最大回撤", "日損", "第幾次"]) { const th = el("th", title, head); th.scope = "col"; th.style.padding = "8px"; th.style.whiteSpace = "nowrap"; }
  const body = el("tbody", undefined, t);
  for (const row of rows) {
    const tr = el("tr", undefined, body);
    const th = el("th", (row.rank === 1 ? "🏆 " : "") + row.rank, tr); th.scope = "row";
    for (const value of [when(row.savedAt), money(row.net), row.trades + "（" + row.wins + "／" + row.losses + "／" + row.breakeven + "）", money(row.maxDrawdown), row.dailyLossHit ? "已觸發" : "未觸發", "第 " + row.attempt + " 次"]) el("td", value, tr).style.padding = "8px";
  }
}

function render() {
  output.replaceChildren();
  const {entries, error} = current();
  if (error) return;
  const groups = GoodTraderLadder.board(entries);
  if (!groups.length) { status.textContent = "還沒有紀錄。完成一場手動練習並結算後，會自動出現在這裡。"; return; }
  status.textContent = "共 " + entries.length + " 場手動練習，分成 " + groups.length + " 個天梯。";
  for (const group of groups) {
    const section = el("section", undefined, output);
    el("h2", group.scenarioTitle + (group.datasetSource === "synthetic" ? "（合成行情）" : "（自帶行情）"), section);
    el("p", group.instrument + " · 固定 1 口 · 日損 $" + group.dailyLimit + " · 單邊費用 $" + group.commissionPerSide + " · 行情指紋 " + group.datasetHash.slice(0, 12) + "…", section);
    const first = group.first[0], best = group.repeat[0], latest = group.latestRepeat;
    el("p", "首次成績：" + (first ? money(first.net) : "資料不足") + " · 重練最佳：" + (best ? money(best.net) : "資料不足") + " · 最近一次重練：" + (latest ? money(latest.net) : "資料不足") + " · 重練 " + group.repeat.length + " 場", section);
    table("首次練習榜（看到結果前，最能代表實力）", group.first, section);
    table("重練榜（已知結局，用來看熟練度進步）", group.repeat, section);
    if (group.datasetSource === "synthetic") {
      const link = el("a", "再練一次這個情境 →", section);
      const url = new URL("/replay/", location.origin); url.searchParams.set("scenario", group.scenario); url.searchParams.set("risk", String(group.dailyLimit));
      link.href = url.pathname + url.search;
    }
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
    status.textContent = "已匯入 " + result.added + " 場；重複 " + result.duplicates + " 場" + (result.conflicts ? "；" + result.conflicts + " 場與既有紀錄衝突，保留既有紀錄" : "") + (result.dropped ? "；超過上限，移除最舊 " + result.dropped + " 場" : "") + "。";
  } catch (error) { status.textContent = "匯入失敗：" + error.message + " 既有天梯沒有變更。"; }
};
document.querySelector("#clear").onclick = () => {
  if (!confirm("清除後無法復原。建議先匯出天梯 JSON。確定清除？")) return;
  localStorage.removeItem(GoodTraderLadder.KEY);
  render();
  status.textContent = "已清除天梯。";
};
render();
