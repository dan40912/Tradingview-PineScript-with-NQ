const form = document.querySelector("#plan");
const fields = [...form.querySelectorAll("fieldset")];
let step = 0;
function render() {
  fields.forEach((field, index) => { field.hidden = index !== step; });
  document.querySelector("#progress").textContent = (step + 1) + " / 4";
  document.querySelector("#back").disabled = step === 0;
  document.querySelector("#next").textContent = step === 3 ? "產生交易計畫" : "下一步";
}
form.noValidate = true;
form.addEventListener("submit", event => {
  event.preventDefault();
  document.querySelector("#error").textContent = "";
  for (const input of fields[step].querySelectorAll("input,textarea,select")) {
    if (!input.reportValidity()) return;
  }
  const data = Object.fromEntries(new FormData(form));
  if (step === 1 && Number(data.tradeRisk) > Number(data.dailyRisk)) {
    document.querySelector("#error").textContent = "單筆風險應在每日虧損上限之內。";
    return;
  }
  if (step < 3) { step++; render(); fields[step].querySelector("input,select,textarea").focus(); return; }
  document.querySelector("#prompt").value = [
    "你是我的交易練習審查助手。請依照以下交易計畫觀察、檢查風控並輸出交易行動卡。",
    "用途：" + data.purpose,
    "商品：" + data.symbol.trim(),
    "風控：單筆計畫虧損最多 " + data.tradeRisk + " USD，每日虧損上限 " + data.dailyRisk + " USD，最多 " + data.quantity + " 口。",
    "策略框架：" + data.strategy,
    "進場確認條件：" + data.conditions.trim(),
    "本次改善：" + (data.improvement.trim() || "記錄每次決策與當時證據。"),
    "順序：核對資料與商品、市場觀察、風控審查、提出行動卡、複盤。",
    "資訊或條件不足時觀望。帳戶、商品、口數、持倉、損益、掛單、停損、成交或授權不明時輸出 MANUAL，說明需要確認的資訊。",
    "外部平台的實際下單由使用者執行。Live Auto 停用。",
    "輸出行動卡：狀態、當時證據、計畫風險、阻擋原因、下一步。",
    "複盤時核對是否依計畫、風控是否符合，以及下一次要重練哪個決策。"
  ].join("\n").replaceAll("\n", String.fromCharCode(10));
  form.hidden = true;
  document.querySelector("#result").hidden = false;
});
document.querySelector("#back").onclick = () => { step = Math.max(0, step - 1); render(); };
document.querySelector("#edit").onclick = () => { form.hidden = false; document.querySelector("#result").hidden = true; render(); };
document.querySelector("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(document.querySelector("#prompt").value);
    document.querySelector("#copyStatus").textContent = "已複製交易計畫。";
  } catch {
    document.querySelector("#prompt").select();
    document.querySelector("#copyStatus").textContent = "請複製已選取的交易計畫。";
  }
};
render();

if (new URLSearchParams(location.search).get("from") === "review") {
  try {
    const previous = JSON.parse(localStorage.getItem("goodTrader.planImprovement"));
    if (typeof previous?.reflection === "string") {
      form.elements.improvement.value = previous.reflection;
      const note = document.createElement("p");
      note.textContent = "已帶入「" + previous.scenario + "」的反思，產生計畫前可在第四步修改。";
      form.prepend(note);
    }
  } catch {
    document.querySelector("#error").textContent = "反思無法讀取，請在第四步填寫。";
  }
}
const transfer = document.createElement("section");
const exportPlan = document.createElement("button");
exportPlan.textContent = "匯出計畫 JSON";
const importLabel = document.createElement("label");
importLabel.textContent = "匯入交易計畫 JSON";
const importPlan = document.createElement("input");
importPlan.type = "file";
importPlan.accept = ".json,application/json";
importLabel.append(importPlan);
const transferStatus = document.createElement("p");
transferStatus.setAttribute("role", "status");
transfer.append(exportPlan, importLabel, transferStatus);
document.querySelector("main").append(transfer);
const textFields = ["purpose","symbol","strategy","conditions","improvement"];
const numericFields = ["tradeRisk","dailyRisk","quantity"];
function validatePlan(value) {
  if (!value || value.version !== 1 || value.type !== "good-trader-plan") throw Error("不支援的計畫格式或版本。");
  const data = value.settings;
  if (!data || textFields.some(key => typeof data[key] !== "string" || data[key].length > 5000)) throw Error("文字欄位缺漏或過長。");
  if (!data.symbol.trim() || !data.conditions.trim()) throw Error("商品與確認條件必須填寫。");
  for (const key of ["purpose","strategy"]) {
    const choices = [...form.elements[key].options].map(option => option.value);
    if (!choices.includes(data[key])) throw Error("不支援的" + key + "設定。");
  }
  if (numericFields.some(key => !Number.isFinite(Number(data[key])) || Number(data[key]) <= 0)) throw Error("風控數值無效。");
  if (!Number.isInteger(Number(data.quantity)) || Number(data.quantity) > 50 || Number(data.tradeRisk) > Number(data.dailyRisk)) throw Error("口數或風控範圍無效。");
  return data;
}
exportPlan.onclick = () => {
  try {
    const settings = Object.fromEntries(new FormData(form));
    const value = { type: "good-trader-plan", version: 1, settings };
    validatePlan(value);
    const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], {type:"application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "good-trader-plan.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    transferStatus.textContent = "已匯出目前計畫。";
  } catch (error) {
    transferStatus.textContent = error.message;
  }
};
importPlan.onchange = async () => {
  const file = importPlan.files[0];
  if (!file) return;
  try {
    if (file.size > 100000) throw Error("計畫檔案需小於 100 KB。");
    const data = validatePlan(JSON.parse(await file.text()));
    for (const key of [...textFields,...numericFields]) form.elements[key].value = data[key];
    step = 0;
    form.hidden = false;
    document.querySelector("#result").hidden = true;
    render();
    transferStatus.textContent = "計畫已帶入，請逐步核對後產生 Prompt。";
  } catch (error) {
    transferStatus.textContent = "匯入失敗：" + error.message;
  }
};
