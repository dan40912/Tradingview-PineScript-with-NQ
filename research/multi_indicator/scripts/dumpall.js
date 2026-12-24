const fs=require("fs"),R=process.argv[2];const {loadRepo}=require(R+"/autotrade/data.js"),cal=require(R+"/autotrade/calendar.js");
const nq=loadRepo("NQ"),es=loadRepo("ES");const w=(n,b)=>{const a=new Float64Array(b.length*8);b.forEach((x,i)=>{const e=cal.etOf(x.ms),k=cal.tradeKey(x.ms);a.set([x.ms,x.o,x.h,x.l,x.c,x.v,k,e.m],i*8)});fs.writeFileSync(n,Buffer.from(a.buffer))};
w("nqv.bin",nq);w("esv.bin",es);
const ks=[...new Set(nq.map(b=>cal.tradeKey(b.ms)))];fs.writeFileSync("roll.json",JSON.stringify(ks.filter(k=>cal.isRoll(k))));
if(1){const {replay}=require(R+"/autotrade/replay.js"),cfg=require(R+"/autotrade/config.json"),L=[],DD=[];replay(cfg,nq,es,{decision:d=>{DD.push({key:d.key,ms:d.ms,kind:d.kind,dir:d.dir,ref:d.ref,take:d.take,vol:d.vol,no:d.no,why:d.why,qty:d.qty,dl:d.deadline})},rthOpen:(e,o)=>{const l=e.nq.lv;L.push({key:e.day.key,open:o,val:l.val,poc:l.poc,vah:l.vah,pdh:l.pdh,pdl:l.pdl,vol:e.levels().vol,on:e.day.overnight,bad:e.day.badData})}});
fs.writeFileSync("lv.json",JSON.stringify(L));fs.writeFileSync("dec.json",JSON.stringify(DD));console.log(L.length,DD.length,DD.filter(x=>x.take).length,L[5])}
