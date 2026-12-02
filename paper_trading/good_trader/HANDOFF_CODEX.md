# 交接說明（給接手的開發代理，例如 Codex CLI）

> 下一步要做的任務寫在 [CODEX_PROMPT.md](CODEX_PROMPT.md)。

研究用途，不是投資建議。這份文件說明分支 `claude/peaceful-cannon-pu4y4s` 上 GOOD TRADER 與相關研究做了什麼、怎麼跑、哪些規則不能改。
接手前請先讀完「不能違反的規則」。

---

## 1. 一句話總結

GOOD TRADER 是 NQ 期貨 1 分 K 歷史回放的紙上交易遊戲（純前端，`paper_trading/good_trader/`）。這次加入了：
深色／白色主題的新介面、會自動下單的「教練」（四種策略）、九位教練人像、前進測試紀錄頁、Claude Sonnet 5.5 的 AI 判斷模式，
以及一系列「事先登記＋逐年前進測試」的策略研究（`research/` 底下）。

---

## 2. 怎麼跑

```sh
cd paper_trading/good_trader
python -m http.server 8765          # 只看遊戲（不含 AI）
# 或
cd ai && npm install && cd ..
node ai/server.mjs --mock           # 遊戲＋模擬 AI（不呼叫 API）
node ai/server.mjs                  # 遊戲＋真的 AI（需要 ANTHROPIC_API_KEY 或 ant auth login）
```

開 http://127.0.0.1:8765/看盤考試.html 。不能直接點兩下開 HTML（頁面用 `fetch("days.json")`）。

### 測試（改任何東西後都要跑，全部要過）

```sh
cd paper_trading/good_trader
node coach_selftest.js      # 三種規則教練逐筆核對：穩健 29/29、高頻 74/74、高 RR 22/22
node e2e_test.js            # Playwright：桌機＋手機，手動／自動／高頻／高 RR／存檔續玩／結算／紀錄頁
node ai/e2e_ai_test.mjs     # Playwright：模擬 AI 跑 2024-08-22，10:40 做空
node ai/backtest.mjs --mock # 全 AI 回測流程（模擬 AI）
cd ../.. && node paper_trading/selftest.js   # 舊版 POC 的引擎核對（72/72）
```

`coach_selftest.js` 會 `require` `research/` 底下的檔案（`fastsim.js`、`engine_rr.js`、`continuation.js`、`modules.js`），研究資料夾不能刪。

---

## 3. 檔案地圖

### 遊戲（`paper_trading/good_trader/`）

| 檔案 | 用途 |
|---|---|
| `看盤考試.html` | 頁面＋主程式（回放迴圈 `advance()`、畫圖 `draw()`、教練掛鉤、AI 請求 `aiGate()`／`requestAI()`） |
| `app.css` | 全部樣式。白色預設，`:root[data-theme=dark]` 深色；人像 `.agent` 在深色主題用 `filter: invert(1)` 變白 |
| `sim.js`／`portfolio.js` | 撮合引擎（K 棒內路徑：收紅 開→低→高→收；止損先於止盈；跳空用開盤價）；NQ／MNQ 共用帳戶日損 |
| `value-coach.js` | I2 價值區條件判斷（支援 `opts.from`／`k`／`skipBlock`，給高頻重新數用） |
| `rr-coach.js` | 高 RR 教練：C1 跳空不回補（停損＝0.1 × 前 10 天平均振幅、止盈 2R） |
| `ai-coach.js` | AI 教練：盲測快照 `snapshot()`、決定修正 `clampDecision()`、教練介面 `evaluate()` |
| `auto-coach.js` | 教練引擎：四種策略 `RULES`（`i2` 穩健、`hf` 高頻、`rr` 高 RR、`ai` AI），進場、出場同步、紀錄、檢查清單 |
| `coach-ui.js` | 教練面板、人像（`window.MENTORS`、`agentHTML`）、新手教學、複盤 |
| `coach-metadata.js` | `CoachContracts`（前日合約是否相同）、`CoachATR`（120 個樣本日的前 10 天平均振幅） |
| `review-chart.js` | 複盤回看圖（讀主題顏色） |
| `forward.html`、`forward/record.js`、`forward/journal.json` | 前進測試紀錄頁、紀錄器、紀錄檔（見 `forward/README.md`） |
| `ai/server.mjs` | 本機伺服器：提供頁面＋呼叫 Claude（見 `ai/README.md`） |
| `ai/decide.mjs` | 給 Claude 的固定說明、輸出格式、呼叫、模擬 AI（伺服器和回測共用） |
| `ai/backtest.mjs` | 全 AI 回測：同一批日子比較全 AI 與三種規則教練 |
| `coach_selftest.js`、`e2e_test.js`、`ai/e2e_ai_test.mjs` | 測試 |
| `days.json` | 120 個隨機樣本日（`build_days.py` 產生，不要手改） |

