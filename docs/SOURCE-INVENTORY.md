# 來源與移植盤點

2026-12-03。依目前工作樹更新；歷史 P0 起點已完成。

| 來源 | 本次採用 | 後續工作 |
|---|---|---|
| Prompt Generator 公開首頁與本機 index.html | 品牌白底方向、九張人物剪影、四步交易計畫流程 | 完整鍵盤與輔助技術驗收 |
| GOOD-TRADER-handoff 44d5518 | 原樣 sim.js、三種原型教練模組、回放 adapter | 新 adapter 全歷史日逐筆比較；資料及來源品質仍需獨立驗證 |
| 原型 days.json 與 data 壓縮行情 | 留在來源環境 | 公開版採獨立生成情境 |
| 原型 Codex CLI adapter | 已移植至 server/codex-cli.mjs，預設 Luna high | 完整錯誤矩陣與正式批次研究 |
| 新專案獨立程式 | CSV、背景檢查、合成情境、資料契約、API／Ollama adapter、比較工具 | 見 IMPLEMENTATION-STATUS.md 與 Spec 驗收 |

人物由使用者指定的自有專案複製。商業公開發版前需由持有人確認完整資產權利。此 repo 為新的本機 Git 起點。

歷史行情、價值區、合約與 ATR metadata 留在原型工作樹，測試時以本機路徑讀取。public/replay/legacy 三檔與 research/vendor 規則內容相同；scripts/check-legacy-coaches.mjs 會核對逐 byte 一致。公開候選檔案清單由 scripts/check-public.mjs 檢查，這項檢查不能取代持有人的授權確認。
