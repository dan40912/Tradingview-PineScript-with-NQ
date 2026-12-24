// 打開真的 App 操作一遍。先 cargo build --release --features testhook，再 xvfb-run -a node tests/tools/ui.test.js
const { spawn, execSync } = require("child_process"), http = require("http"), net = require("net"), fs = require("fs"), os = require("os"), path = require("path"), { page } = require("./draw.js");
const ROOT = path.join(__dirname, "../.."), BIN = process.env.BIN || path.join(ROOT, "target/release/NQTradeDesk"), OUT = process.env.SHOTS || "", FIX = JSON.parse(fs.readFileSync(path.join(ROOT, "tests/fixtures/chart.json"), "utf8"));
let bad = 0; const ok = (n, c, x = "") => { console.log(c ? "✓" : "✗", n, c ? "" : x); if (!c) bad++; }, wait = (t) => new Promise((r) => setTimeout(r, t));
const until = async (f, t = 15000) => { const e = Date.now() + t; for (;;) { const v = await f().catch(() => false); if (v || Date.now() > e) return v; await wait(120); } };
(async () => {
    // 假的看盤網站：真實 K 線；/login 會設登入 cookie
    let price = FIX.price; const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html; charset=utf-8"); if (q.url === "/login") r.setHeader("set-cookie", "sid=abc; Max-Age=86400; Path=/"); r.end(page({ ...FIX, price }).replace("</title>", `</title><i id=who style="display:none">${/sid=abc/.test(q.headers.cookie || "") ? "已登入" : "未登入"}</i>`)); });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r)); const site = `http://127.0.0.1:${srv.address().port}`;
    // 假的 claude：把收到的截圖存下來，照 answer.json 回答
    const data = fs.mkdtempSync(path.join(os.tmpdir(), "nqdesk-ui-")), bin = path.join(data, "bin"), ans = path.join(data, "answer.json"); fs.mkdirSync(bin);
    const say = (o) => fs.writeFileSync(ans, JSON.stringify(o)), hit = { readable: true, symbol: "NQM26", interval: "5", delayed: false, price: "24,962.75", vwap: 24942.38, es_ok: null, see: "站回前日低<b>x</b>", setup: "前低多", dir: "多", state: "成立", checks: [{ rule: "收回前日低", ok: true, seen: "收 24,962.75" }], reason: "跌破前日低 24,946 後收回，在 VWAP 之上", next: "看 VAL 24,990", position: null, ticket: null };
    fs.writeFileSync(path.join(bin, "claude"), `#!/usr/bin/env node\nconst fs=require("fs");let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const c=JSON.parse(s).message.content;fs.writeFileSync(${JSON.stringify(data + "/got.png")},Buffer.from(c[0].source.data,"base64"));fs.writeFileSync(${JSON.stringify(data + "/got.txt")},c[1].text+"\\n"+process.argv.slice(2).join(" "));const a=JSON.parse(fs.readFileSync(${JSON.stringify(ans)}));if(a.fail){console.error("額度用完了");process.exit(1)}setTimeout(()=>console.log(JSON.stringify({type:"result",is_error:false,result:"好的 "+JSON.stringify(a)})),300)})`, { mode: 0o755 });
    fs.writeFileSync(path.join(data, "settings.json"), JSON.stringify({ feed: { kind: "demo", demoDay: 20260908, demoSpeed: 60, port: 18799, key: "testkey-0123456789" } }));
    let app, sock, buf = "", q = [];
    const open = async () => {
        app = spawn(BIN, [], { env: { ...process.env, NQDESK_DATA: data, NQDESK_TEST: "18798", PATH: bin + ":" + process.env.PATH }, stdio: ["ignore", "ignore", "pipe"] }); app.stderr.on("data", (d) => { if (/panic/.test(d)) ok("沒有當掉", false, String(d)); });
        await until(() => new Promise((r) => { const s = net.connect(18798, "127.0.0.1", () => { sock = s; r(true); }); s.on("error", () => r(false)); })); buf = ""; q = [];
        sock.on("data", (d) => { buf += d; let i; while ((i = buf.indexOf("\n")) >= 0) { const l = buf.slice(0, i); buf = buf.slice(i + 1); q.shift()?.(l); } });
    };
    const js = (to, code) => new Promise((r) => { q.push((l) => { try { const v = JSON.parse(l); r(typeof v === "string" ? JSON.parse(v) : v); } catch { r(l); } }); sock.write(JSON.stringify({ to, js: `(()=>{try{return JSON.stringify(${code})}catch(e){return JSON.stringify("ERR "+e)}})()` }) + "\n"); });
    const P = (c) => js("panel", c), text = (s) => P(`document.querySelector(${JSON.stringify(s)}).innerText`), click = (s) => P(`(document.querySelector(${JSON.stringify(s)}).click(),1)`), L = (c) => js("chart", c);
    const go = (u) => js("bar", `(document.querySelector("#url").value=${JSON.stringify(u)},document.querySelector("#nav button").click(),1)`), J = (f) => JSON.parse(fs.readFileSync(path.join(data, f), "utf8")), shot = (n) => { if (OUT) execSync(`import -window root ${path.join(OUT, n + ".png")}`); };
    await open();
    ok("第一次打開：左邊請使用者貼網址", await until(async () => /貼上你習慣用的看盤網址/.test(await L("document.body.innerText"))));
    await until(async () => (await text("#start")) === "開始看盤"); await click("#start"); ok("還沒開網頁就按開始：會提醒", await until(async () => /左邊還沒有開網頁/.test(await text("#mon"))), await text("#mon"));
    await go("javascript:alert(1)"); ok("擋掉不是網站的網址", await until(async () => /完整網址/.test(await js("bar", `document.querySelector("#msg").innerText`))));
    await go(site + "/login"); ok("左邊打開使用者的網址", await until(async () => /NQM26/.test(await L("document.title"))), await L("document.title")); await go(site); await until(async () => (await L("document.querySelector('#who').textContent")) === "已登入");
    ok("左邊網頁碰不到 App 的指令", (await L("typeof window.desk")) === "undefined"); await L(`(window.ipc&&window.ipc.postMessage(JSON.stringify({id:1,name:"notify",arg:false})),1)`); await wait(300); ok("左邊網頁送指令沒有作用", J("settings.json").notify === true);
    const w = await Promise.all([L("innerWidth"), P("innerWidth"), js("bar", "innerWidth"), L("innerHeight"), js("bar", "innerHeight")]); ok("左右剛好排滿、不重疊", w[0] + w[1] === w[2] && w[1] === 430, w.join());
    // 開始看盤（練習模式，不受現在時間影響）
    await click("[data-t=set]"); await click("#practice"); await until(async () => J("settings.json").ai.practice); await click("[data-t=now]"); say(hit); await click("#start");
    ok("開始 → AI 判斷做多、出單", await until(async () => /^做多/.test(await text("#n-ai .big-t")) && /BUY \d+ 口 MNQ/.test(await text("#n-tk .tk"))), await text("#n-ai")); await wait(300); shot("1-ticket");
    const tk = await text("#n-tk .tk"); ok("TP／SL 由程式算：+55／−145", /25,017\.75/.test(tk) && /24,817\.75/.test(tk) && /AI 看圖・練習/.test(tk) && /最晚平倉/.test(tk), tk);
    ok("AI 文字不會被當成 HTML", /站回前日低<b>x<\/b>/.test(await P(`document.querySelector("#n-ai details p").textContent`)));
    const png = fs.readFileSync(path.join(data, "got.png")), sz = [png.readUInt32BE(16), png.readUInt32BE(20)], said = fs.readFileSync(path.join(data, "got.txt"), "utf8"); ok("只截左邊瀏覽器，不含右邊面板", sz[0] === w[0] && sz[1] === w[3] && png.length > 20000, `${sz}｜${w}｜${png.length}`); if (OUT) fs.copyFileSync(path.join(data, "got.png"), path.join(OUT, "ai-saw.png"));
    ok("交給 AI 的內容有計畫、沒有工具權限", /我們的計畫/.test(said) && /回放練習/.test(said) && /--tools  --strict-mcp-config/.test(said));
    ok("出單的畫面有留底", fs.readdirSync(path.join(data, "shots")).length === 1); ok("看盤中：顯示下次時間", /看盤中｜下次/.test(await text("#mon")), await text("#mon"));
    await click("#again"); ok("畫面沒變就不問 AI", await until(async () => /畫面和上次一樣/.test(await text("#mon"))), await text("#mon"));
    // 新畫面：AI 說碰到止盈，並讀到使用者亂下的單
    say({ ...hit, setup: "無", dir: "無", state: "無", ticket: "止盈", position: { symbol: "NQM26", dir: "多", qty: 2, entry: 24965, tp: null, sl: null } }); price += 60; await L("(location.reload(),1)"); await wait(900); await click("#again");
    ok("畫面上的持倉沒照計畫：指出來", await until(async () => /口數太大/.test(await text("#n-ai")) && /沒有看到停損單/.test(await text("#n-ai"))), await text("#n-ai")); ok("AI 看到止盈 → 結束這筆", J("ai.json").tickets[0].result === "止盈"); shot("2-position");
    await click("[data-t=log]"); ok("紀錄有單子和每次看到的", /前低多（練習）/.test(await text("#p-log")) && /觀望/.test(await text("#p-log"))); shot("3-log"); await click("[data-t=now]");
    // AI 失敗三次就停
    say({ fail: true }); price += 5; await L("(location.reload(),1)"); await wait(900); for (let i = 0; i < 3; i++) { await click("#again"); await until(async () => !/AI 正在看/.test(await text("#mon"))); await wait(250); } ok("AI 連續失敗 3 次 → 停止並說原因", await until(async () => /額度用完了.*已停止/.test(await text("#mon"))) && (await text("#start")) === "開始看盤", await text("#mon"));
    say(hit); price += 5; await L("(location.reload(),1)"); await wait(900); await click("#start"); await wait(60); await click("#start"); const n = J("ai.json").looks.length; await wait(1200); ok("看到一半按停止：結果作廢", J("ai.json").looks.length === n && /已停止/.test(await text("#mon")));
    // 規則引擎
    ok("規則引擎：歷史示範播完", await until(async () => /播完了/.test(await text("#srcName"))), await text("#srcName")); await click("[data-t=log]"); ok("規則引擎紀錄：3 筆、100%", await until(async () => /規則引擎（9\/8 起）[\s\S]*3[\s\S]*100%[\s\S]*\+\$1,262/.test(await text("#p-log"))), await text("#p-log"));
    await click("[data-t=set]"); shot("4-settings"); await P(`((document.querySelector("[name=earned]").value=1000),(document.querySelector("[name=below]").value=2500),document.querySelector("#fAcct button").click(),1)`); ok("帳戶：回落 2,500 有存檔", await until(async () => J("settings.json").acct.pk === 3500));
    await P(`((document.querySelector("[name=kind][value=local]").click()),document.querySelector("#fFeed button.pri").click(),1)`);
    const post = (key) => new Promise((r) => { const q = http.request({ port: 18799, host: "127.0.0.1", path: "/bar", method: "POST" }, (s) => { s.resume(); r(s.statusCode); }); q.on("error", () => r(0)); q.end(JSON.stringify({ key, s: "NQ" })); }); ok("本機即時接口：錯密碼 403", await until(async () => (await post("bad")) === 403));
    ok("延遲行情：標示落後、不要照著下", await until(async () => /行情落後/.test(await text("#srcName")) && /不要照著下單/.test(await text("#n-rule")), 25000), await text("#p-now")); shot("5-delayed");
    app.kill(); await wait(600); await open();
    ok("重開：自動回到上次網址、登入還在", await until(async () => (await L("document.querySelector('#who').textContent")) === "已登入")); ok("重開：不會自己開始看盤", (await until(() => text("#start"))) === "開始看盤"); ok("重開：AI 紀錄還在", await until(async () => J("ai.json").looks.length === n));
    await click("#clear"); await click("#clear"); await until(async () => /已清除/.test(await text("#clear"))); await go(site); ok("清除登入資料", await until(async () => (await L("document.querySelector('#who').textContent")) === "未登入"));
    app.kill(); srv.close(); fs.rmSync(data, { recursive: true, force: true }); console.log(bad ? `失敗 ${bad} 項` : "全部通過"); process.exit(bad ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