### 研究（`research/`）

| 資料夾 | 內容與結論 |
|---|---|
| `coach_payout/` | 教練能不能出金。規則 A（單日 3,000 爆倉、目標 7,500）：1 口 NQ 100% 出金。規則 B（最高點回撤 6,000、目標 9,000）：隨機重排壓力測試下 5 口 MNQ 約 87～89% 出金 |
| `coach_winrate/` | 拉高勝率與交易次數：4 輪事先登記，全部樣本外不通過（勝率 80～90%，但每筆打平或虧） |
| `strategy_modules/` | 7 個模組（破底翻、VWAP 回測、ICT FVG、支撐壓力、ORB、MACD＋RSI、綜合）：全部不通過 |
| `high_rr/` | 高風報比：第 1 輪全部不通過；第 2 輪最好是 C1 跳空不回補（樣本外 120 筆、每筆 +$77、兩年都賺，但 t 值 0.67 未達 1.5） |

每個研究資料夾都有 `00_事先登記.md`（跑之前寫的規則與通過標準＋結果）和 `README.md`。
`days_full.json`、`all_days.json`、`coach_all.json` 這類大檔沒有 commit，用資料夾裡的 `build_*.py`／`run_all.js` 重新產生。

---

## 4. 不能違反的規則

1. **不偷看未來。** 教練、AI 只能讀回放游標之前完成的 K 棒（加上當根開盤價）。`evaluate(day, visible, completedThrough, opts)` 的 `visible` 不能包含未來。
2. **規則教練要和研究引擎逐筆一致。** 改 `auto-coach.js`／`value-coach.js`／`rr-coach.js` 後，`coach_selftest.js` 必須仍是 29/29、74/74、22/22。對不上就是改壞了。
3. **研究要先登記再跑。** 新策略、新參數：先在 `00_事先登記.md` 寫好規則、資料切分（2024 選→2025；2024–2025 選→2026）、成本（每筆 $48）、通過標準，再跑。不要看完樣本外結果再回頭改參數；如果真的改了，要在文件寫明是第幾次使用同一段資料。
4. **不做假單，不誇大。** 畫面上的勝率、損益要標明是回測、樣本外，還是前進測試；沒通過驗證的策略要寫「實驗」和原因。
5. **前進測試紀錄不回頭改。** `forward/journal.json` 的舊紀錄保留原本的規則版本指紋（`version`）。規則檔案改了，指紋就會變，要在 `forward/README.md` 的版本變更紀錄寫清楚。不要用 `--force` 重寫凍結日之後的紀錄。
6. **API 金鑰不進瀏覽器、不進 repo。** AI 只能經過 `ai/server.mjs` 呼叫；`ai/logs/`、`ai/node_modules/` 不 commit。
7. **風控在程式裡。** AI 的止損止盈要經過 `clampDecision()`；一天最多筆數、虧損即停、每日虧損上限由 `auto-coach.js` 負責，不交給 AI。
8. **介面文字用繁體中文**，語氣冷靜、具體（數字、時間、價位），不用驚嘆號式的行銷語。

