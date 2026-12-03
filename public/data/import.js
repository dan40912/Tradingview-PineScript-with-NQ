import { parseMarketCSV } from "./market-csv.js";
let revision = 0;
let selectedData = null;
document.querySelector("#file").addEventListener("change", async event => {
  const current = ++revision;
  selectedData = null;
  document.querySelector("#preview").hidden = true;
  const file = event.target.files[0];
  if (!file) return;
  const status = document.querySelector("#status");
  if (file.size > 20 * 1024 * 1024) { status.textContent = "請選擇 20 MB 以下的 CSV。"; return; }
  status.textContent = "正在解析本機檔案…";
  try {
    const data = parseMarketCSV(await file.text());
    if (current !== revision) return;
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
  } catch (error) {
    if (current === revision) status.textContent = error.message;
  }
});

document.querySelector("#useData").onclick = async () => {
  if (!selectedData) return;
  try {
    const content = JSON.stringify(selectedData);
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(content));
    const id = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("");
    sessionStorage.setItem("goodTrader.import", JSON.stringify({ ...selectedData, id }));
    location.href = "/replay/?scenario=import";
  } catch {
    document.querySelector("#status").textContent = "無法保存本機資料，請減少資料範圍後重試。";
  }
};
