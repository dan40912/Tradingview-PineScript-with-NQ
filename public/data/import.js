import { parseMarketCSV } from "./market-csv.js";
import { validateStrategyContext, strategyAvailability } from "./strategy-context.js";
let revision = 0;
let selectedData = null;
let selectedText = "";
document.querySelector("#file").addEventListener("change", async event => {
  const current = ++revision;
  selectedData = null;
  selectedText = "";
  document.querySelector("#strategyContext").value = "";
  document.querySelector("#contextStatus").textContent = "";
  document.querySelector("#mapping").hidden = true;
  document.querySelector("#preview").hidden = true;
  const file = event.target.files[0];
  if (!file) return;
  const status = document.querySelector("#status");
  if (file.size > 20 * 1024 * 1024) { status.textContent = "請選擇 20 MB 以下的 CSV。"; return; }
  status.textContent = "正在解析本機檔案…";
  try {
    const text = await file.text();
    if (current !== revision) return;
    selectedText = text;
    showMapping(text);
    previewData(parseMarketCSV(text, getMapping()));
  } catch (error) {
    if (current === revision) status.textContent = error.message;
  }
});
function previewData(data) {
    const status = document.querySelector("#status");
    document.querySelector("#details").textContent = data.symbol + " · " + data.bars.length + " 根 · " + new Date(data.bars[0].timestamp).toISOString() + " 至 " + new Date(data.bars.at(-1).timestamp).toISOString();
    const warnings = document.querySelector("#warnings"); warnings.replaceChildren();
    for (const warning of data.warnings) {
      const item = document.createElement("li"); item.textContent = warning; warnings.append(item);
    }
    const rows = document.querySelector("#rows"); rows.replaceChildren();
    for (const bar of data.bars.slice(0, 8)) {
      const row = document.createElement("tr");
      for (const value of [new Date(bar.timestamp).toISOString(), bar.open, bar.high, bar.low, bar.close]) {
        const cell = document.createElement("td"); cell.textContent = String(value); row.append(cell);
      }
      rows.append(row);
    }
    selectedData = data;
    status.textContent = "資料格式已通過檢查，請核對預覽。";
    document.querySelector("#preview").hidden = false;
}

document.querySelector("#useData").onclick = async () => {
  if (!selectedData) return;
  const data = selectedData;
  const current = revision;
  try {
    const metadataFile=document.querySelector("#strategyContext").files[0];
    if (metadataFile?.size>10000) throw Error("教學背景檔案過大。");
    const context=metadataFile?validateStrategyContext(JSON.parse(await metadataFile.text()),data.bars):null;
    if (document.querySelector("#strategyContext").files[0]!==metadataFile) return;
    const enriched={...data,strategyContext:context};
    const content = JSON.stringify(enriched);
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
    if (current !== revision || selectedData !== data) return;
    const id = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("goodTrader.import", JSON.stringify({ ...enriched, id }));
    location.href = "/replay/?scenario=import";
  } catch (error) {
    document.querySelector("#status").textContent = error.message || "無法保存本機資料。";
  }
};

document.querySelector("#strategyContext").onchange = async event => {
  const file=event.target.files[0], data=selectedData;
  const status=document.querySelector("#contextStatus");
  status.textContent="";
  if (!file) return;
  try {
    if (!data) throw Error("請先完成 CSV 預覽。");
    if (file.size>10000) throw Error("背景檔案過大。");
    const context=validateStrategyContext(JSON.parse(await file.text()),data.bars);
    if (event.target.files[0]!==file || selectedData!==data) return;
    const available=strategyAvailability(context);
    status.textContent="格式通過；使用者自述，未驗證授權或計算。資料條件：穩健／高頻 "+(available.i2?"具備":"不足")+"，高 RR "+(available.rr?"具備":"不足")+"。匯入後可在規則教學選擇適用策略。";
  } catch(error) { status.textContent=error.message; }
};

function showMapping(text) {
  const headers = text.replace(/^\uFEFF/, "").split(/\r?\n/)[0].split(",").map(value=>value.trim().toLowerCase());
  const fields = document.querySelector("#mappingFields");
  fields.replaceChildren();
  for (const key of ["timestamp","open","high","low","close","symbol","volume"]) {
    const label = document.createElement("label");
    label.textContent = key;
    const select = document.createElement("select");
    select.dataset.field = key;
    for (const name of ["",...headers]) {
      const option=document.createElement("option"); option.value=name;option.textContent=name || "請選擇來源欄位";select.append(option);
    }
    select.value = headers.includes(key) ? key : "";
    select.onchange = () => { selectedData=null;document.querySelector("#preview").hidden=true; };
    label.append(select);fields.append(label);
  }
  document.querySelector("#mapping").hidden=false;
}
function getMapping() {
  return Object.fromEntries([...document.querySelectorAll("[data-field]")].filter(select=>select.value).map(select=>[select.dataset.field,select.value]));
}
document.querySelector("#applyMapping").onclick = () => {
  selectedData=null;document.querySelector("#preview").hidden=true;
  try { previewData(parseMarketCSV(selectedText,getMapping())); }
  catch(error) { document.querySelector("#status").textContent=error.message; }
};
