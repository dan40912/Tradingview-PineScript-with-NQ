/* Canvas layout and colors adapted from GOOD TRADER Replay's original chart. */
(() => {
  const colors = {
    bg:'#f6f8fb',grid:'#e7edf4',line:'#d8e0ea',ink:'#102033',muted:'#667488',
    buy:'#008565',sell:'#d92d20',accent:'#8a6a2b',accentInk:'#fff',vwap:'#7252a3',
    level:'#8a6a2b',raise:'#e6edf5'
  };
  const number = new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  const clock = new Intl.DateTimeFormat('en-GB',{timeZone:'America/New_York',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
  const date = new Intl.DateTimeFormat('sv-SE',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'});
  const stamp = m => new Date(m*60000);
  const snap = x => Math.round(x)+.5;
  function nice(x) {
    const p = 10 ** Math.floor(Math.log10(x)), f = x / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
  }
  function series(bars, tf) {
    const groups = new Map();
    let pv = 0, volume = 0;
    for (const bar of bars) {
      if (clock.format(stamp(bar.m)) >= '09:30' && bar.v > 0) {
        pv += (bar.h + bar.l + bar.c) / 3 * bar.v;
        volume += bar.v;
      }
      const m = Math.floor(bar.m / tf) * tf;
      const group = groups.get(m) || [];
      group.push({...bar,vwap:volume ? pv / volume : null});
      groups.set(m,group);
    }
    return [...groups].filter(([m,g]) => g.length === tf && g.every((b,i) => b.m === m+i)).map(([m,g]) => ({
      m,o:g[0].o,h:Math.max(...g.map(b=>b.h)),l:Math.min(...g.map(b=>b.l)),
      c:g.at(-1).c,v:g.reduce((sum,b)=>sum+(b.v||0),0),vwap:g.at(-1).vwap
    }));
  }
  function create(canvas) {
    const ctx = canvas.getContext('2d'), root = canvas.parentElement;
    const readout = root.querySelector('[data-ohlc]');
    const timeframe = root.querySelector('[data-timeframe]');
    const current = root.querySelector('[data-chart-current]');
    const layers = Object.fromEntries([...root.querySelectorAll('[data-layer]')].map(input=>[input.dataset.layer,input]));
    let frame = {}, tf = 1, all = [], count = 110, offset = 0, hover, drag, geometry;
    let reviewCenter = null, reviewCount = null, selection = null;
    function reviewIndex(minute) {
      return all.findIndex(bar => bar.m <= minute && minute < bar.m + tf);
    }
    function line(x1,y1,x2,y2,color,dash=[]) {
      ctx.strokeStyle=color;ctx.setLineDash(dash);ctx.beginPath();
      ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();ctx.setLineDash([]);
    }
    function label(value,x,y,color=colors.muted) {
      ctx.fillStyle=color;ctx.fillText(value,x,y);
    }
    function render() {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return;
      const dpr = window.devicePixelRatio || 1;
      if (canvas.width !== Math.round(w*dpr) || canvas.height !== Math.round(h*dpr)) {
        canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
      }
      ctx.setTransform(dpr,0,0,dpr,0,0);
      ctx.fillStyle=colors.bg;ctx.fillRect(0,0,w,h);
      const plot=w-78, axis=22, priceH=h-axis-(layers.volume.checked?56:0);
      offset=Math.min(offset,Math.max(0,all.length-1));
      const slots=frame.review ? reviewCount ?? Math.max(12,all.length+2) : count;
      const slot=plot/slots;
      const end=all.length-1-offset;
      const right=(Math.min(count-4,Math.max(12,end+1))+.5)*slot;
      const start=frame.review ? (reviewCenter ?? (all.length-1)/2)-slots/2 : end-right/slot;
      const first=Math.max(0,Math.ceil(start));
      const last=frame.review ? Math.min(all.length-1,Math.floor(start+slots)) : end;
      const x=i=>(i-start)*slot;
      const visible=all.slice(first,last+1), latest=visible.at(-1);
      geometry={plot,slot,start};
      ctx.font='11px ui-monospace, monospace';ctx.textBaseline='middle';ctx.textAlign='left';
      if (!latest && !Number.isFinite(frame.price)) {
        label('等待已完成的 '+tf+' 分 K 棒',12,priceH/2);
        readout.textContent='等待行情';return;
      }
      const levels=layers.levels.checked ? frame.levels || [] : [];
      const position=frame.position;
      const positions=position?.qty ? [['均價',position.avg,colors.level],['TP',position.tp,colors.buy],['SL',position.sl,colors.sell]].filter(item=>Number.isFinite(item[1])) : [];
      const values=visible.flatMap(b=>[b.h,b.l]);
      if (!offset && Number.isFinite(frame.price)) values.push(frame.price);
      const selectedTrade=frame.trades?.find(trade=>trade.id===selection?.tradeId);
      if (selectedTrade?.brackets) values.push(...Object.values(selectedTrade.brackets).filter(Number.isFinite));
      if (!values.length) return;
      let lo=Math.min(...values),hi=Math.max(...values);
      const range=Math.max(8,hi-lo);
      for(const [,value] of [...levels,...positions]) if (value>lo-range*.3 && value<hi+range*.3) {lo=Math.min(lo,value);hi=Math.max(hi,value);}
      const pad=Math.max(4,(hi-lo)*.07+1);lo-=pad;hi+=pad;
      const y=value=>8+(hi-value)/(hi-lo)*(priceH-16);
      const step=nice((hi-lo)/Math.max(4,priceH/52));
      for(let value=Math.ceil(lo/step)*step;value<=hi;value+=step){
        const py=snap(y(value));line(0,py,plot,py,colors.grid);label(number.format(value),plot+6,py);
      }
      const timeStep=[15,30,60,120,240].find(step=>step/tf*slot>70)||240;
      const bw=Math.max(1,Math.min(14,slot*.68));
      const maxVol=Math.max(1,...visible.map(b=>b.v));
      const selected=selection ? reviewIndex(selection.minute) : -1;
      if (selected>=first && selected<=last) {
        const highlight=x(selected);
        ctx.fillStyle='#e5e9c8';
        ctx.fillRect(highlight-Math.max(2,slot*.48),0,Math.max(4,slot*.96),h-axis);
        line(highlight,0,highlight,h-axis,colors.accent,[3,3]);
      }
      visible.forEach((bar,k)=>{
        const px=snap(x(first+k)), time=clock.format(stamp(bar.m));
        const [hour,minute]=time.split(':').map(Number);
        if((hour*60+minute)%timeStep===0 && px>16){
          line(px,0,px,h-axis,colors.grid);ctx.textAlign='center';label(time,px,h-10);ctx.textAlign='left';
        }
        if(time==='09:30'){
          line(px,0,px,h-axis,colors.accent,[3,4]);label('09:30 開盤',Math.min(px+4,plot-68),priceH-12,colors.accent);
        }
        const color=bar.c>=bar.o?colors.buy:colors.sell;
        line(px,y(bar.h),px,y(bar.l),color);ctx.fillStyle=color;
        ctx.fillRect(px-bw/2,Math.min(y(bar.o),y(bar.c)),bw,Math.max(1,Math.abs(y(bar.o)-y(bar.c))));
        if(layers.volume.checked){
          const height=bar.v/maxVol*48;ctx.globalAlpha=.55;ctx.fillRect(px-bw/2,h-axis-height,bw,height);ctx.globalAlpha=1;
        }
      });
      if(layers.volume.checked){
        line(0,priceH,w,priceH,colors.line);label('成交量 '+(latest?.v??0).toLocaleString(),6,priceH+10);
      }
      if(layers.vwap.checked && latest?.vwap != null){
        ctx.save();ctx.beginPath();ctx.rect(0,0,plot,priceH);ctx.clip();
        let previous;
        visible.forEach((bar,i)=>{
          if(bar.vwap==null)return;
          const point=[x(first+i),y(bar.vwap)];
          if(previous)line(...previous,...point,colors.vwap);
          previous=point;
        });
        ctx.restore();label('VWAP '+number.format(latest.vwap),Math.max(4,plot-115),Math.max(12,Math.min(priceH-8,y(latest.vwap))),colors.vwap);
      }
      for(const [name,value,color=colors.level] of [...levels,...positions]){
        if(value<lo||value>hi)continue;
        line(0,y(value),plot,y(value),color,[5,4]);label(name+' '+number.format(value),Math.max(4,plot-115),y(value)-7,color);
      }
      for(const trade of frame.trades||[]){
        if (!trade.brackets || (selection && selection.tradeId!==trade.id)) continue;
        const entry=reviewIndex(trade.tIn), exit=reviewIndex(trade.tOut);
        if(entry<0||exit<first||entry>last)continue;
        const left=Math.max(0,x(entry)), right=Math.min(plot,x(exit)+slot/2);
        for(const [name,value,color] of [['TP',trade.brackets.tp,colors.buy],['SL',trade.brackets.sl,colors.sell]]){
          if(!Number.isFinite(value)||value<lo||value>hi)continue;
          line(left,y(value),right,y(value),color,[4,3]);
          if(selection){
            const tag=name+' '+number.format(value);
            label(tag,Math.max(4,Math.min(plot-ctx.measureText(tag).width-4,left)),Math.max(8,y(value)-7),color);
          }
        }
      }
      for(const fill of frame.fills||[]){
        const i=reviewIndex(fill.t);
        if(i<first||i>last||fill.price<lo||fill.price>hi)continue;
        const px=x(i),py=y(fill.price),dy=fill.side>0?1:-1;
        const emphasized=selection?.tradeId===fill.tradeId && !!selection;
        if(emphasized){
          ctx.beginPath();ctx.arc(px,py,8,0,2*Math.PI);
          ctx.fillStyle='#fff';ctx.fill();ctx.strokeStyle=colors.accent;ctx.stroke();
        }
        ctx.fillStyle=dy>0?colors.buy:colors.sell;ctx.beginPath();
        ctx.moveTo(px,py+dy*2);ctx.lineTo(px-5,py+dy*10);ctx.lineTo(px+5,py+dy*10);ctx.fill();
      }
      if(!offset && Number.isFinite(frame.price)){
        const py=y(frame.price);
        line(0,snap(py),plot,snap(py),colors.accent,[2,3]);
        ctx.fillStyle=colors.accent;ctx.fillRect(plot+1,py-10,76,20);
        label(number.format(frame.price),plot+6,py,colors.accentInk);
      }
      let bar=selected>=0 ? all[selected] : latest;
      if(hover && hover.x>=0 && hover.x<plot && hover.y>=0 && hover.y<h-axis){
        const index=Math.round(start+hover.x/slot);
        if(index>=first&&index<=last)bar=all[index];
        line(snap(hover.x),0,snap(hover.x),h-axis,colors.muted,[3,3]);
        if(hover.y<priceH){
          line(0,snap(hover.y),plot,snap(hover.y),colors.muted,[3,3]);
          ctx.fillStyle=colors.raise;ctx.fillRect(plot+1,hover.y-9,76,18);
          label(number.format(Math.round((hi-(hover.y-8)/(priceH-16)*(hi-lo))*4)/4),plot+6,hover.y,colors.ink);
        }
      }
      readout.textContent=bar ? [frame.revealDate?date.format(stamp(bar.m)):null,clock.format(stamp(bar.m))+' ET',...['o','h','l','c'].map(k=>k.toUpperCase()+' '+number.format(bar[k])),'V '+bar.v.toLocaleString()].filter(Boolean).join('　') : '等待已完成的 '+tf+' 分 K 棒';
      current.disabled=frame.review ? reviewCount===null && selection===null : offset===0;
    }
    const update = () => {all=series(frame.bars||[],tf);render();};
    const coordinates = e => {const rect=canvas.getBoundingClientRect();return {x:e.clientX-rect.left,y:e.clientY-rect.top};};
    canvas.addEventListener('pointermove',e=>{
      hover=coordinates(e);
      if(drag){
        const moved=Math.round((hover.x-drag.x)/geometry.slot);
        if(frame.review){reviewCenter=Math.max(0,Math.min(all.length-1,drag.center-moved));reviewCount ??= Math.max(12,all.length+2);}
        else offset=Math.max(0,drag.offset+moved);
      }
      render();
    });
    canvas.addEventListener('pointerdown',e=>{
      if(!geometry||e.button!==0)return;
      drag={x:coordinates(e).x,offset,center:reviewCenter ?? (all.length-1)/2};canvas.setPointerCapture(e.pointerId);
    });
    for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,()=>{drag=null;});
    canvas.addEventListener('pointerleave',()=>{hover=null;render();});
    canvas.addEventListener('wheel',e=>{
      e.preventDefault();
      const scale=e.deltaY>0?1.16:.86;
      if(frame.review) reviewCount=Math.min(Math.max(12,all.length+2),Math.max(12,Math.round((reviewCount ?? all.length+2)*scale)));
      else count=Math.min(450,Math.max(12,Math.round(count*scale)));
      render();
    },{passive:false});
    timeframe.onchange=()=>{
      tf=Number(timeframe.value);count=tf===1?110:90;offset=0;update();
      if(selection){const index=reviewIndex(selection.minute);if(index>=0)reviewCenter=index;render();}
    };
    current.onclick=()=>{
      offset=0;reviewCenter=null;reviewCount=null;selection=null;frame.resetFocus?.();render();
    };
    for(const control of Object.values(layers))control.onchange=render;
    new ResizeObserver(render).observe(canvas);
    return {
      update(next){
        if(next.id!==frame.id){offset=0;reviewCenter=null;reviewCount=null;selection=null;}
        else if(offset)offset+=Math.max(0,Math.floor((next.bars.at(-1)?.m||0)/tf)-Math.floor((frame.bars.at(-1)?.m||0)/tf));
        frame=next;update();
      },
      focus(minute,tradeId){
        let index=reviewIndex(minute);
        if(index<0 && tf!==1){tf=1;timeframe.value='1';update();index=reviewIndex(minute);}
        if(index<0)return;
        selection={minute,tradeId};
        reviewCenter=index;
        reviewCount=Math.min(80,Math.max(14,all.length));
        hover=null;
        render();
      }
    };
  }
  globalThis.GoodTraderChart={create,series};
})();
