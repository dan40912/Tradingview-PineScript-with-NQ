globalThis.GoodTraderContracts = {
  instrument(symbol) {
    if (!["NQ","MNQ"].includes(symbol)) throw Error("未知商品規格。");
    return {symbol,tickSize:0.25,pointValue:symbol==="NQ"?20:2,currency:"USD",exchangeTimezone:"America/New_York",contract:null,tradingSession:null};
  },
  async dataset({id,bars,instrument,source,warnings=[]}) {
    const canonical=JSON.stringify(bars.map(({m,o,h,l,c})=>({m,o,h,l,c})));
    const digest=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(canonical));
    const hash=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
    return {version:1,id,hash,hashScope:"normalized-one-minute-ohlc",source,
      intervalMinutes:1,instrument:{...this.instrument(instrument),contract:source.contract||null,tradingSession:source.session||null},
      timeBasis:source.type==="synthetic"?"scenario-minute":"unix-minute-utc",
      firstBar:bars[0]?.m ?? null,lastBar:bars.at(-1)?.m ?? null,barCount:bars.length,
      warnings:[...warnings]};
  }
};
