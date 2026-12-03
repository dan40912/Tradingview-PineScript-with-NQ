globalThis.GoodTraderStrategy = {
  validate(rule) {
    const allowed = ["version","model","name","count","tp","sl","author","source","license","revision","instruments"];
    if (!rule || typeof rule !== "object" || Array.isArray(rule)) throw Error("策略格式無效。");
    const unknown = Object.keys(rule).filter(key=>!allowed.includes(key));
    if (unknown.length) throw Error("不支援的策略欄位：" + unknown.join("、"));
    if (rule.version !== 1 || rule.model !== "consecutive-candles" || typeof rule.name !== "string" || !rule.name.trim() || rule.name.length > 80) throw Error("策略格式無效。");
    if (!Number.isInteger(rule.count) || rule.count < 2 || rule.count > 10) throw Error("確認根數需為 2 至 10。");
    if ([rule.tp,rule.sl].some(v=>!Number.isFinite(v)||v<=0||v>100||Math.abs(v*4-Math.round(v*4))>1e-8)) throw Error("TP／SL 需為 0.25 至 100 點且符合 tick。");
    const result = Object.fromEntries(["version","model","name","count","tp","sl"].map(key=>[key,rule[key]]));
    for (const key of ["author","source","license","revision"]) {
      if (rule[key] !== undefined && (typeof rule[key] !== "string" || rule[key].length > 300)) throw Error("策略來源欄位無效：" + key);
      result[key] = rule[key]?.trim() || "未提供";
    }
    if (rule.instruments !== undefined && (!Array.isArray(rule.instruments) || !rule.instruments.length || rule.instruments.some(v=>!["NQ","MNQ"].includes(v)))) throw Error("策略商品僅支援 NQ／MNQ。");
    result.instruments = [...new Set(rule.instruments || ["NQ","MNQ"])];
    return result;
  }
};
