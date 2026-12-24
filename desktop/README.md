# NQ Trade Desk（Windows 桌面 App）

左邊是獨立瀏覽器，看盤網址自己貼；右邊告訴你做多、做空或觀望，以及口數、TP、SL、最晚平倉時間和理由。研究用途，不是投資建議。

![畫面](screenshot.png)

## 安裝
1. 解壓縮 `NQTradeDesk-win-x64.zip`，執行 `NQTradeDesk.exe`。不用安裝，也不用裝 Chrome 或 Node。
2. Windows 可能跳出「已保護您的電腦」，因為程式沒有買簽章：按「其他資訊」→「仍要執行」。
3. 上方貼上看盤網址。登入一次，下次打開還在；和你的 Chrome 完全分開。Google 通常不允許在內嵌瀏覽器登入，請改用該網站自己的帳號密碼。
4. 到「設定」填已經賺多少、離最高點回落多少，口數才會算對。

## 判斷用的行情（自己選）

| 來源 | 即時嗎 | 用途 |
|---|---|---|
| Yahoo 免費行情 | 否。2026-12-24 實測 1 分K 落後約 7 小時 | 看計畫、複盤 |
| 自己的即時行情 | 是，看你的來源 | 照著下單 |
| 歷史示範 | — | 熟悉畫面，2024-02 以後任何一天 |

右上角一定會標出現在是即時還是落後多久。落後時下單票會標「不要照著下單」，也不會跳通知。

### 自己的即時行情怎麼送
讓你的下單軟體在每根 1 分K 收盤時送到 `http://127.0.0.1:8787/bar`（只收這台電腦的連線），NQ 和 ES 都要。密碼在設定頁複製。

```json
{"key":"設定頁的密碼","s":"NQ","x":"NQH2027","t":1798088280000,"o":28150,"h":28155,"l":28148.5,"c":28152,"v":120}
```

`t` 是那根 K 棒**開始**時間的毫秒數，`x` 是合約代號。不是主力合約會被忽略並提示。請確認你的行情來源允許程式使用。

## AI 第二意見
選 Claude Code 或 Codex，設定多久問一次。App 會呼叫這台電腦上已登入的命令列程式，用的是你自己的額度。只送出價位、K 棒和規則判斷，不送左邊的網頁內容和你的帳戶資料。意見只顯示，不會改下單票。

## 不會做的事
- 不讀取左邊網頁，也不在上面點 BUY／SELL。TradingView 的[使用條款](https://www.tradingview.com/policies/)只授權顯示用途，禁止拿它的圖表、快訊、webhook 做自動交易或自動產生委託；而且點網頁無法確認口數、TP、SL 有沒有真的掛上。
- 要自動下單，走券商 API：`autotrade/live.js` 已經有 Tradovate 模擬帳戶的版本。

## 開發

```bash
cd desktop && npm install && node node_modules/electron/install.js
```
```bash
npm start
```
```bash
npm run pack:win
```

- `main.js` 視窗和左邊瀏覽器；`panel/` 右邊面板；`ai.js` 呼叫 AI 命令列；判斷引擎是 `../autotrade/advisor.js`，也可以單獨在命令列用：`node autotrade/advisor.js --once`。
- 測試：`node autotrade/test_advisor.js`（13 項）、`npm test`（16 項，會開真的 App，需要 playwright）。
- 還沒測過：在真的 Windows 上執行、TradingView 登入、真的即時行情來源。
