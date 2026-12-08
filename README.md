# Good Trader

幫助你成為更好的交易員。

## 本機啟動

Node.js 20 以上，在專案根目錄執行 npm start，開啟 http://127.0.0.1:8770/。
執行 npm run check 檢查公開資產白名單。

## 目前可用

- 首頁九位教練剪影與練習入口。
- 三個合成情境的手動練習、規則教學與複盤。
- 回放交易台（/replay/）三種模式：**手動交易**（右側面板可下單，計入天梯）、**教練示範**、**AI 操盤**。後兩者右側面板唯讀（`inert`），由教練或 AI 自己判斷下單；可自動播放（1x／2x／4x）。AI 操盤內建四種策略（自動選擇、趨勢跟隨、區間反轉、突破追價），在瀏覽器執行，每根完整 5 分 K 收盤只看已完成 K 棒判斷，逐項檢查與 TP／SL 顯示在面板與圖上；也可改用外部模型服務（`engine=external`）。 三種模式都計入天梯：開始時登記名字，天梯以「名字-模式」（例如 Jay-AI積極型）各開一個帳戶。AI 操盤是一個交易團隊：選交易員風格（穩健／平衡／積極），下單前交易員和九個審查角色逐一討論，任何角色否決就不下單。內建 AI 的歷史回測（沒有穩定獲利）見 docs/AI-TRADERS-BACKTEST.md。
- 市價、限價、停損委託與撤單，固定 1 口及風控檢查。
- 進出場回看、反思與本機續玩。
- 四步交易計畫及 JSON 匯入匯出。
- NQ／MNQ CSV 的本機解析、品質預覽與回放。
- 同方向 K 棒策略參數編輯、JSON 匯入匯出與本局鎖定。
- 練習天梯（/ladder/）：每個帳戶 $50,000 起始，手動練習即時列入排名（含未平倉）；一場算一天，任何一天虧損達 $3,000 即爆倉，帳戶不能再交易並從天梯消失，可無限次開新帳戶；帳戶依累計盈利排名。首次與重練分開排名，可匯出／匯入。多人線上版設計見 docs/ONLINE-LADDER-DESIGN.md。
- 全站一致的上方導覽與頁尾，每頁可互相切換並標示目前頁面。

詳見 docs/GOOD-TRADER-SPEC.md 與 docs/IMPLEMENTATION-STATUS.md。
AI 連線已支援 Codex CLI 與本機環境指定的 OpenAI API，設定頁有連線測試。完整角色整合與行情來源擴充仍在實作範圍。公開頁面使用合成行情，使用者行情保存在頁籤工作階段中。

## AI 啟動

預設 npm start 使用 Codex CLI 的 GPT-6 Luna High。先以 codex login 登入。
測試流程可用 node scripts/serve.mjs --mock-ai，輸出會標記 mock。

改用 API 時，在啟動程序的環境中設定 GOOD_TRADER_AI_PROVIDER=openai-api、
GOOD_TRADER_AI_MODEL 為可用且支援結構化輸出的模型，並設定 OPENAI_API_KEY。
金鑰由本機程序讀取，請勿貼入公開檔案。重新啟動後到 /settings/ 核對 provider 與模型。

npm test 可執行資料與 AI 回歸。npm run check 驗證公開檔案與內容。
## 瀏覽器驗收

執行 npm install 後，以 npx playwright install chromium 安裝測試瀏覽器。
npm run test:browser 會自行啟動隨機本機埠的 mock AI 服務，測試桌機 1440 px 與手機 390 px。
目前涵蓋首頁角色、四步計畫、回放、持倉重載、逐項評量、複盤反思帶入計畫及 mock AI 來源。
測試結束會關閉瀏覽器與測試服務。

原型教學規則逐筆回歸（需保留原型工作樹與其研究資料，不會搬入公開產物）：

```sh
node scripts/check-legacy-coaches.mjs
node scripts/check-legacy-adapter.mjs
```

合成情境配對比較流程：`node research/compare.mjs --mock`。用途與限制見 `research/README.md`，結果不是正式市場績效。
