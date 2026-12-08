globalThis.GoodTraderLegacy = {
  available(context) {
    const same=context?.sameContract===true && context.contract===context.previousContract;
    return {i2:!!(same && context.VAL<context.VAH),hf:!!(same && context.VAL<context.VAH),rr:!!(same && context.PDC>0 && context.atr>0 && context.atrLookback===10)};
  },
  create({key,sim,bars,instrument,context,dailyLimit,beforeEntry=()=>{}}) {
    if (!this.available(context)[key]) throw Error("原型策略所需背景不足。");
    const clock=new Intl.DateTimeFormat("en-US",{timeZone:"America/New_York",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
    const minutes=new Map(bars.map(bar=>{
      const parts=Object.fromEntries(clock.formatToParts(new Date(bar.m*60000)).map(p=>[p.type,p.value]));
      return [bar.m,Number(parts.hour)*60+Number(parts.minute)];
    }));
    const local=m=>(minutes.get(Math.floor(m)) ?? 0)+(m-Math.floor(m));
    const normalized=bars.map(bar=>({...bar,m:local(bar.m)}));
    if (normalized.some((b,i)=>i && b.m<=normalized[i-1].m)) throw Error("原型教學僅支援同一個紐約日曆日。");
    const day={sameContract:context.sameContract,lv:{VAL:context.VAL,VAH:context.VAH,PDC:context.PDC},atr:context.atr};
    let prior=null;
    const facade={
      get S() {return {...sim.S,portfolio:{[instrument]:{...sim.S,closed:sim.S.closed.map(t=>({...t,tIn:local(t.tIn),tOut:local(t.tOut)}))}}};},
      setInst(inst) {if(inst!==instrument) throw Error("不可切換本局商品。");},
      place(side,type,qty,price,tp,sl) {
        const risk=sl*(instrument==="NQ"?20:2)+sim.S.comm[instrument]*2;
        if (qty!==1 || sim.S.pos.qty || sim.S.orders.length || risk>Math.max(0,dailyLimit+Math.min(0,sim.dayPnl()))) return {ok:false,why:"止損含費超出本局剩餘額度或口數限制"};
        beforeEntry(prior);
        return sim.place(side,type,qty,price,tp,sl);
      },
      flatten(why) {return sim.flatten(why);}
    };
    const coach=AutoCoach.create({sim:facade,rule:()=>AutoCoach.RULES[key],size:()=>({inst:instrument,qty:1}),comm:()=>sim.S.comm,remaining:()=>Math.max(0,dailyLimit+Math.min(0,sim.dayPnl())),onAction(){},
      evaluate(minute,opts) {
        const visible=normalized.filter(b=>b.m<minute);
        const current=normalized.find(b=>b.m===minute);
        if(current) visible.push({m:current.m,o:current.o});
        return (key==="rr"?RRCoach:ValueCoach).evaluate(day,visible,minute-1,opts);
      }
    });
    return {
      get state(){return coach.state;},
      get rule(){return AutoCoach.RULES[key];},
      get message(){return coach.state.log.slice(-4).map(item=>item.text).join("\n") || "等待原型規則確認條件。";},
      open(cursor){prior=JSON.parse(JSON.stringify(coach.state));coach.sync();coach.onBarOpen(normalized[cursor].m);},
      close(cursor){coach.onBarClose(normalized[cursor].m);},
      sync(){coach.sync();},restore(saved){coach.restore(saved);},reset(){coach.reset();}
    };
  }
};
