(function(root) {
  const LANES = {exam:"手動交易", teach:"教練示範", "ai-auto":"AI自動選擇", "ai-trend":"AI趨勢跟隨", "ai-reversion":"AI區間反轉", "ai-breakout":"AI突破追價", "ai-external":"AI外部模型"};
  const PLAYER_MAX = 16;
  // 名字：去頭尾空白，1～16 字，不可含控制字元或 < >。
  function cleanPlayer(value) {
    if (typeof value !== "string" || /[\u0000-\u001f\u007f]/.test(value)) return null;
    const name = typeof value === "string" ? value.normalize("NFC").trim().replace(/\s+/g, " ") : "";
    if (!name || [...name].length > PLAYER_MAX || /[\u0000-\u001f\u007f<>]/.test(name)) return null;
    return name;
  }
  const laneLabel = lane => LANES[lane] || lane;
  const accountLabel = account => account.player + "-" + laneLabel(account.lane);
  const START_BALANCE=50000, DAILY_LOSS=3000;
  const isBlown=pnl=>pnl<=-DAILY_LOSS;
  const timestamp=value=>typeof value==="number"?value:Date.parse(value);
  const compareAccounts=(a,b)=>b.profit-a.profit||b.tradingDays-a.tradingDays||timestamp(a.createdAt)-timestamp(b.createdAt)||a.id.localeCompare(b.id);
  root.GoodTraderContestRules={LANES,PLAYER_MAX,cleanPlayer,laneLabel,accountLabel,START_BALANCE,DAILY_LOSS,isBlown,compareAccounts};
})(globalThis);
