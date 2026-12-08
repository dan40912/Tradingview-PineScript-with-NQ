(() => {
  const get = id => document.getElementById(id);
  const clock = new Intl.DateTimeFormat('en-GB',{timeZone:'America/New_York',hour:'2-digit',minute:'2-digit'});
  const time = minute => clock.format(new Date(minute*60000))+' ET';
  const price = new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  const tone = value => value < 0 ? 'loss' : value > 0 ? 'gain' : '';
  function button(label,action){
    const element=document.createElement('button');
    element.type='button';element.textContent=label;element.onclick=action;
    return element;
  }
  function tradeDetails(state, checkpoints, notes){
    const byOrder=new Map(checkpoints.filter(point=>point.orderId!=null).map(point=>[point.orderId,point]));
    const byFillCount=new Map(checkpoints.filter(point=>point.orderId==null&&point.state?.fills).map(point=>[point.state.fills.length,point]));
    let position=0, entryCheckpoint=null, closedIndex=0;
    const rows=[];
    const openingFills=[];
    for(const [index,fill] of state.fills.entries()){
      const before=position;
      position+=fill.side*fill.qty;
      const info=notes[fill.id];
      if(before && Math.sign(before)!==fill.side){
        const trade=state.closed[closedIndex++];
        if(trade){
          const brackets=info ? {tp:info.tp,sl:info.sl} :
            trade.why==='止盈' ? {tp:trade.exit} : trade.why==='止損' ? {sl:trade.exit} : null;
          rows.push({...trade, checkpoint:entryCheckpoint, brackets, exitFillId:fill.id});
        }
      }
      if(position && Math.sign(position)!==Math.sign(before)){
        entryCheckpoint=byOrder.get(info?.orderId) ?? byFillCount.get(index);
      }
      const added=before && Math.sign(before)===Math.sign(position) && Math.abs(position)>Math.abs(before);
      if (added || (position && Math.sign(position)!==Math.sign(before))) {
        openingFills.push({id:fill.id,stop:info?.entrySl,added});
      }
    }
    return {rows, openingFills};
  }
  function create({money,retry}){
    const root=get('review');
    const chart=GoodTraderChart.create(get('reviewChart'));
    function clearFocus(){
      root.querySelector('[aria-current="true"]')?.removeAttribute('aria-current');
      get('reviewFocus').textContent=get('reviewFocus').dataset.overview || '整日行情';
    }
    function render({id,state,points,notes,bars,levels,date,contract,decisions,dailyLimit}){
      const {rows,openingFills}=tradeDetails(state,points,notes);
      const stats=GoodTraderStats.summarize(state.closed);
      root.hidden=false;
      get('reviewDate').textContent=date ? date+' · '+contract : '使用者自帶行情';
      get('summary').textContent=money(stats.total);
      get('summary').className=tone(stats.total);
      get('statistics').replaceChildren(...[
        ['交易筆數',stats.trades+' 筆'],
        ['勝／負',stats.wins+'／'+stats.losses+(stats.breakeven?' · 和 '+stats.breakeven:'')],
        ['勝率',stats.trades?(stats.winRate*100).toFixed(1)+'%':'—'],
        ['扣費後每筆',stats.trades?money(stats.avgNet):'—'],
        ['帳戶淨值','—','reviewEquity'],
        ['名次變化','—','reviewRank']
      ].map(([name,value,key])=>{
        const item=document.createElement('div');
        const title=document.createElement('dt');title.textContent=name;
        const data=document.createElement('dd');data.textContent=value;
        if(key)data.id=key;
        item.append(title,data);
        return item;
      }));
      get('reviewFocus').dataset.overview='整日行情 · '+bars.length+' 根 · '+rows.length+' 筆交易';
      clearFocus();
      const marks=rows.flatMap(trade=>[
        {tradeId:trade.id,t:trade.tIn,price:trade.entry,side:trade.side},
        {tradeId:trade.id,t:trade.tOut,price:trade.exit,side:-trade.side}
      ]);
      chart.update({id,bars,levels,revealDate:true,review:true,trades:rows,fills:marks,resetFocus:clearFocus});
      const tradeBody=get('trades');
      get('reviewEmpty').hidden=rows.length>0;
      tradeBody.parentElement.hidden=rows.length===0;
      tradeBody.replaceChildren(...rows.map((trade,index)=>{
        const row=document.createElement('tr');
        row.setAttribute('role','row');
        const actionCell=document.createElement('td');
        actionCell.setAttribute('role','cell');
        actionCell.dataset.label='複盤';
        const actions=document.createElement('div');
        actions.className='review-row-actions';
        const focus=(label,minute)=>{
          clearFocus();
          row.setAttribute('aria-current','true');
          get('reviewFocus').textContent='第 '+(index+1)+' 筆 · '+label+' · '+time(minute);
          chart.focus(minute,trade.id);
          get('reviewFocus').focus({preventScroll:true});
          get('reviewChartPanel').scrollIntoView({block:'start'});
        };
        const retryTrade=button('從這筆進場前重練',()=>retry(trade.checkpoint));
        retryTrade.dataset.reviewRetry="";
        retryTrade.disabled=!trade.checkpoint;
        if(!trade.checkpoint)retryTrade.title='這筆舊紀錄未保存進場前的狀態';
        actions.append(button('看進場',()=>focus('進場',trade.tIn)),button('看出場',()=>focus('出場',trade.tOut)),retryTrade);
        actionCell.append(actions);
        const net=trade.pnl-trade.comm;
        const reason=trade.why.includes('每日')?'日損':trade.why==='練習結算'?'結算':(['止盈','止損'].includes(trade.why)?trade.why:'手動');
        for(const [label,value,kind] of [
          ['#',index+1],['方向',trade.side>0?'多':'空'],['進場時間',time(trade.tIn)],['進場價',price.format(trade.entry)],
          ['出場時間',time(trade.tOut)],['出場價',price.format(trade.exit)],['出場原因',reason],['淨損益',money(net),tone(net)]
        ]){
          const cell=document.createElement('td');
          cell.setAttribute('role','cell');cell.dataset.label=label;
          cell.textContent=value;if(kind)cell.className=kind;
          if(label==='淨損益')cell.dataset.net=String(net);
          row.append(cell);
        }
        row.append(actionCell);
        return row;
      }));
      let priorLosses=0, addedAfterLosses=false, exitIndex=0;
      const closes=rows;
      for(const fill of openingFills){
        while(exitIndex<closes.length&&closes[exitIndex].exitFillId<fill.id){
          const trade=closes[exitIndex++];
          priorLosses=trade.pnl-trade.comm<0?priorLosses+1:0;
        }
        if(priorLosses>=2 && fill.added)addedAfterLosses=true;
      }
      const stops=openingFills.filter(fill=>Number.isFinite(fill.stop)).length;
      const stopsKnown=openingFills.every(fill=>fill.stop!==undefined);
      const reviewItems=[
        '設定止損 · '+(!openingFills.length?'本場無進場':!stopsKnown?'部分舊紀錄沒有保存止損':stops+'／'+openingFills.length+' 次進場或加碼有止損'),
        '單日虧損上限 · '+(state.locked||stats.total<=-dailyLimit?'已觸及':'未觸及')+' '+money(dailyLimit),
        '連續虧損後加碼 · '+(addedAfterLosses?'有':'無')
      ];
      get('assessment').replaceChildren(...reviewItems.map(text=>{
        const li=document.createElement('li');li.textContent=text;return li;
      }));
      get('reviewDetails').hidden=!decisions.length;
      get('aiReview').replaceChildren(...decisions.map(item=>{
        const li=document.createElement('li');li.textContent='第 '+(item.cursor+1)+' 根 · '+item.decision.reason;return li;
      }));
    }
    return {render};
  }
  globalThis.GoodTraderReview={create};
})();
