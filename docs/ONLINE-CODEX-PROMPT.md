# 交辦 Prompt：Good Trader 線上比賽實作與部署

版本 v0.3 · 2026-12-08。把這份檔案交給開發代理（例如 Codex），並要求它先讀下列文件：

1. `docs/ONLINE-DEPLOYMENT-SPEC.md`（v0.3）：要做什麼、怎麼安裝、怎麼驗收（本次的主要規格）
2. `docs/ONLINE-LADDER-DESIGN.md`：為什麼這樣設計
3. `docs/GOOD-TRADER-SPEC.md`、`docs/IMPLEMENTATION-STATUS.md`：產品現況（含「回放交易台：三種模式」「玩家名字與三種模式都計入天梯」兩節）
4. `docs/AI-TRADERS-BACKTEST.md`：內建 AI 的歷史回測（沒有穩定獲利，介面不可宣稱會賺錢）
5. 要共用的程式：`public/replay/sim.js`（撮合）、`public/replay/ladder.js`（帳戶、模式、名字、排名規則，store version 3）、`public/replay/ai-desk.js`（AI 交易團隊：交易員風格與審查角色討論）、`public/replay/ai-traders.js`（分析方法）、`public/replay/ai-risk.js`（AI 出場檢查）、`public/replay/replay.js` 的 `coachStep`（教練規則）與交易台介面

```text
目標 = Good Trader 線上比賽 MVP（多人即時天梯，三種模式都參賽）
分支 = 從 claude/gracious-dijkstra-af6z9s（commit 86cc45d 之後）開新分支
部署平台 = GPT SITE（能力未知，先依規格第 3 節檢查）
```

## 已定的規則（不要自行更改）

- 每個帳戶 $50,000 起始；一場就是一天；任何一天（一場）虧損達 $3,000（含未平倉與手續費）即爆倉，帳戶停用並從排行榜消失；可以無限次開新帳戶。
- NQ、MNQ 都可以；DEMO，沒有報名費、沒有獎金。
- 參賽前先**登記名字**（1～16 字、全站唯一）。
- **三種模式都參賽**：手動交易（`exam`）、教練示範（`teach`）、AI 操盤（AI 交易團隊，依交易員風格分 `ai-steady` 穩健型、`ai-balanced` 平衡型、`ai-aggressive` 積極型）。每個「名字＋模式」是一個帳戶，排行榜顯示「名字-模式」，例如 `Jay-手動交易`、`Jay-AI積極型`。
- AI 交易團隊：交易員依風格（承擔多少風險追求利潤）做最後決定；下單前和九個審查角色（安全守門員、部位管理員、市場觀察員、策略教練、授權確認員、停利停損教練、風控主管、執行審查員、複盤教練）逐一討論，任何角色否決就不下單。角色代表審查職責，人物沿用首頁教練團。所有模式同一個排行榜，依累計盈利排名。
- 教練與 AI 由**伺服器**判斷並下單，參賽者對這些帳戶不能下單，畫面右側面板唯讀。

## 你要做的事

1. **確認平台**：依規格第 3 節 P1–P6 逐項檢查 GPT SITE 能不能做到，寫進回報。據此選方案 A 或方案 B；不確定的項目要寫出你怎麼驗證的，不可以推測。
2. **共用規則**：把 `public/replay/ladder.js` 的純規則（模式清單 `LANES`、名字驗證 `cleanPlayer`、標籤 `accountLabel`、爆倉判斷、排序比較）抽成 `shared/contest-rules.js`。瀏覽器版改為使用它，現有 `npm test`、`npm run test:browser` 必須照樣通過。
3. **依序實作**，每一階段獨立提交，並附測試結果：
   - C1 伺服器場次與撮合：`contest/server`、資料庫 migration（含 `accounts.lane`、`ai_decisions`、名字唯一索引）、合成行情、伺服器端 `sim.js` 撮合、單日 $3,000 爆倉、場次結束平倉。驗收 O02、O03、O04、O05、O06。
   - C2 即時排行榜：WebSocket 廣播（列出 label＝名字-模式）、爆倉即時移除、可依模式篩選；`public/contest/` 大廳與比賽畫面，沿用 Good Trader 的白底視覺、導覽列、頁尾與回放交易台版面。驗收 O07、O11、O12。
   - C3 教練與 AI 帳戶：`contest/server/traders.mjs` 載入 `ai-desk.js`、`ai-traders.js`、`ai-risk.js`，移植 `coachStep`；每根推進後代為下單，討論寫入 `ai_decisions` 並以 `trader.decision` 送給擁有者；比賽畫面顯示團隊成員與討論；拒絕對這些帳戶的手動委託。驗收 O13、O14。
   - C4 登入、名字與賽季：Google OAuth、登記名字（唯一、驗證規則同本機）、每人每模式一個未爆倉帳戶、管理員建立賽季。驗收 O01、O08。
   - C5 稽核：場次重播 API、判斷紀錄 API、公開重算工具、公開檔案掃描擴充。驗收 O09、O10。
4. **部署**：照規格第 12 節。金鑰由持有人在平台機密設定填入；你只列出需要哪些變數，**不要**要求持有人把金鑰貼進對話、程式或 Git。

## 一定要遵守

- 伺服器說了算：損益、名次、爆倉、教練與 AI 的判斷只由伺服器計算與寫入。瀏覽器只送意圖（手動帳戶）或只觀看（教練／AI 帳戶）。
- 教練與 AI 只能用**當根之前已完成**的 K 棒判斷；加測試證明改動未來 K 棒不影響判斷。
- 未來 K 棒不送到前端，也不放進任何公開檔案。`MARKET_SEED_SECRET` 外洩等於行情外洩。
- 撮合直接載入 `public/replay/sim.js`、AI 直接載入 `public/replay/ai-desk.js`、`ai-traders.js` 與 `ai-risk.js`，不要另寫一份；任何改動都要讓現有測試照樣通過，並記錄撮合與 AI 版本（目前 `ai-desk-v1`＋`ai-traders-v1`）。
- `scripts/serve.mjs`、`server/`（本機 AI 工具）與 `research/`（含回測腳本）不得部署到公開主機，比賽伺服器也不 import 它們。外部模型 AI（`engine=external`）不上線。
- 不使用 repo 中任何真實歷史行情（包括其他分支的 `data/`）；比賽只用伺服器產生的合成行情。
- 不可把 AI 帳戶宣傳成會賺錢；AI 面板保留回測提醒。
- 排行榜只顯示名字，不顯示 email 或 OAuth 識別碼。
- 這是 DEMO：不收報名費、不發獎金；涉及金錢前停下來請持有人確認法規。
- 介面繁體中文；桌機 1440 px、手機 390 px 都要驗收。
- 規格與平台衝突、或有規則需要持有人決定時，停下來寫清楚選項與影響，不要自行改規則。

## 回報格式

每個階段完成時回報：

1. 分支與 commit hash。
2. 平台檢查結果（P1–P6）與選用的部署方案。
3. 每個適用的驗收編號（O01–O14）：通過／未通過，附測試指令輸出與桌機／手機截圖。
4. 持有人需要做的事：例如建立 Google OAuth 用戶端、在平台填入哪些機密變數、網域設定。
5. 已知限制與下一階段要處理的問題。
