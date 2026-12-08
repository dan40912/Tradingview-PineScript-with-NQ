const params=new URLSearchParams(location.search),scenario=params.get('scenario')||'history';
const isHistory=scenario==='history';
document.getElementById('historyControls').hidden=!isHistory;
function navigate(key,value){const url=new URL(location.href);url.searchParams.set('scenario','history');url.searchParams.set(key,value);location.href=url.href;}
try{
  if(isHistory){
    const response=await fetch('/api/history/catalog');if(!response.ok)throw Error('無法讀取歷史交易日');
    const days=await response.json();if(!days.length)throw Error('沒有歷史資料');
    const chosen=params.get('day')||days[0].date;
    if(!days.some(d=>d.date===chosen))throw Error('找不到指定的歷史交易日');
    const select=document.getElementById('historyDay');
    for(const day of days){const option=document.createElement('option');option.value=day.date;option.textContent=day.date+' · '+day.contract;select.append(option);}select.value=chosen;select.onchange=()=>navigate('day',select.value);
    const inst=params.get('instrument')||'NQ';if(!['NQ','MNQ'].includes(inst))throw Error('商品不支援');
    document.getElementById('historyInstrument').value=inst;document.getElementById('historyInstrument').onchange=e=>navigate('instrument',e.target.value);
    const result=await fetch('/api/history/day?date='+encodeURIComponent(chosen));if(!result.ok)throw Error('無法讀取歷史行情');
    const data=await result.json();data.symbol=inst;data.id+='-'+inst;
    if(inst==='MNQ')data.warnings.push('使用真實 NQ 歷史價格，以 MNQ 點值與手續費模擬，並非 MNQ 原始行情。');
    globalThis.GoodTraderHistorical=data;
    document.getElementById('historySource').textContent=`真實 NQ 歷史行情 · ${data.date} · ${data.contract} · ${data.source.name} · 紐約 09:30–16:00 · ${data.bars.length} 根${inst==='MNQ'?' · 以 MNQ 規格模擬損益':''}`;
  }
  const script=document.createElement('script');script.src='/replay/replay.js';document.body.append(script);
}catch(error){
  document.getElementById('historySource').textContent='歷史行情載入失敗：'+error.message+'。請重新整理；未改用合成行情。';
  for(const button of document.querySelectorAll('button'))button.disabled=true;
}
