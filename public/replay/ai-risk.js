const limits=Object.freeze({version:"ai-exits-v1",minPoints:0.25,maxStopPoints:160,maxTargetPoints:320,minRewardRisk:0.35,tickSize:0.25});
globalThis.GoodTraderAIRisk = {
  limits,
  validate(value,instrument,remainingRisk) {
    const {tpPoints,slPoints}=value || {};
    if(!["NQ","MNQ"].includes(instrument) || !Number.isFinite(remainingRisk) || remainingRisk<0) return {ok:false,reason:"商品或剩餘風險不明。"};
    if(![tpPoints,slPoints].every(v=>Number.isFinite(v)&&v>=limits.minPoints&&Math.abs(v*4-Math.round(v*4))<1e-8) || slPoints>limits.maxStopPoints || tpPoints>limits.maxTargetPoints || tpPoints/slPoints<limits.minRewardRisk) return {ok:false,reason:"AI TP／SL 超出程式範圍、tick 或最低風報比。"};
    const risk=slPoints*(instrument==="NQ"?20:2)+(instrument==="NQ"?4.5:1.5);
    return risk<=remainingRisk ? {ok:true,risk,tpPoints,slPoints} : {ok:false,risk,reason:"AI 止損含費超出剩餘日損額度。"};
  }
};
