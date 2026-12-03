(function(root) {
  function summarize(trades) {
    if (!Array.isArray(trades)) throw Error("交易紀錄格式無效。");
    let wins=0, losses=0, breakeven=0, total=0;
    for (const trade of trades) {
      if (!Number.isFinite(trade.pnl) || !Number.isFinite(trade.comm) || trade.comm < 0) throw Error("交易損益或費用無效。");
      const net=trade.pnl-trade.comm;
      if (net>0) wins++; else if(net<0) losses++; else breakeven++;
      total+=net;
    }
    return {trades:trades.length,wins,losses,breakeven,total,avgNet:trades.length?total/trades.length:null,winRate:trades.length?wins/trades.length:null};
  }
  root.GoodTraderStats={summarize};
})(globalThis);
