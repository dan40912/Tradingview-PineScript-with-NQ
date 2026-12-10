# GOOD TRADER

用真實歷史 NQ 1 分 K 行情練習交易的網頁模擬器（artifact）。

- 手動模式：自己下市價／限價／停損單，可附帶 TP／SL。
- 自動模式：教練團依 I2 價值區規則（高頻／穩健／高 RR／AI）全自動進出場，口數由你決定。
- 挑戰規則：累積 5 個達標日、單日獲利一致性上限、每日虧損上限。
- `forward.html`：前進測試紀錄（讀 `forward/journal.json`）。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `index.html` | 主頁面（下單台、圖表、教練、結算） |
| `app.css` | 樣式（含深色主題） |
| `sim.js` | 撮合與帳戶模擬 |
| `auto-coach.js`、`value-coach.js`、`rr-coach.js`、`ai-coach.js` | 各教練策略 |
| `coach-ui.js`、`coach-metadata.js` | 教練面板 UI 與每日合約／ATR 資料 |
| `review-chart.js`、`portfolio.js` | 複盤圖與帳戶彙總 |
| `forward.html`、`forward/journal.json` | 前進測試紀錄 |
| `assets/agents/*.png`、`order-filled.mp3` | 教練頭像、成交音效 |
| `days.json` | 行情資料（**不在 repo 內**，見下方） |

## days.json

約 4.3 MB，是一個 JSON 陣列，每行一個交易日：

```json
{"td":"2026-11-19","prev":"2026-11-18","contract":"NQZ26","src":"Yahoo",
 "base":27787.25,"vm":2.63,"adr":672.1,
 "lv":{"VAH":…,"POC":…,"VAL":…,"PDH":…,"PDL":…,"PDC":…,"ONH":…,"ONL":…,"H3":…,"L3":…,"H5":…,"L5":…},
 "bars":[[m, o, h, l, c, vol], …]}
```

- `m`：相對 `td` 當天 00:00（美東）的分鐘數，-360 = 前一天 18:00，959 = 15:59。
- `o/h/l/c`：以 tick（0.25 點）為單位、相對 `base` 的整數，價格 = `base + x * 0.25`。

這個檔案太大，沒有放進 repo；已部署的 artifact 直接沿用原版 GOOD TRADER 的同一份 `days.json`。
本機執行時需要先放一份 `days.json` 到這個資料夾。

## 本機執行

頁面用 `fetch()` 讀資料，不能直接用 `file://` 開，要用 HTTP 伺服器：

```bash
cd good-trader && python3 -m http.server 8000
```

然後開 http://localhost:8000/ 。

AI 教練會呼叫 `api/ai/health`、`api/ai/decide`；artifact 和上面的靜態伺服器都沒有這個 API，AI 教練會顯示離線，其他功能不受影響。

## 部署

已部署：https://claude.ai/artifact/FEPdnHECaUuupW9XF8ZZsi （僅擁有者可開，分享請在 claude.ai 頁面上設定）

這個資料夾就是 artifact 的內容：除了 `days.json`，每個檔案都以相同路徑發布。

研究與練習用途，不是投資建議。
