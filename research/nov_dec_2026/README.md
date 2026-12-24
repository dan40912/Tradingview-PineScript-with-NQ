# 2026-11-01 ～ 12-23 回測

研究用途，不是投資建議。結論見 [docs/29](../../docs/29_11月至12月23日回測.md)。

- `i2_backtest.py`：I2 v1／v2 逐分鐘回測，會先核對 `backtest/i2_v1_trades.csv` 的 162 筆。在 repo 根目錄執行 `python3 research/nov_dec_2026/i2_backtest.py`。
- `i2_days.csv`：37 個交易日，每天的價值區、方向、是否出手和結果。
- `v18_tier1_trades.csv`、`v18_tier2_paper_trades.csv`：v18 第一層和第二層（紙上）的逐筆交易，時間是美東。
- `v18_plan.py`：把 v18 的逐點紀錄組成計畫並統計。v18 程式在分支 `claude/dreamy-lovelace-54nb9c`：
  1. 對 NQ、ES 各執行一次 `research/tradovate_port/harness.js`（指標用 `tradovate/NQ_順勢多點_Tradovate.js`，資料依序接 `data/` 的 4 個檔），輸出 `NQ.csv`、`ES.csv`。
  2. 在那個資料夾執行 `python3 v18_plan.py <輸出資料夾> <book6.py 路徑>`。
