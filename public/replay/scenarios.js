globalThis.GoodTraderScenarios = {
  opening: { title:"開盤追價練習", question:"進場當下還能接受原定止損嗎？", price:i=>20000+Math.sin(i*0.35)*8+i*0.15 },
  range: { title:"區間假突破練習", question:"進場前少了哪一項確認條件？", price:i=>20000+Math.sin(i*0.4)*5+(i>=20&&i<25?(i-19)*2:0) },
  daily: { title:"日損停手練習", question:"哪一次新增曝險超出了你的計畫？", price:i=>20000-i*0.8+Math.sin(i*0.8)*3 }
};
globalThis.GoodTraderSyntheticBars = id => Array.from({length:60},(_,i)=>{
  const scenario=GoodTraderScenarios[id];
  const o=Math.round(scenario.price(i)*4)/4,c=Math.round(scenario.price(i+1)*4)/4;
  return {m:570+i,o,h:Math.max(o,c)+1.5,l:Math.min(o,c)-1.5,c};
});
