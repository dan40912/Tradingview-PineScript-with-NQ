import days from '../history/days.json' with { type: 'json' };
export const historicalDays=days;
export function decodeDay(day){
  const [year,month,date]=day.td.split('-').map(Number);
  const nyHour=Number(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'2-digit',hourCycle:'h23'}).format(new Date(Date.UTC(year,month-1,date,12))));
  const midnight=Date.UTC(year,month-1,date)+(12-nyHour)*3600000;
  return day.bars.map(([minute,o,h,l,c,v])=>({m:midnight/60000+minute,o:day.base+o/4,h:day.base+h/4,l:day.base+l/4,c:day.base+c/4,v}));
}
export const historyCatalog=()=>historicalDays.map(d=>({date:d.td,contract:d.contract,source:d.src,bars:d.bars.length})).reverse();
const labels={VAH:'VAH',POC:'POC',VAL:'VAL',PDH:'前日高',PDL:'前日低',PDC:'前日收'};
export const priceLevels=day=>Object.entries(labels).filter(([key])=>Number.isFinite(day?.lv?.[key])).map(([key,label])=>[label,day.lv[key]]);
const sessionMinutes={early:420,default:565,open:570};
export function choosePracticeDay(scenario,excluded){
  const scored=historicalDays.map(day=>{
    const opening=day.bars.filter(bar=>bar[0]>=570&&bar[0]<600);
    const rth=day.bars.filter(bar=>bar[0]>=570);
    const range=Math.max(...rth.map(b=>b[2]))-Math.min(...rth.map(b=>b[3]));
    const move=rth.at(-1)[4]-rth[0][1];
    const score=scenario==='opening' ? Math.max(...opening.map(b=>b[2]))-Math.min(...opening.map(b=>b[3])) :
      scenario==='range' ? 1-Math.abs(move)/Math.max(1,range) : -move;
    return {day,score};
  });
  const pool=['opening','range','daily'].includes(scenario) ? scored.sort((a,b)=>b.score-a.score).slice(0,40).map(item=>item.day) : historicalDays;
  const available=pool.filter(day=>!excluded.includes(day.td));
  const choices=available.length ? available : pool;
  return choices[crypto.getRandomValues(new Uint32Array(1))[0]%choices.length].td;
}
export async function historyDataset(date,start='open'){
  const day=historicalDays.find(d=>d.td===date);if(!day)return null;
  const startMinute=sessionMinutes[start]??sessionMinutes.default;
  const decoded=decodeDay(day);
  const startIndex=day.bars.findIndex(bar=>bar[0]>=startMinute);
  const bars=decoded.slice(startIndex).map(b=>({timestamp:b.m*60000,open:b.o,high:b.h,low:b.l,close:b.c,volume:b.v}));
  const canonical=JSON.stringify(bars);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical)))).map(b=>b.toString(16).padStart(2,'0')).join('');
  return{id:'nq-history-'+date+'-'+hash.slice(0,16),date,levels:priceLevels(day),contextBars:decoded.slice(0,startIndex),contract:day.contract,symbol:'NQ',underlyingSymbol:'NQ',source:{type:'historical',name:day.src,contract:day.contract,tradingDate:date,session:{early:'07:00',default:'09:25',open:'09:30'}[start]+'–16:00 America/New_York',datasetVersion:'original-nq-v2'},bars,warnings:[],strategyContext:null};
}
