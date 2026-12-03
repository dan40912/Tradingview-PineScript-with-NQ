# 自帶教學背景

CSV 預覽後可選擇背景 JSON。只在瀏覽器解析，背景不會自動送給模型。格式範例（人工示意，非真實市場資料）：

```json
{
  "version": 1,
  "sessionDate": "2026-01-02",
  "asOf": "2026-01-01",
  "contract": "MNQH26",
  "previousContract": "MNQH26",
  "source": "使用者有權使用的前日計算結果",
  "VAL": 19900,
  "VAH": 20050,
  "PDC": 20000,
  "atr": 400,
  "atrLookback": 10
}
```

sessionDate 為紐約日曆日；目前只接受 CSV 所有棒都在此日的背景。asOf 必須早於 sessionDate。合約以兩欄相等推導 sameContract，不能自行提交 true。I2／高頻需要 VAL／VAH；高 RR 需要 PDC、atr、atrLookback 10。缺少相關數值允許保存，但相應策略的資料條件不成立。未知欄位拒絕。

這是格式與相容性檢查，無法證實來源、授權或指標計算正確。背景會改變匯入資料 id，並隨場次匯出；OHLC hashScope 本身不包含背景。原型策略介面接線仍在開發，目前不能藉此選檔啟用原型教學下單。
