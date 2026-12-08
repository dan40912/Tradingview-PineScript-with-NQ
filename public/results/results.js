import { validateRecord, compareRecords } from "./records.js";
let records=[];
let revision=0;
const status=document.querySelector("#status"),output=document.querySelector("#results");
document.querySelector("#records").onchange=async event=>{
  const current=++revision,files=[...event.target.files];
  if(files.length>100){status.textContent="一次最多 100 份檔案。";return;}
  const next=[],errors=[];
  for(const file of files) {
    try {if(file.size>2*1024*1024) throw Error("超過 2 MB");next.push(validateRecord(JSON.parse(await file.text())));}
    catch(error){errors.push(file.name+"："+error.message);}
  }
  if(current!==revision)return;
  try {const candidate=[...records,...next];const groups=compareRecords(candidate);records=candidate;render(groups);status.textContent="已載入 "+new Set(records.map(r=>r.sessionId)).size+" 個場次；重複場次只計一次。"+(errors.length?" 未載入："+errors.join("；"):"");}
  catch(error){status.textContent=error.message+" 本批未加入。";}
};
document.querySelector("#clear").onclick=()=>{revision++;records=[];output.replaceChildren();document.querySelector("#records").value="";status.textContent="還沒有紀錄。";};
function text(tag,value,parent){const node=document.createElement(tag);node.textContent=value;parent.append(node);return node;}
function render(groups){
  output.replaceChildren();
  for(const group of groups){
    const section=document.createElement("section");output.append(section);
    text("h2",group.dataset.source.type==="synthetic"?"舊版示例練習":group.dataset.source.type==="historical"?"真實 NQ 歷史回測":"使用者自帶行情",section);
    text("p",group.condition.instrument.symbol+" · "+group.dataset.barCount+" 根 · "+(group.condition.simulation.quantity==="variable"?"自訂口數":"固定 1 口")+" · 日損 $"+group.condition.simulation.dailyLimit+" · 單邊費用 $"+group.condition.simulation.commissionPerSide,section);
    text("p",group.dataset.timeBasis==="unix-minute-utc" ? "期間 UTC："+new Date(group.dataset.firstBar*60000).toISOString()+" 至 "+new Date(group.dataset.lastBar*60000).toISOString() : "情境分鐘："+group.dataset.firstBar+" 至 "+group.dataset.lastBar,section);
    const provenance=text("p","行情指紋："+group.dataset.hash,section);provenance.style.overflowWrap="anywhere";
    const wrapper=document.createElement("div");wrapper.style.overflow="auto";section.append(wrapper);
    text("p","手機可在表格內左右捲動，查看全部指標。",section);
    const table=document.createElement("table");table.style.width="100%";table.style.minWidth="760px";wrapper.append(table);
    text("caption","扣成本後統計；打平計入勝率分母。零筆顯示資料不足。",table);
    const head=document.createElement("thead"),tr=document.createElement("tr");head.append(tr);table.append(head);
    for(const title of ["模式／策略／來源","場次","筆數（勝／負／平）","勝率","每筆平均","合計"]) {const th=text("th",title,tr);th.scope="col";th.style.whiteSpace="nowrap";th.style.padding="10px";}
    const body=document.createElement("tbody");table.append(body);
    for(const row of group.rows){
      const tr=document.createElement("tr");body.append(tr);
      const modelLabels=row.models.map(value=>{const m=JSON.parse(value);return m.provider+"／"+m.model+"／"+m.effort+"／Prompt "+m.prompt;});
      const label=({exam:"手動",teach:"教學",ai:"全 AI"})[row.mode]+" · "+(row.strategy?.name || row.strategy?.key || "未提供策略")+(row.repeat?" · 已知結局重練":" · 首次")+(row.mode==="ai"?" · "+(modelLabels.join("；") || "未呼叫模型"):"");
      const first=text("th",label,tr);first.scope="row";first.style.minWidth="220px";first.style.maxWidth="300px";first.style.overflowWrap="anywhere";first.style.padding="10px";
      for(const value of [row.sessions,row.statistics.trades+"（"+row.statistics.wins+"／"+row.statistics.losses+"／"+row.statistics.breakeven+"）",row.statistics.winRate===null?"資料不足":(row.statistics.winRate*100).toFixed(1)+"%",row.statistics.avgNet===null?"資料不足":"$"+row.statistics.avgNet.toFixed(2),"$"+row.statistics.total.toFixed(2)]) text("td",String(value),tr);
    }
  }
}
