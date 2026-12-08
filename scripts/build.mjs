import { readFile, writeFile, mkdir, readdir, copyFile } from 'node:fs/promises';
import path from 'node:path';
import { build } from 'esbuild';
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.png':'image/png','.mp3':'audio/mpeg'};
const assets={};
await build({entryPoints:['worker/audit-client.js'],bundle:true,format:'esm',platform:'browser',target:'es2022',outfile:'public/contest/audit.js',minify:true});
async function walk(dir){for(const item of await readdir(dir,{withFileTypes:true})){const file=path.join(dir,item.name);if(item.isSymbolicLink())throw Error('禁止 symlink');if(item.isDirectory())await walk(file);else{const body=await readFile(file);if(body.length>2*1024*1024)throw Error('Asset too large');if(/\.(csv|gz|zip|db)$/i.test(file))throw Error('禁止歷史行情');assets['/'+path.relative('public',file).split(path.sep).join('/')]={type:types[path.extname(file)]||'application/octet-stream',data:body.toString('base64')};}}}
await walk('public');
const reviewed=JSON.parse(await readFile('scripts/reviewed-assets.json','utf8'));
if(JSON.stringify(Object.keys(assets).map(p=>p.slice(1)).sort())!==JSON.stringify(reviewed))throw Error('Public allowlist mismatch');
for(const [name,asset]of Object.entries(assets)){if(/\.(html|js|css)$/.test(name)&&/sk-[A-Za-z0-9_-]{20,}|BEGIN (?:RSA |EC )?PRIVATE KEY/.test(Buffer.from(asset.data,'base64').toString()))throw Error('Possible credential in public asset');}
await writeFile('worker/assets.generated.js','export const assets='+JSON.stringify(assets)+';\n');
await mkdir('dist/server',{recursive:true});await mkdir('dist/.openai',{recursive:true});
await build({entryPoints:['worker/index.js'],bundle:true,format:'esm',platform:'browser',target:'es2022',outfile:'dist/server/index.js',minify:true});
await copyFile('.openai/hosting.json','dist/.openai/hosting.json');
await writeFile('dist/server/wrangler.json',JSON.stringify({name:'good-trader-online',main:'index.js',compatibility_date:'2026-05-15',d1_databases:[{binding:'DB',database_name:'good-trader-local',database_id:'00000000-0000-4000-8000-000000000000'}]}));
console.log('Built Worker with',Object.keys(assets).length,'reviewed assets');
