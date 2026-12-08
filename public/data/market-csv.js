export function parseMarketCSV(text, mapping = {}) {
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  if (lines.length < 3) throw Error("至少需要標題與兩根 K 棒。");
  const headers = lines.shift().split(",").map(value => value.trim().toLowerCase());
  const sourceHeaders = [...headers];
  const used = Object.values(mapping).filter(Boolean);
  if (new Set(used).size !== used.length) throw Error("同一來源欄位不能重複映射。");
  for (const [target, source] of Object.entries(mapping)) {
    if (!["timestamp","open","high","low","close","symbol","volume"].includes(target)) throw Error("不支援的映射欄位。");
    if (source && !sourceHeaders.includes(source)) throw Error("來源欄位不存在。");
  }
  const renamed = headers.map(header => Object.keys(mapping).find(target => mapping[target] === header) || header);
  headers.splice(0, headers.length, ...renamed);
  const required = ["timestamp", "open", "high", "low", "close", "symbol"];
  for (const key of required) if (!headers.includes(key)) throw Error("缺少欄位 " + key);
  if (new Set(headers).size !== headers.length) throw Error("欄位名稱重複。");
  const bars = [];
  let gaps = 0;
  for (const [index, line] of lines.entries()) {
    const values = line.split(",").map(value => value.trim());
    if (values.length !== headers.length) throw Error("第 " + (index + 2) + " 列欄位數量不符。");
    const row = Object.fromEntries(headers.map((key, i) => [key, values[i]]));
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:00(?:\.000)?(?:Z|[+-]\d{2}:\d{2})$/.test(row.timestamp)) throw Error("第 " + (index + 2) + " 列時間必須含時區，並對齊分鐘。");
    const dateParts = row.timestamp.slice(0, 19).split(/[-T:]/).map(Number);
    const [year,month,day,hour,minute,second] = dateParts;
    const normalized = new Date(0);
    normalized.setUTCFullYear(year,month-1,day);
    normalized.setUTCHours(hour,minute,second,0);
    if (normalized.getUTCFullYear() !== year || normalized.getUTCMonth() !== month-1 ||
        normalized.getUTCDate() !== day || hour > 23 || minute > 59) throw Error("第 " + (index + 2) + " 列日期無效。");
    const timestamp = Date.parse(row.timestamp);
    if (!Number.isFinite(timestamp)) throw Error("時間無效。");
    const bar = { timestamp, symbol: row.symbol };
    for (const key of ["open", "high", "low", "close"]) {
      if (row[key] === "" || !Number.isFinite(Number(row[key])) || Number(row[key]) <= 0) throw Error("第 " + (index + 2) + " 列價格無效。");
      bar[key] = Number(row[key]);
      if (Math.abs(bar[key] * 4 - Math.round(bar[key] * 4)) > 1e-8) throw Error("NQ／MNQ 價格必須符合 0.25 tick。");
    }
    if (!["NQ", "MNQ"].includes(row.symbol)) throw Error("目前只支援 NQ 或 MNQ，請先確認商品映射。");
    if (bar.high < Math.max(bar.open, bar.close, bar.low) || bar.low > Math.min(bar.open, bar.close, bar.high)) throw Error("第 " + (index + 2) + " 列 OHLC 關係錯誤。");
    if (row.volume !== undefined && row.volume !== "") {
      bar.volume = Number(row.volume);
      if (!Number.isInteger(bar.volume) || bar.volume < 0) throw Error("成交量必須為非負整數。");
    }
    const previous = bars.at(-1);
    if (previous) {
      if (timestamp <= previous.timestamp) throw Error("資料時間重複或未由舊到新排序。");
      if (row.symbol !== previous.symbol) throw Error("同一份檔案需使用相同商品。");
      if (timestamp - previous.timestamp !== 60000) gaps++;
    }
    bars.push(bar);
  }
  return { version: 1, source: "user-file", symbol: bars[0].symbol, bars, warnings: [
    ...(gaps ? ["偵測到 " + gaps + " 個非連續分鐘區段，未補造 K 棒。"] : []),
    ...(bars.some(bar => bar.volume === undefined) ? ["部分成交量缺漏，依賴成交量的策略不可用。"] : []),
    "檔案未提供可驗證的合約換月資訊，前日同合約策略不可用。"
  ] };
}
