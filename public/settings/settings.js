const healthStatus = document.querySelector("#healthStatus");
const result = document.querySelector("#result");
const test = document.querySelector("#test");
let health = null;
let busy = false;
async function checkHealth() {
  if (!['localhost','127.0.0.1','[::1]'].includes(location.hostname)) {
    healthStatus.textContent = "線上版未提供外部模型服務，僅本機版可用。";
    test.disabled = true;
    document.querySelector("#health").disabled = true;
    return;
  }
  healthStatus.textContent = "檢查本機服務…";
  try {
    const response = await fetch("/api/ai/health", {signal:AbortSignal.timeout(5000)});
    if (!response.ok) throw Error();
    const value = await response.json();
    if (!value.provider || !value.model) throw Error();
    health = value;
    healthStatus.textContent = "本機服務可連線，模型登入狀態請用下方測試確認。";
    document.querySelector("#configuration").textContent = value.provider + " · " + value.model + " · " + value.effort + " · 費用未提供";
  } catch {
    health = null;
    healthStatus.textContent = "本機服務未連線。啟動後可按重新檢查。";
    document.querySelector("#configuration").textContent = "";
  }
}
document.querySelector("#health").onclick = checkHealth;
test.onclick = async () => {
  if (busy) return;
  if (!document.querySelector("#consent").checked) { result.textContent = "請先確認資料傳送方式。"; return; }
  await checkHealth();
  if (!health) return;
  busy = true; test.disabled = true;
  result.textContent = "正在測試，請等候模型回覆…";
  document.querySelector("#details").textContent = "";
  try {
    const response = await fetch("/api/ai/decide", {
      method:"POST",headers:{"content-type":"application/json"},signal:AbortSignal.timeout(70000),
      body:JSON.stringify({snapshot:{instrument:"MNQ",price:0,completedBars:[{o:0,h:2,l:-1,c:1},{o:1,h:2,l:-1,c:0}],remainingRisk:100,stopPoints:10,confirmationBars:2}})
    });
    const body = await response.json();
    if (!response.ok) throw Error(body.error || "模型暫時無法回應。");
    if (body.retryable) throw Error(body.decision.reason);
    result.textContent = "測試完成 · " + body.meta.provider + " · " + body.meta.model;
    document.querySelector("#details").textContent = body.decision.reason + "\n延遲 " + (body.meta.latency_ms ?? 0) + " ms";
  } catch(error) {
    result.textContent = "測試未完成，可重試：" + error.message;
  } finally { busy = false; test.disabled = false; }
};
checkHealth();

const clearData = document.createElement("button");
clearData.textContent = "清除 Good Trader 本機資料";
clearData.onclick = () => {
  if (!confirm("這會刪除本機練習進度、策略、反思及頁籤中的匯入行情。繼續？")) return;
  try {
    for (const key of Object.keys(localStorage)) if (key.startsWith("goodTrader.")) localStorage.removeItem(key);
    for (const key of Object.keys(sessionStorage)) if (key.startsWith("goodTrader.")) sessionStorage.removeItem(key);
    result.textContent = "已清除 Good Trader 本機資料。其他已開啟的練習頁請重新載入。";
  } catch { result.textContent = "清除未完成，請檢查瀏覽器儲存設定。"; }
};
document.querySelector("main").append(clearData);
