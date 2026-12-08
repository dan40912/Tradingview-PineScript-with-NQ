import days from '../history/days.json' with { type: 'json' };
export const historicalDays=days;
export function decodeDay(day){
  const [year,month,date]=day.td.split('-').map(Number);
  const nyHour=Number(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hour:'2-digit',hourCycle:'h23'}).format(new Date(Date.UTC(year,month-1,date,12))));
  const midnight=Date.UTC(year,month-1,date)+(12-nyHour)*3600000;
  return day.bars.map(([minute,o,h,l,c,v])=>({m:midnight/60000+minute,o:day.base+o/4,h:day.base+h/4,l:day.base+l/4,c:day.base+c/4,v}));
}
export const historyCatalog=()=>historicalDays.map(d=>({date:d.td,contract:d.contract,source:d.src,bars:d.bars.length})).reverse();
export async function historyDataset(date){
  const day=historicalDays.find(d=>d.td===date);if(!day)return null;
  const bars=decodeDay(day).map(b=>({timestamp:b.m*60000,open:b.o,high:b.h,low:b.l,close:b.c,volume:b.v}));
  const canonical=JSON.stringify(bars);
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical)))).map(b=>b.toString(16).padStart(2,'0')).join('');
  return{id:'nq-history-'+date+'-'+hash.slice(0,16),date,contract:day.contract,symbol:'NQ',underlyingSymbol:'NQ',source:{type:'historical',name:day.src,contract:day.contract,tradingDate:date,session:'09:30–16:00 America/New_York',datasetVersion:'original-nq-rth-v1'},bars,warnings:[],strategyContext:null};
}
