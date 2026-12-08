const $=id=>document.getElementById(id),money=n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(n);
const exchangeClock=new Intl.DateTimeFormat("en-GB",{timeZone:"America/New_York",hour:"2-digit",minute:"2-digit"});
let current=null,inFlight=false,stopped=false,lastBar=-1,lastRound=null,connected=false;
const notice=text=>{$('notice').textContent=text;};
function row(values){const tr=document.createElement('tr');for(const value of values){const td=document.createElement('td');td.textContent=value;tr.append(td);}return tr;}
function selected(){return current?.accounts.find(a=>a.lane===$('lane').value&&!a.blownAt)||current?.accounts.filter(a=>a.lane===$('lane').value).at(-1);}
function accountView(){
  const a=selected(),manual=$('lane').value==='exam',inRound=!!a?.position;
  $('orderPanel').disabled=!connected||!manual||!inRound||!!a.blownAt||current?.round?.status!=='live';$('orderPanel').inert=!manual;
  $('join').disabled=!connected||!current?.me?.nickname||!current.round||current.round.bar>=current.rules.lateJoinBars;
  $('account').textContent=a?`${a.blownAt?'已爆倉 · 可重開帳戶':'帳戶有效'} · 累計 ${money(a.profit+(inRound&&current.round.status!=='finished'?a.dayPnl:0))}${inRound?' · 本場 '+money(a.dayPnl)+' · 部位 '+a.position.qty+' 口':''}`:'此模式尚未開戶';
  $('decisions').replaceChildren();for(const d of a?.decisions||[]){const li=document.createElement('li');li.textContent=`第 ${d.bar} 根：${{wait:'觀望',long:'做多',short:'做空'}[d.action]} · 信心 ${d.confidence} · ${d.reason}${d.tpPoints?' · TP '+d.tpPoints+'／SL '+d.slPoints+' 點':''}${d.execution?.reason?' · '+d.execution.reason:''}`;const ul=document.createElement('ul');for(const c of d.checks||[]){const item=document.createElement('li');item.textContent=`${c.ok?'符合':'未符合'}：${c.label} ${c.detail||''}`;ul.append(item);}li.append(ul);$('decisions').append(li);}
}
function ranking(){const list=current?.leaderboard.filter(a=>!$('filter').value||a.lane===$('filter').value)||[];$('ranking').replaceChildren(...list.map(a=>row([a.rank,a.label,money(a.profit),a.tradingDays])));if(!list.length){const tr=row(['目前沒有未爆倉的參賽帳戶']);tr.firstChild.colSpan=4;$('ranking').append(tr);}}
const marketChart=GoodTraderChart.create($('chart'));
function chart(){
  const round=current.round;
  if(!round)return;
  if(lastBar!==round.bar||lastRound!==round.id){
    lastBar=round.bar;lastRound=round.id;
    $('bars').replaceChildren(...round.bars.map(bar=>row([exchangeClock.format(new Date(bar.m*60000)),bar.o,bar.h,bar.l,bar.c])));
  }
  const account=selected();
  marketChart.update({id:round.id,bars:round.bars,price:round.open??round.bars.at(-1)?.c,
    position:account?.position,fills:account?.fills,levels:round.levels,revealDate:round.status==='finished'});
}
function render(data){current=data;connected=true;$('connection').textContent='已連線 · 全站排名每秒更新 · '+new Date(data.serverTime).toLocaleTimeString('zh-TW');$('login').hidden=!!data.me;$('logout').hidden=!data.me;$('nicknameForm').hidden=!data.me;if(document.activeElement!==$('nickname'))$('nickname').value=data.me?.nickname||'';if(!$('lane').options.length)for(const [key,label]of Object.entries(data.lanes)){for(const id of ['lane','filter']){const o=document.createElement('option');o.value=key;o.textContent=label;$(id).append(o);}}$('season').textContent='Good Trader DEMO 賽季';const r=data.round;$('marketSource').textContent=r?.market?.tradingDate?`歷史交易日 ${r.market.tradingDate} · 原始合約 ${r.market.contract} · ${r.market.source} · NQ 歷史價格；選 MNQ 時依 MNQ 規格模擬損益`:r?.market?.type==='historical'?'真實 NQ 歷史行情 · 賽後公開日期與合約':'等待歷史行情';$('round').textContent=r?`${{scheduled:'等待開場',live:'比賽進行中',finished:'已結束'}[r.status]} · ${r.bar}／${r.total} 根 · 開場 ${new Date(r.startsAt).toLocaleString('zh-TW',{timeZone:'Asia/Taipei'})}（台北）`:'等待場次';$('replay').hidden=!data.lastRoundId;if(data.lastRoundId){$('replay').href='/api/rounds/'+data.lastRoundId+'/replay';$('replay').target='_blank';}ranking();accountView();chart();}
async function request(input){const response=await fetch(input?'/api/command':'/api/state',{cache:'no-store',signal:AbortSignal.timeout(10000),...(input?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)}:{})});const data=await response.json();if(!response.ok)throw Error(data.error||'連線失敗');return data;}
async function refresh(){if(inFlight||stopped)return;inFlight=true;try{render(await request());}catch(e){connected=false;$('connection').textContent='連線中斷 · 排名暫停更新，正在重試';notice(e.message);accountView();}finally{inFlight=false;}}
async function command(input){while(inFlight)await new Promise(resolve=>setTimeout(resolve,50));inFlight=true;try{const data=await request(input);render(data);notice('伺服器已保存操作');return data;}catch(e){notice(e.message);}finally{inFlight=false;}}
$('nicknameForm').onsubmit=e=>{e.preventDefault();void command({type:'nickname',nickname:$('nickname').value});};
$('join').onclick=async()=>{const lane=$('lane').value,data=await command({type:'account.join',lane});if(data)await command({type:'round.join',accountId:data.result.accountId,roundId:data.round.id,instrument:$('instrument').value});};
function trade(type,side){const a=selected();if(!a)return;const input={type,accountId:a.id,clientOrderId:crypto.randomUUID()};if(type==='order.place')Object.assign(input,{side,orderType:$('orderType').value,qty:Number($('qty').value),price:Number($('price').value),tpPoints:Number($('tp').value),slPoints:Number($('sl').value)});void command(input);}
$('buy').onclick=()=>trade('order.place',1);$('sell').onclick=()=>trade('order.place',-1);$('flatten').onclick=()=>trade('position.flatten');$('cancel').onclick=()=>trade('order.cancel');$('lane').onchange=()=>{accountView();chart();};$('filter').onchange=ranking;
document.addEventListener('visibilitychange',()=>{if(!document.hidden)void refresh();});window.addEventListener('pagehide',()=>{stopped=true;});window.addEventListener('pageshow',()=>{stopped=false;void refresh();});
await refresh();setInterval(refresh,1000);
