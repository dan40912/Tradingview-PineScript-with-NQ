import fs from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'../public');
async function walk(dir){let files=[];for(const item of await fs.readdir(dir,{withFileTypes:true})){if(item.isSymbolicLink())throw Error('Public symlink');const full=path.join(dir,item.name);files.push(...item.isDirectory()?await walk(full):[path.relative(root,full).split(path.sep).join('/')]);}return files;}
const files=(await walk(root)).sort();
const allowed=['index.html','style.css','home.js','plan/index.html','plan/plan.js','replay/index.html','replay/replay.js','replay/sim.js','data/market-csv.js','data/index.html','data/import.js','settings/index.html','settings/settings.js','help/index.html',...['master-policy','safety','authorization','market-scan','risk-manager','tp-sl','position-manager','execution','heartbeat-reporter'].map(id=>'assets/agents/'+id+'-agent.png')].sort();
if(JSON.stringify(files)!==JSON.stringify(allowed))throw Error('Public allowlist mismatch');
console.log('Public allowlist verified: '+files.length+' files');
