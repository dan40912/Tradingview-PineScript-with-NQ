// 開真的 App 測：需要 playwright（只用它控制 Electron，不裝瀏覽器）。Linux 用 xvfb-run -a node test/app.test.js
const { _electron } = require("playwright"), http = require("http"), fs = require("fs"), os = require("os"), path = require("path");
const APP = path.join(__dirname, ".."), OUT = process.env.SHOTS || ""; let bad = 0;
const ok = (n, c, x = "") => { console.log(c ? "✓" : "✗", n, x); if (!c) bad++; }, wait = (t) => new Promise((r) => setTimeout(r, t));
const until = async (f, t = 25000) => { const e = Date.now() + t; for (;;) { const v = await f().catch(() => false); if (v || Date.now() > e) return v; await wait(150); } };
(async () => {
    // 假的看盤網站：登入後設 cookie、開彈出視窗
    const srv = http.createServer((q, r) => { r.setHeader("content-type", "text/html; charset=utf-8"); if (q.url === "/login") r.setHeader("set-cookie", "sid=abc; Max-Age=86400"); r.end(`<title>測試看盤</title><body style="font:20px sans-serif;background:#102030;color:#fff"><h1>我的看盤網站</h1><p id=c>${/sid=abc/.test(q.headers.cookie || "") ? "已登入" : "未登入"}</p><script>document.title += typeof require + typeof window.desk</script>`); });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r)); const site = `http://127.0.0.1:${srv.address().port}`;
    const data = fs.mkdtempSync(path.join(os.tmpdir(), "nqdesk-"));
    fs.writeFileSync(path.join(data, "settings.json"), JSON.stringify({ feed: { kind: "demo", demoDay: 20260908, demoSpeed: 30, port: 18799, key: "testkey-0123456789" } }));
    const open = async () => { const a = await _electron.launch({ executablePath: require("electron"), args: ["--no-sandbox", APP], env: { ...process.env, NQDESK_DATA: data } }); const w = await until(async () => a.windows().find((x) => /panel\/index\.html/.test(x.url()))); w.on("pageerror", (e) => ok("面板沒有錯誤", false, e.message)); await w.waitForSelector("#panel"); return [a, w]; };
    let [a, w] = await open(); const shot = async (n) => { if (OUT) await w.screenshot({ path: path.join(OUT, n + ".png") }); };
    const left = (js) => a.evaluate(({ webContents }, j) => { const c = webContents.getAllWebContents().find((x) => /^http/.test(x.getURL())); return c ? c.executeJavaScript(j) : null; }, js);
    ok("第一次打開：左邊是空的，請使用者貼網址", await w.isVisible("#empty")); await shot("1-empty");
    // 示範日：等到下單票出現
    ok("示範：出現下單票 SELL 4 口 MNQU6", await until(async () => /SELL 4 口 MNQU6/.test(await w.innerText("#p-now")), 40000));
    const tk = await w.innerText(".tk"); ok("下單票有 TP／SL／最晚平倉／理由", /29,545\.50/.test(tk) && /29,745\.50/.test(tk) && /最晚平倉/.test(tk) && /前日高/.test(tk)); await shot("2-ticket");
    const tp = await until(() => w.evaluate(() => { const b = document.querySelectorAll(".tk [data-copy]")[1]; b.click(); return b.dataset.copy; })); await wait(200);
    ok("複製 TP（純數字，可直接貼進下單軟體）", /^\d+\.\d\d$/.test(tp) && await a.evaluate(({ clipboard }) => clipboard.readText()) === tp, tp);
    // 左邊瀏覽器
    await w.fill("#url", "javascript:alert(1)"); await w.press("#url", "Enter"); await wait(200); ok("擋掉不是網站的網址", /完整網址/.test(await w.innerText("#err")));
    await w.fill("#url", site + "/login"); await w.press("#url", "Enter"); ok("左邊打開使用者的網址", await until(async () => /測試看盤/.test(await left("document.title"))));
    ok("左邊網頁碰不到 App 內部", /undefinedundefined/.test(await left("document.title")));
    const b = await a.evaluate(({ BrowserWindow }) => { const x = BrowserWindow.getAllWindows()[0]; return { v: x.contentView.children[0].getBounds(), c: x.getContentBounds() }; }), p = await w.evaluate(() => { const r = document.querySelector("#panel").getBoundingClientRect(); return { x: r.x, w: r.width }; });
    ok("左右不重疊", b.v.x + b.v.width <= p.x && p.x + p.w <= b.c.width + 1, `左 ${b.v.width}、右 ${Math.round(p.w)}`);
    ok("示範播完", await until(async () => /播完/.test(await w.innerText("#srcName")), 30000));
    await w.click("[data-t=log]"); ok("紀錄：3 筆、100%", /3\s/.test(await w.innerText("#p-log .lv")) && /100%/.test(await w.innerText("#p-log .lv"))); await shot("3-log");
    // 帳戶設定
    await w.click("[data-t=set]"); await shot("4-settings"); await w.fill("[name=earned]", "1000"); await w.fill("[name=below]", "2500"); await w.click("#fAcct button"); const J = () => JSON.parse(fs.readFileSync(path.join(data, "settings.json"), "utf8"));
    ok("帳戶：回落 2,500 有存檔", await until(async () => J().acct.eq === 1000 && J().acct.pk === 3500));
    // 換成自己的即時行情：錯密碼 403
    await w.click("[data-t=set]"); await w.check("[name=kind][value=local]"); await w.click("#fFeed button.pri");
    const post = (key) => new Promise((r) => { const q = http.request({ port: 18799, host: "127.0.0.1", path: "/bar", method: "POST" }, (s) => { s.resume(); r(s.statusCode); }); q.on("error", () => r(0)); q.end(JSON.stringify({ key, s: "NQ" })); });
    ok("本機即時接口：錯密碼 403", await until(async () => await post("bad") === 403, 40000));
    ok("延遲行情：標示落後、提醒不要照著下", await until(async () => /落後/.test(await w.innerText("#srcName")) && (await w.click("[data-t=now]"), /不要照著下單/.test(await w.innerText("#p-now"))), 30000)); await shot("5-delayed");
    // AI：假的 CLI
    const bin = path.join(data, "bin"); fs.mkdirSync(bin); fs.writeFileSync(path.join(bin, "claude"), `#!/usr/bin/env node\nlet s="";process.stdin.on("data",d=>s+=d).on("end",()=>console.log(JSON.stringify({is_error:false,result:"好的 "+JSON.stringify({view:"觀望",reason:s.includes("六個進場點")?"資料有收到<b>x</b>":"沒資料",watch:"VAL",risk:"行情落後"})})))`, { mode: 0o755 });
    await a.evaluate((_, d) => { process.env.PATH = d + ":" + process.env.PATH; }, bin); await w.click("[data-t=ai]"); await w.selectOption("#aiCli", "claude"); await w.selectOption("#aiEvery", "0"); await w.click("#aiAsk");
    ok("AI 第二意見顯示、不執行 HTML", await until(async () => /資料有收到<b>x<\/b>/.test(await w.innerText("#aiOut")))); await shot("6-ai");
    await a.evaluate(async ({ session }) => session.fromPartition("persist:chart").cookies.flushStore()); await a.close();
    // 重開：網址和登入還在；清除後就沒了
    [a, w] = await open(); ok("重開後：自動回到上次網址、登入還在", await until(async () => /已登入/.test(await left("document.body.innerText"))));
    await w.click("[data-t=set]"); await w.click("#clear"); await w.click("#clear"); ok("清除登入資料", await until(async () => /已清除/.test(await w.innerText("#clear"))) && (await a.evaluate(({ session }) => session.fromPartition("persist:chart").cookies.get({}))).length === 0);
    await a.close(); srv.close(); console.log(bad ? `失敗 ${bad} 項` : "全部通過"); process.exit(bad ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
