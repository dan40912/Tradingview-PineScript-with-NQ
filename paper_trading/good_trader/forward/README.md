# 前進測試紀錄

規則先凍結，之後每天照規則記錄，不回頭改；虧損也記。這是對外說明教練表現時唯一該引用的成績。

- `record.js`：把 1 分 K 交給遊戲裡同一套教練程式（`auto-coach.js`），穩健、高頻兩種策略各記一份，寫進 `journal.json`
- `journal.json`：每天每個策略一筆，含教練的每一行紀錄、每筆交易（進場、止盈、止損、出場、原因）、規則版本指紋
- `../forward.html`：紀錄頁（統計、累積曲線、40／80／160 筆評估點、每日明細）

## 每天收盤後

1. 從你的平台匯出當天（含前一個交易日）的 NQ 1 分 K 成 CSV
   - TradingView：圖表 → 匯出圖表資料，欄位 `time,open,high,low,close,Volume`
   - 或 repo `data/` 的格式：`timestamp_utc,open,high,low,close,volume,contract,trade_date`
2. 執行（在 `paper_trading/good_trader` 資料夾；高 RR 要用前 10 個交易日算平均振幅，CSV 請包含之前 10 個交易日）：

```sh
node forward/record.js 你的檔案.csv --contract NQZ26
```

3. 已記錄的日期會跳過；同一天要重算加 `--force`
4. commit `forward/journal.json`，紀錄頁就會更新

## 規則

- 規則凍結日：穩健 2026-10-26（`docs/01_最終結論.md`：從這天起只交易 I2 v1）、高頻與高 RR（實驗）2026-12-02（加入遊戲當天）。凍結日以前的日期標為「凍結前回補」，不算實盤。
- 規則版本＝`auto-coach.js`、`value-coach.js`、`rr-coach.js`、`sim.js`、`portfolio.js` 的 SHA-256 前 10 碼。
- 版本變更紀錄：2026-12-02 加入高 RR 策略，`auto-coach.js` 有修改，版本從 `9616007ff2` 變成 `8f50c38877`，同天再修正畫面文字變成 `0e5f70580b`，高 RR 改用跳空不回補後變成 `f14faa26bb`（高頻、高 RR 的凍結版本）。高 RR 凍結前的回補紀錄已用新規則重算（`--only rr --force`）。同天加入 AI 教練，`auto-coach.js` 再改一次，版本變成 `dc755018a2`；穩健、高頻、高 RR 的交易邏輯沒變（`coach_selftest.js` 29/29、74/74、22/22 一致）。AI 教練需要 API，不在這份前進測試紀錄裡（它自己的紀錄在 `ai/logs/`）。穩健（I2）的交易邏輯沒有改（`coach_selftest.js` 29/29 一致）；舊紀錄保留原版本，不重寫。凍結後版本若改變，紀錄頁會標出「凍結後規則有變動」。
- 評估點：第 40／80／160 筆。到評估點前不下結論、不改規則。
- 成交是 1 分 K 模擬（市價買在 ask、賣在 bid；止損先於止盈），不是券商實際成交。口數固定 1 口 NQ、每日虧損上限 $3,000。
- 換月日要用同一個合約的資料；TradingView 連續合約（NQ1!）在換月日的前日價值區可能不對，請用 `--contract` 對應的單一合約，或把那天當成不交易。

## 目前（資料到 2026-11-25）

- 穩健：凍結後 22 個交易日、5 筆、3 勝 2 負、淨 −$807.50
- 高頻、高 RR：凍結後還沒有資料
