import assert from 'node:assert/strict';
import { readFile,mkdir } from 'node:fs/promises';
import { Miniflare,convertV4MiniflareOptions } from 'miniflare';
import { chromium } from 'playwright';
import {initialState,newRound} from '../worker/core.js';
const mf=new Miniflare(convertV4MiniflareOptions({host:'127.0.0.1',port:0,workers:[{name:'contest',modules:true,scriptPath:'dist/server/index.js',compatibilityDate:'2026-05-15',d1Databases:['DB'],bindings:{MARKET_SEED_SECRET:'browser-tests-only-32-character-secret'}}]}));
let browser;
try{
 const db=await mf.getD1Database('DB');for(const sql of(await readFile('drizzle/0000_sad_living_tribunal.sql','utf8')).split('--> statement-breakpoint'))await db.prepare(sql).run();
 const state=initialState();state.round=await newRound('browser-test',Date.now());state.round.startsAt=Date.now()+60000;await db.prepare('INSERT INTO contest_state VALUES(1,0,?)').bind(JSON.stringify(state)).run();
 const url=(await mf.ready).origin;console.log('Local preview',url);browser=await chromium.launch({headless:true,channel:'chrome',timeout:15000});
 const alice=await browser.newContext({viewport:{width:1440,height:1000},extraHTTPHeaders:{'oai-authenticated-user-id':'browser-alice'}});
 const bob=await browser.newContext({viewport:{width:390,height:844},extraHTTPHeaders:{'oai-authenticated-user-id':'browser-bob'}});
 const a=await alice.newPage(),b=await bob.newPage(),errors=[];a.setDefaultTimeout(15000);b.setDefaultTimeout(15000);for(const p of[a,b])p.on('pageerror',e=>errors.push(e.message));
 console.log('Browser launched');await Promise.all([a.goto(url+'/contest/'),b.goto(url+'/contest/')]);
 console.log('Pages loaded');for(const [p,name]of[[a,'Alice'],[b,'Bob']]){console.log('Registering',name);await p.locator('#nickname').fill(name);await p.locator('#nicknameForm button').click();await p.waitForFunction(()=>document.querySelector('#join').disabled===false);await p.locator('#join').click();await p.waitForFunction(()=>document.querySelector('#account').textContent.includes('本場'));}
 await b.waitForFunction(()=>document.querySelector('#ranking').textContent.includes('Alice-手動交易'));
 let stored=JSON.parse((await db.prepare('SELECT data FROM contest_state').first()).data);stored.round.startsAt=Date.now()-100;await db.prepare('UPDATE contest_state SET data=?').bind(JSON.stringify(stored)).run();
 await a.waitForFunction(()=>document.querySelector('#orderPanel').disabled===false);await a.locator('#buy').click();await a.waitForFunction(()=>document.querySelector('#account').textContent.includes('部位 1 口'));
 await b.waitForFunction(()=>Array.from(document.querySelectorAll('#ranking tr')).some(tr=>tr.children[1]?.textContent==='Alice-手動交易'&&tr.children[2]?.textContent!=='$0.00'));
 await a.locator('#lane').selectOption('ai-trend');await a.locator('#join').click();await a.waitForFunction(()=>document.querySelector('#account').textContent.includes('本場'));
 assert.equal(await a.locator('#orderPanel').evaluate(e=>e.inert),true);
 for(const [p,width]of[[a,1440],[b,390]]){assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'No page overflow '+width);await mkdir('outputs',{recursive:true});await p.screenshot({path:'outputs/contest-'+width+'.png',fullPage:true});}
 assert.deepEqual(errors,[]);console.log('PASS browser: desktop 1440 / mobile 390; two-user ranking refresh; server order; AI read-only; no overflow or page errors');
 await alice.close();await bob.close();
}finally{await browser?.close();await mf.dispose();}
