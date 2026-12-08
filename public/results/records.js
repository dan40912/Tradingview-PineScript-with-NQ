import "../replay/stats.js";
const canonical=value=>Array.isArray(value)?value.map(canonical):value && typeof value==="object"?Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonical(value[key])])):value;
export const fingerprint=value=>JSON.stringify(canonical(value));
export function validateRecord(record) {
  if (record?.type!=="good-trader-session" || record.version!==1 || record.ended!==true || !/^[a-f0-9-]{36}$/i.test(record.sessionId || "")) throw Error("需匯入已結算的新版本場次紀錄。");
  if (!["exam","teach","ai"].includes(record.mode) || !["synthetic","user-file","historical"].includes(record.dataset?.source?.type) || !/^[a-f0-9]{64}$/i.test(record.dataset?.hash || "")) throw Error("缺少可比較的模式或行情來源。");
  const dataset=record.dataset;
  if (!Number.isInteger(dataset.barCount) || dataset.barCount<1 || !Number.isFinite(dataset.firstBar) || !Number.isFinite(dataset.lastBar) || dataset.lastBar<dataset.firstBar || !["scenario-minute","unix-minute-utc"].includes(dataset.timeBasis)) throw Error("行情期間或筆數資訊不足。");
  if (!["NQ","MNQ"].includes(record.instrument) || record.dataset.instrument?.symbol!==record.instrument) throw Error("商品資訊不一致。");
  const sim=record.simulation;
  const variable=record.mode==="exam" && sim?.quantity==="variable";
  if (sim?.version!==1 || (!variable && sim.quantity!==1) || !Number.isFinite(sim.dailyLimit) || sim.dailyLimit<=0 || !Number.isFinite(sim.commissionPerSide) || sim.commissionPerSide<0) throw Error("模擬成本或風控設定不足。");
  if (!Array.isArray(record.closed) || record.closed.length>10000) throw Error("成交紀錄無效或過多。");
  GoodTraderStats.summarize(record.closed);
  if(record.closed.some(trade=>trade.inst!==record.instrument || (!Number.isSafeInteger(trade.qty) || trade.qty<1 || (!variable && trade.qty!==1)) || Math.abs(trade.comm-sim.commissionPerSide*2*trade.qty)>1e-8)) throw Error("成交商品、口數或費用與本局設定不符。");
  if (!Array.isArray(record.aiDecisions) || record.aiDecisions.length>10000) throw Error("AI 判斷紀錄不足。");
  return record;
}
export function compareRecords(records) {
  const groups=new Map(),seen=new Map();
  for(const record of records) {
    validateRecord(record);
    const existing=seen.get(record.sessionId),signature=fingerprint(record);
    if (existing!==undefined) {if(existing!==signature) throw Error("相同場次 ID 內容衝突。");continue;}
    seen.set(record.sessionId,signature);
    const condition={datasetHash:record.dataset.hash,source:record.dataset.source,instrument:record.dataset.instrument,simulation:record.simulation,strategyContext:record.strategyContext || null};
    const key=fingerprint(condition);
    if (!groups.has(key)) groups.set(key,{condition,dataset:record.dataset,rows:new Map()});
    const models=record.mode==="ai"?[...new Set(record.aiDecisions.map(d=>fingerprint({provider:d.meta?.provider || "unknown",model:d.meta?.model || "unknown",effort:d.meta?.effort || "unknown",prompt:d.meta?.promptVersion || "unknown"})))].sort():[];
    const strategy=record.legacyStrategy?{key:record.legacyStrategy.key,version:record.legacyStrategy.sourceCommit,rule:record.legacyStrategy.rule}:record.rule;
    const rowKey=fingerprint({mode:record.mode,strategy,models,repeat:!!record.repeat});
    const rows=groups.get(key).rows;
    if(!rows.has(rowKey)) rows.set(rowKey,{mode:record.mode,strategy,models,repeat:!!record.repeat,sessions:0,closed:[]});
    const row=rows.get(rowKey);row.sessions++;row.closed.push(...record.closed);
  }
  return [...groups.values()].map(group=>({...group,rows:[...group.rows.values()].map(row=>({...row,statistics:GoodTraderStats.summarize(row.closed)}))}));
}
