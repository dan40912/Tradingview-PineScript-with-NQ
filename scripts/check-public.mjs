import fs from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve(import.meta.dirname,'../public');
async function walk(dir){let files=[];for(const item of await fs.readdir(dir,{withFileTypes:true})){if(item.isSymbolicLink())throw Error('Public symlink');const full=path.join(dir,item.name);files.push(...item.isDirectory()?await walk(full):[path.relative(root,full).split(path.sep).join('/')]);}return files;}
const files=(await walk(root)).sort();
const allowed=['results/index.html','results/records.js','results/results.js','index.html','style.css','home.js','plan/index.html','plan/plan.js','replay/index.html','replay/replay.js','replay/sim.js','replay/ai-risk.js','replay/ai-traders.js','replay/ai-desk.js','replay/ladder.js','ladder/index.html','ladder/ladder-page.js','replay/legacy/value-coach.js','replay/legacy/rr-coach.js','replay/legacy/auto-coach.js','replay/legacy-adapter.js','replay/scenarios.js','replay/contracts.js','replay/strategy.js','replay/timeframe.js','replay/stats.js','data/market-csv.js','data/strategy-context.js','data/index.html','data/import.js','settings/index.html','settings/settings.js','help/index.html',...['master-policy','safety','authorization','market-scan','risk-manager','tp-sl','position-manager','execution','heartbeat-reporter'].map(id=>'assets/agents/'+id+'-agent.png')].sort();
if(JSON.stringify(files)!==JSON.stringify(allowed))throw Error('Public allowlist mismatch');
for (const name of files) {
  const full = path.join(root, name);
  const stat = await fs.stat(full);
  if (stat.size > 2 * 1024 * 1024) throw Error("Public file exceeds reviewed size: " + name);
  if (/\.(csv|gz|zip|sqlite|db)$/i.test(name)) throw Error("Unapproved public data: " + name);
  if (!/\.(html|js|css)$/i.test(name)) continue;
  const content = await fs.readFile(full, "utf8");
  if (/sk-[A-Za-z0-9_-]{20,}|BEGIN (?:RSA |EC )?PRIVATE KEY/.test(content)) throw Error("Possible credential: " + name);
  if (/(?:src|href)=["'][^"']*(?:server\/|\.env|days\.json)/i.test(content)) throw Error("Unapproved resource link: " + name);
}
console.log('Public allowlist and content checks verified: '+files.length+' files');
