// 把時刻資料畫成像看盤網站的 5 分K 圖。node tests/tools/draw.js 資料夾   （也被 ui.test.js 拿來當左邊的測試網站）
const fs = require("fs"), path = require("path");
const page = (d) => `<!doctype html><meta charset=utf-8><title>${d.contract} ${d.price.toFixed(2)}</title><style>body{margin:0;background:#131722;overflow:hidden}</style><canvas id=c></canvas><script>{
const D=${JSON.stringify(d)},c=document.getElementById("c"),g=c.getContext("2d");
function draw(){const W=c.width=innerWidth,H=c.height=innerHeight,R=78,T=54,B=30,b=D.bars,n=b.length,L=D.levels;g.fillStyle="#131722";g.fillRect(0,0,W,H);
let hi=Math.max(...b.map(x=>x[3])),lo=Math.min(...b.map(x=>x[4]));const p=(hi-lo)*.08;hi+=p;lo-=p;const y=v=>T+(hi-v)/(hi-lo)*(H-T-B),w=(W-R)/n,x=i=>(i+.5)*w,f=v=>v.toLocaleString("en-US",{minimumFractionDigits:2});
g.font="12px sans-serif";const st=[10,20,25,50,100,200].find(s=>(hi-lo)/s<14)||500;for(let v=Math.ceil(lo/st)*st;v<hi;v+=st){g.strokeStyle="#232733";g.beginPath();g.moveTo(0,y(v));g.lineTo(W-R,y(v));g.stroke();g.fillStyle="#b2b5be";g.fillText(f(v),W-R+6,y(v)+4)}
b.forEach((k,i)=>{if(k[1].endsWith("00")||k[1].endsWith("30")){g.fillStyle="#b2b5be";g.fillText(k[1],x(i)-14,H-10);g.strokeStyle="#1e222d";g.beginPath();g.moveTo(x(i),T);g.lineTo(x(i),H-B);g.stroke()}});
b.forEach((k,i)=>{const u=k[5]>=k[2];g.strokeStyle=g.fillStyle=u?"#26a69a":"#ef5350";g.beginPath();g.moveTo(x(i),y(k[3]));g.lineTo(x(i),y(k[4]));g.stroke();const a=y(Math.max(k[2],k[5])),z=y(Math.min(k[2],k[5]));g.fillRect(x(i)-w*.35,a,w*.7,Math.max(1,z-a))});
g.strokeStyle="#ab47bc";g.lineWidth=2;g.beginPath();let on=0;b.forEach((k,i)=>{if(k[6]==null){on=0;return}on?g.lineTo(x(i),y(k[6])):g.moveTo(x(i),y(k[6]));on=1});g.stroke();g.lineWidth=1;
for(const[n,v,cl]of[["VAH",L.vah,"#ff9800"],["POC",L.poc,"#9e9e9e"],["VAL",L.val,"#26a69a"],["前日高",L.pdh,"#ef5350"],["前日低",L.pdl,"#66bb6a"]]){if(v>hi||v<lo)continue;g.strokeStyle=cl;g.setLineDash([5,4]);g.beginPath();g.moveTo(0,y(v));g.lineTo(W-R,y(v));g.stroke();g.setLineDash([]);g.fillStyle=cl;g.fillText(n+" "+f(v),8,y(v)-4)}
const l=b[n-1],q=b[n-2];g.fillStyle="#2962ff";g.fillRect(W-R,y(D.price)-9,R,18);g.fillStyle="#fff";g.fillText(f(D.price),W-R+6,y(D.price)+4);g.font="bold 15px sans-serif";g.fillStyle="#d1d4dc";g.fillText(D.contract+" · 5 · CME   開"+f(l[2])+" 高"+f(l[3])+" 低"+f(l[4])+" 收"+f(l[5]),10,22);g.font="12px sans-serif";g.fillStyle="#ab47bc";const v=[...b].reverse().find(k=>k[6]!=null);g.fillText("VWAP "+(l[6]!=null?f(Math.round(l[6]*100)/100):"—"),10,42);g.fillStyle="#b2b5be";g.fillText("時間：紐約",W-R-70,42)}
draw();window.onresize=draw}</script>`;
module.exports = { page };
if (require.main === module) (async () => {
    const dir = process.argv[2], { chromium } = require("playwright"), b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1050, height: 840 } });
    for (const f of fs.readdirSync(dir).filter((x) => x.endsWith(".json"))) { await p.setContent(page(JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")))); await p.screenshot({ path: path.join(dir, f.replace(".json", ".png")) }); }
    await b.close();
})();
