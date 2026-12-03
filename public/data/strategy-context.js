export function validateStrategyContext(value, bars) {
  const fields=["version","sessionDate","contract","previousContract","source","asOf","VAL","VAH","PDC","atr","atrLookback"];
  if (!value || value.version!==1 || Object.keys(value).some(key=>!fields.includes(key))) throw Error("教學背景格式或欄位不支援。");
  for (const key of ["contract","previousContract","source"]) if (typeof value[key]!=="string" || !value[key].trim() || value[key].length>200) throw Error("缺少背景來源或合約："+key);
  for (const key of ["sessionDate","asOf"]) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value[key]) || !Number.isFinite(Date.parse(value[key])) || new Date(value[key]).toISOString().slice(0,10)!==value[key]) throw Error("背景日期無效。");
  }
  if (value.asOf>=value.sessionDate) throw Error("背景資料必須在本交易日前取得。");
  const date=new Intl.DateTimeFormat("en-CA",{timeZone:"America/New_York",year:"numeric",month:"2-digit",day:"2-digit"});
  if (!bars.length || bars.some(bar=>date.format(new Date(bar.timestamp))!==value.sessionDate)) throw Error("背景僅適用一個紐約日曆日，需與 CSV 相符。");
  const result=Object.fromEntries(fields.filter(key=>value[key]!==undefined).map(key=>[key,value[key]]));
  for (const key of ["VAL","VAH","PDC","atr"]) if (value[key]!==undefined && (!Number.isFinite(value[key]) || value[key]<=0)) throw Error("背景數值無效："+key);
  if ((value.VAL!==undefined || value.VAH!==undefined) && !(value.VAL<value.VAH)) throw Error("價值區需 VAL 小於 VAH。");
  if (value.atr!==undefined && value.atrLookback!==10) throw Error("原型 ATR 必須明確使用前十個交易日。");
  result.sameContract=value.contract===value.previousContract;
  result.verification="user-declared-unverified";
  return result;
}

export function strategyAvailability(context) {
  const common=context?.sameContract===true;
  const i2=common && Number.isFinite(context.VAL) && Number.isFinite(context.VAH) && context.VAL<context.VAH;
  const rr=common && context.PDC>0 && context.atr>0 && context.atrLookback===10;
  return {i2:!!i2,hf:!!i2,rr:!!rr};
}
