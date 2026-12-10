(function(){
  const originalCreate=ExamSim.create;
  ExamSim.create=function(options){
    const accounts=Object.fromEntries(["NQ","MNQ"].map(inst=>[inst,originalCreate({...options,inst,maxLoss:Infinity})]));
    let selected=options.inst, limit=options.maxLoss, locked=false, reason="", peak=0, drawdown=0;
    const sum=key=>Object.values(accounts).reduce((total,account)=>total+account.S[key],0);
    const merged=key=>Object.values(accounts).flatMap(account=>account.S[key]).sort((a,b)=>(a.t??a.tOut??0)-(b.t??b.tOut??0));
    const selectedAccount=()=>accounts[selected];
    const state=new Proxy({},{
      get(_,key){
        if(key==="inst")return selected;
        if(key==="maxLoss")return limit;
        if(key==="locked")return locked;
        if(key==="lockReason")return reason;
        if(key==="peak")return peak;
        if(key==="maxDD")return drawdown;
        if(key==="realized"||key==="commPaid")return sum(key);
        if(["fills","closed","events"].includes(key))return merged(key);
        if(key==="portfolio")return Object.fromEntries(Object.entries(accounts).map(([inst,a])=>[inst,a.S]));
        return selectedAccount().S[key];
      },
      set(_,key,value){
        if(key==="portfolio"){for(const inst of ["NQ","MNQ"])Object.assign(accounts[inst].S,value[inst],{maxLoss:Infinity});return true;}
        if(key==="inst"){selected=value;return true;}
        if(key==="maxLoss"){limit=value;return true;}
        if(key==="locked"){locked=value;return true;}
        if(key==="lockReason"){reason=value;return true;}
        if(key==="peak"){peak=value;return true;}
        if(key==="maxDD"){drawdown=value;return true;}
        if(["fills","closed","events"].includes(key)){for(const a of Object.values(accounts))a.S[key]=value.filter(item=>item.inst===a.S.inst || (key==="events"&&!item.inst&&a.S.inst===selected));return true;}
        if(key==="realized"||key==="commPaid"){selectedAccount().S[key]=value;return true;}
        selectedAccount().S[key]=value;return true;
      },
      ownKeys(){return [...new Set([...Object.keys(selectedAccount().S),"portfolio"])];},
      getOwnPropertyDescriptor(){return {enumerable:true,configurable:true};}
    });
    const api={S:state,unrealized:()=>Object.values(accounts).reduce((n,a)=>n+a.unrealized(),0),dayPnl:()=>sum("realized")-sum("commPaid")+api.unrealized(),
      setInst(inst){if(!accounts[inst])return false;selected=inst;return true;},
      setMaxLoss(value){limit=value;},
      tick(price,time,gap){
        for(const a of Object.values(accounts))a.tick(price,time,gap);
        checkRisk();
      },
      flatten(why,inst){if(inst && accounts[inst])accounts[inst].flatten(why || "平倉");else for(const a of Object.values(accounts))a.flatten(why || "全帳戶平倉");checkRisk();},
      addEvent(event,inst){const target=inst && accounts[inst] ? accounts[inst] : selectedAccount();target.S.events.push({...event,inst:target.S.inst});return true;},
      addEvents(events){for(const event of events || [])api.addEvent(event,event.inst);return true;},
      cancelAll(){for(const a of Object.values(accounts))a.cancelAll();}
    };
    function checkRisk(){
      const pnl=api.dayPnl();
      peak=Math.max(peak,pnl);
      drawdown=Math.max(drawdown,peak-pnl);
      if(locked || pnl>-limit)return;
      locked=true;
      reason="觸及帳戶每日虧損上限，所有商品已平倉。";
      api.flatten("每日虧損上限");
      for(const account of Object.values(accounts)){
        account.S.locked=true;
        account.S.lockReason=reason;
      }
    }
    for(const method of ["place","reverse","setBracket","setTP","setSL","modify","cancel","bid","ask"])api[method]=(...args)=>{
      const result=selectedAccount()[method](...args);
      if(method==="place" || method==="reverse")checkRisk();
      return result;
    };
    return api;
  };
})();
