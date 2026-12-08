# 交辦 Prompt：Good Trader 線上比賽實作與部署

把這份檔案交給開發代理（例如 Codex），並要求它先讀下列文件：

1. `docs/ONLINE-DEPLOYMENT-SPEC.md`：要做什麼、怎麼安裝、怎麼驗收（本次的主要規格）
2. `docs/ONLINE-LADDER-DESIGN.md`：為什麼這樣設計
3. `docs/GOOD-TRADER-SPEC.md`、`docs/IMPLEMENTATION-STATUS.md`：產品現況
4. `public/replay/sim.js`、`public/replay/ladder.js`：要共用的撮合與帳戶規則

```text
目標 = Good Trader 線上比賽 MVP（多人即時天梯）
分支 = 從 claude/gracious-dijkstra-af6z9s 開新分支
部署平台 = GPT SITE（能力未知，先依規格第 3 節檢查）
```

## 你要做的事

1. **確認平台**：依規格第 3 節 P1–P6 逐項檢查 GPT SITE 能不能做到，寫進回報。據此選方案 A 或方案 B；不確定的項目要寫出你怎麼驗證的，不可以推測。
2. **共用規則**：把 `public/replay/ladder.js` 的純規則抽成 `shared/contest-rules.js`。瀏覽器版改為使用它，現有 `npm test`、`npm run test:browser` 必須照樣通過。
3. **依序實作**，每一階段獨立提交，並附測試結果：
   - C1 伺服器場次與撮合：`contest/server`、資料庫 migration、合成行情、伺服器端 `sim.js` 撮合、單日 $3,000 爆倉、場次結束平倉。驗收 O02、O03、O04、O05、O06。
   - C2 即時排行榜：WebSocket 廣播、爆倉即時移除、`public/contest/` 大廳與比賽畫面（沿用 Good Trader 的白底視覺、導覽列與頁尾）。驗收 O07、O11。
   - C3 登入與賽季：Google OAuth、暱稱、一人一賽季一帳戶、管理員建立賽季。驗收 O01、O08。
   - C4 稽核：場次重播 API、公開重算工具、公開檔案掃描擴充。驗收 O09、O10。
4. **部署**：照規格第 12 節。金鑰由持有人在平台機密設定填入；你只列出需要哪些變數，**不要**要求持有人把金鑰貼進對話、程式或 Git。

## 一定要遵守

- 伺服器說了算：損益、名次、爆倉只由伺服器計算與寫入。瀏覽器只送意圖。
- 未來 K 棒不送到前端，也不放進任何公開檔案。`MARKET_SEED_SECRET` 外洩等於行情外洩。
- 撮合直接載入 `public/replay/sim.js`，不要另寫一份；任何改動都要讓現有逐筆測試照樣通過，並記錄撮合版本。
- `scripts/serve.mjs` 與 `server/`（本機 AI 工具）不得部署到公開主機，比賽伺服器也不 import 它們。
- 不使用 repo 中 `data/` 或任何真實行情；比賽只用伺服器產生的合成行情。
- 這是 DEMO：不收報名費、不發獎金；涉及金錢前停下來請持有人確認法規。
- 介面繁體中文；桌機 1440 px、手機 390 px 都要驗收。
- 規格與平台衝突、或有規則需要持有人決定時，停下來寫清楚選項與影響，不要自行改規則。

## 回報格式

每個階段完成時回報：

1. 分支與 commit hash。
2. 平台檢查結果（P1–P6）與選用的部署方案。
3. 每個適用的驗收編號（O01–O11）：通過／未通過，附測試指令輸出與桌機／手機截圖。
4. 持有人需要做的事：例如建立 Google OAuth 用戶端、在平台填入哪些機密變數、網域設定。
5. 已知限制與下一階段要處理的問題。