---

## 5. 四種教練策略

| 策略 | 進場 | 出場 | 回測（1 口 NQ，2024-01～2026-11） | 狀態 |
|---|---|---|---|---|
| 穩健 `i2` | 開盤在前日價值區外，2 根 5 分 K 收回區內 | TP 55／SL 145／12:29 | 168 筆、勝率 69%、每筆 +$207 | 有證據（樣本外每筆 +$225） |
| 高頻 `hf`（預設） | 同 I2，出場後重新數，可再進場 | TP 20／SL 100／14:59，一天最多 5 筆，虧損即停 | 396 筆、勝率 88%、每筆 +$119 | 使用者要求的預設；2026 總獲利低於穩健 |
| 高 RR `rr`（實驗） | C1 跳空不回補＋突破開盤區間 | SL＝0.1×平均振幅、TP 2R、15:55 | 185 筆、勝率 38%、每筆 +$87（含滑價） | 樣本外 t 值 0.67，未通過 |
| AI `ai` | Claude Sonnet 5.5 每根 5 分 K 收盤判斷 | AI 決定、程式限制範圍、15:55 | 沒有回測 | 需本機伺服器；要靠紀錄驗證 |

切換、口數、主題都存在瀏覽器 localStorage（鍵名前綴 `rogueExam.`、`goodTrader.`）。

---

## 6. 交接時的已知狀態與待辦

- 前進測試：穩健凍結於 2026-10-26，凍結後 22 天、5 筆、淨 −$807.50；高頻、高 RR 凍結於 2026-12-02，還沒有凍結後的紀錄。每天收盤後執行 `node forward/record.js <當天 1 分 K CSV>`（CSV 需含前 10 個交易日）。
- AI 模式只用模擬 AI 測過，還沒有用真的 API 跑過。第一次真跑時檢查 `ai/logs/` 的回覆格式、延遲與費用，以及 `usage.cache_read_input_tokens` 是否大於 0（系統說明若太短可能不會被快取）。
- AI 教練不在前進測試紀錄裡（需要 API）；若要加，要另外寫記錄流程並注意費用。
- 待研究（都要先登記）：C1 更寬的停損（目前最好的值剛好在網格邊界）、分批出場、用出金規則 B 評估 C1。
- `assets/agents/` 九張剪影圖都有用到（人像），不要刪。

---

## 7. 這次的 commit（由舊到新）

```
deda017 Add paper trading practice POC
0fde28f Point the paper trading e2e test at its own folder
7543fd3 Add GOOD TRADER local replay app
78b31c4 GOOD TRADER: cleaner dark UI and coach-traded teach mode
96a1f7b counted auto-trading, user-chosen size, mentor portraits, light/dark theme
58260e4 coach payout backtest            f88b68c MNQ size table
faaec20 trailing 6,000 drawdown rules    36c3d99 block-bootstrap stress test
d1a65ae win-rate/frequency study         e8efffa selectable high-frequency strategy
5df1d5d / ae6c43b / 5b11547  default strategy changes (final: 高頻)
cc70374 win-rate round 4 (closed)        5009e52 strategy module study
f685e4d forward-test recorder and page   13fa4d4 / 47cde05 high-RR study + experimental coach
643b744 high-RR round 2                  96d71c6 高 RR coach uses C1
d393aa4 AI 判斷 mode (Claude Sonnet 5.5)  aaea771 forward-test fingerprint note
```

---

## 8. 給接手代理的工作方式建議

- 一次只做一件事，做完跑第 2 節的全部測試，再 commit。
- commit 訊息寫清楚「改了什麼、為什麼、測試結果」。
- 碰到研究問題（「這個策略好不好」），先寫 `00_事先登記.md`，不要直接調參數找最好看的結果。
- 改畫面後用 Playwright 截圖確認桌機（1440 寬）和手機（390 寬）都沒有橫向捲動。
