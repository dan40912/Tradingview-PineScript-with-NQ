# 原型規則來源

來源：`GOOD-TRADER-handoff` commit `44d55182a5d2500c0bd758c0ba0b010a1e58f6f3`，`paper_trading/good_trader/{value-coach,rr-coach,auto-coach}.js`。只複製規則程式，改副檔名為 `.cjs` 以在新 repo 的 ESM 設定下執行；內容不改。未搬入歷史 K 棒、價值區、合約或 ATR 資料。程式可再發布授權仍依來源持有人設定。

執行 `node scripts/check-legacy-coaches.mjs [原型 good_trader 絕對路徑]`。先核對規則檔逐 byte 一致，再使用原型的私有工作樹資料與研究參照，核對新專案撮合引擎及已移植教練。這項測試不代表公開頁面已完成接線。

依賴：I2／高頻需要前日 VAL／VAH、同合約確認及紐約分鐘；C1 另需前日收盤及前十個交易日平均振幅。來源不足不可啟用。原型 auto-coach 中的 AI 分支及歷史註解保留供指紋核對，不是新產品 AI 配置或績效主張。
