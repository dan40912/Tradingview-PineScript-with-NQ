# 全 AI 模式 · GPT‑6 Luna High

GOOD TRADER 以 NQ／MNQ 歷史行情做紙上回放。全 AI 模式由 GPT‑6 Luna 判斷，遊戲程式負責風控和模擬撮合。

## 啟動

在 `paper_trading/good_trader` 執行：

```sh
codex login status
node ai/server.mjs
```

使用 Codex CLI 的 ChatGPT 登入。未登入時先執行 `codex login`。開啟 [本機遊戲](http://127.0.0.1:8765/) 並選「全 AI」。預設為 `gpt-6-luna`、`high`。Node 端透過 `codex exec` 傳入資料，使用結構化 JSON 輸出。Windows 支援原生 Codex 執行檔和 npm 安裝附帶的原生程式。自訂安裝路徑可將 `GOOD_TRADER_CODEX_BIN` 指向該執行檔的完整路徑。

```sh
node ai/server.mjs --mock    # 用 I2／C1 訊號模擬 AI
```

選項有 `--port 8765` 和 `--effort low|medium|high`。正式 CLI 回覆沒有可核對的美元費用時，介面顯示「費用未提供」。CLI 登入方案和使用限額以帳號為準。

## 判斷與紀錄

- 預設每根 5 分 K 收盤後判斷。模型只收到已完成的 K 棒、當根開盤價、相對 09:30 開盤的價格、當下 I2／C1 狀態和紙上帳戶資料。日期只保留在本機的紀錄索引。
- 回放在等待回覆時暫停。同一伺服器同時只處理一個判斷。CLI 以獨立、唯讀工作目錄執行，關閉 shell 和網搜。逾時上限為 60 秒。離線、限額、資料不足、輸出無效、信心低於門檻或止損含費超過日損餘額，都由程式轉成觀望。
- 原始決策、風控後決策、模型、推理強度、CLI 版本、Prompt 指紋、用量和延遲寫入 `ai/logs/decisions-*.jsonl`。換日、切換模式或收手後，遲到的回覆會被捨棄。

## 回測

```sh
node ai/backtest.mjs --mock
node ai/backtest.mjs --days 30 --from 2026-01-01
```

第二個指令預覽日期和 CLI 呼叫上限。先事先登記，再確認並加 `--yes` 執行。預設逐次呼叫。結果記在 `ai/logs/backtest-*.json`，和三種教學規則使用同批歷史日比較。CLI 中斷的批次會標為不完整。模擬 AI 的成績屬於流程測試。真實模型勝率待獨立測試。

```sh
node ai/cli_selftest.mjs
node ai/e2e_ai_test.mjs
```
