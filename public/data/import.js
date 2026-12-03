import { parseMarketCSV } from "./market-csv.js";
let revision = 0;
let selectedData = null;
let selectedText = "";
document.querySelector("#file").addEventListener("change", async event => {
  const current = ++revision;
  selectedData = null;
  selectedText = "";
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
    const content = JSON.stringify(data);
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
    if (current !== revision || selectedData !== data) return;
    const id = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("goodTrader.import", JSON.stringify({ ...data, id }));
    location.href = "/replay/?scenario=import";
  } catch {
    document.querySelector("#status").textContent = "無法保存本機資料，請減少資料範圍後重試。";
  }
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
