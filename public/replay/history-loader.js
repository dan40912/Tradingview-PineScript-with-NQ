const params=new URLSearchParams(location.search);
const requested=params.get('scenario');
const scenario=['history','opening','range','daily','import'].includes(requested)?requested:'history';
const controls=document.getElementById('historyControls');
controls.hidden=scenario==='import';
document.getElementById('historyDetails').hidden=controls.hidden;
const source=document.getElementById('historySource');
try{
  if(scenario!=='import'){
    const start=['early','open'].includes(params.get('start'))?params.get('start'):'default';
    const instrument=params.get('instrument')==='MNQ'?'MNQ':'NQ';
    const slot='goodTrader.history.session.'+[scenario,start,params.get('mode')||'exam'].join('.');
    const recentKey='goodTrader.history.recent.'+scenario;
    let data;
    try{data=JSON.parse(sessionStorage.getItem(slot));}catch{}
    if(!data?.bars?.length){
      let recent=[];
      try{recent=JSON.parse(localStorage.getItem(recentKey))||[];}catch{}
      const query=new URLSearchParams({scenario,start,exclude:recent.join(',')});
      const response=await fetch('/api/history/practice?'+query);
      if(!response.ok)throw Error('無法讀取歷史行情');
      data=await response.json();
      try{
        sessionStorage.setItem(slot,JSON.stringify(data));
        if(recent.includes(data.date))recent=[];
        localStorage.setItem(recentKey,JSON.stringify([...recent,data.date]));
      }catch{}
    }
    function bind(id,key,value){
      const select=document.getElementById(id);
      select.value=value;
      select.onchange=()=>{
        const url=new URL(location.href);
        url.searchParams.set(key,select.value);
        location.href=url;
      };
    }
    bind('historyStart','start',start);
    bind('historyInstrument','instrument',instrument);
    document.getElementById('newHistory').onclick=()=>{
      sessionStorage.removeItem(slot);
      location.reload();
    };
    data.symbol=instrument;
    data.id+='-'+instrument;
    if(instrument==='MNQ')data.warnings.push('使用 NQ 歷史價格，以 MNQ 點值與手續費模擬。');
    globalThis.GoodTraderHistorical=data;
    source.textContent='真實 NQ 歷史行情 · 結算後揭曉日期與合約'+(instrument==='MNQ'?' · 以 MNQ 規格模擬損益':'');
  }else{
    source.textContent='使用者自帶行情';
  }
  globalThis.GoodTraderExternalAI=false;
  if(['localhost','127.0.0.1','[::1]'].includes(location.hostname)&&
     (params.get('engine')==='external'||params.get('mode')==='ai')){
    try{
      const response=await fetch('/api/ai/health',{signal:AbortSignal.timeout(2000)});
      if(response.ok){const data=await response.json();globalThis.GoodTraderExternalAI=!!(data.provider&&data.model);}
    }catch{}
  }
  document.getElementById('externalAvailability').hidden=params.get('mode')!=='ai'||globalThis.GoodTraderExternalAI;
  const script=document.createElement('script');
  script.src='/replay/replay.js';
  document.body.append(script);
}catch(error){
  source.textContent='歷史行情載入失敗：'+error.message+'。請重新整理再試。';
  for(const button of document.querySelectorAll('main button'))button.disabled=true;
}
