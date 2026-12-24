// 桌面 App：左邊是獨立瀏覽器（使用者自己貼網址），右邊是判斷面板。
// 左邊只負責顯示：App 不讀它的內容，也不在上面點任何按鈕。判斷用另外的行情來源算。
const { app, BrowserWindow, WebContentsView, ipcMain, session, utilityProcess, Notification, clipboard, Menu } = require("electron");
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const { runAI } = require("./ai.js");
const ROOT = app.isPackaged ? __dirname : path.join(__dirname, ".."), CHART = "persist:chart";
if (process.env.NQDESK_DATA) app.setPath("userData", process.env.NQDESK_DATA);           // 測試用
if (!app.requestSingleInstanceLock()) app.quit();

let win, chart, child, S, snap = null, chartRect = null, aiTimer, aiBusy = false, restart;
const file = () => path.join(app.getPath("userData"), "settings.json");
const DEFAULTS = {
    url: "", panelW: 420, notify: true,
    feed: { kind: "yahoo", port: 8787, key: "", demoDay: 20260908, demoSpeed: 8 },
    acct: { startKey: 0, eq: 0, pk: 0, base: 4, resumes: [] },
    ai: { cli: "off", every: 15 }
};
function load() {
    let j = {}; try { j = JSON.parse(fs.readFileSync(file(), "utf8")); } catch { /* 第一次啟動 */ }
    S = { ...DEFAULTS, ...j, feed: { ...DEFAULTS.feed, ...j.feed }, acct: { ...DEFAULTS.acct, ...j.acct }, ai: { ...DEFAULTS.ai, ...j.ai } };
    if (!S.feed.key) S.feed.key = crypto.randomBytes(12).toString("hex");
    if (!S.acct.startKey) S.acct.startKey = require(path.join(ROOT, "autotrade", "calendar.js")).tradeKey(Date.now());
    save();
}
function save() { fs.mkdirSync(path.dirname(file()), { recursive: true }); fs.writeFileSync(file() + ".tmp", JSON.stringify(S, null, 1)); fs.renameSync(file() + ".tmp", file()); }
const tell = (type, data) => { if (win && !win.isDestroyed()) win.webContents.send("msg", { type, data }); };

// ---------- 判斷引擎（獨立程序，和命令列 advisor.js 同一支）----------
function startAdvisor() {
    clearTimeout(restart); snap = null; tell("state", null);
    if (child) { child.removeAllListeners("exit"); child.kill(); child = null; }
    const f = S.feed, args = f.kind === "demo" ? ["--demo", String(f.demoDay), "--speed", String(f.demoSpeed)]
        : ["--watch", "--dir", path.join(app.getPath("userData"), "bars"), "--account", JSON.stringify(S.acct), ...(f.kind === "local" ? ["--feed", String(f.port)] : [])];
    const c = child = utilityProcess.fork(path.join(ROOT, "autotrade", "advisor.js"), args, { env: { ...process.env, FEED_KEY: f.key }, stdio: "ignore", serviceName: "advisor" });
    c.on("message", (m) => {
        if (m.type === "state") { snap = m; tell("state", m); }
        else if (m.type === "signal") onSignal(m);
        else if (m.type === "error") tell("error", m.text);
        else if (m.type === "end") tell("demoEnd");
    });
    c.on("exit", () => { if (child !== c) return; child = null; tell("error", "判斷引擎停止，30 秒後自動重新啟動"); restart = setTimeout(startAdvisor, 30000); });
}
function onSignal(m) {
    tell("signal", m);
    if (!S.notify || m.demo || m.late > 60 || !Notification.isSupported()) return;         // 過時的訊號不通知，避免追單
    const n = new Notification({ title: `${m.dir > 0 ? "BUY" : "SELL"} ${m.qty} 口 MNQ｜${m.kind}`, body: `約 ${m.ref}\nTP ${m.tp}｜SL ${m.sl}` });
    n.on("click", () => { win.show(); win.focus(); }); n.show(); win.flashFrame(true);
}

// ---------- AI 第二意見：定期呼叫使用者電腦上的 CLI，只顯示，不影響下單票 ----------
async function askAI() {
    if (aiBusy) return; if (S.ai.cli === "off") return tell("ai", { err: "先在上面選一個 AI" }); if (!snap) return tell("ai", { err: "還沒有行情資料" });
    aiBusy = true; tell("ai", { busy: true });
    try { tell("ai", { ...(await runAI(S.ai.cli, snap)), at: Date.now(), barMs: snap.barMs }); } catch (e) { tell("ai", { err: e.message }); }
    aiBusy = false;
}
function armAI() { clearInterval(aiTimer); if (S.ai.cli !== "off" && S.ai.every > 0) aiTimer = setInterval(askAI, S.ai.every * 60000); }

// ---------- 左邊瀏覽器 ----------
const isWeb = (u) => { try { return ["http:", "https:"].includes(new URL(u).protocol); } catch { return false; } };
function toUrl(t) { t = String(t || "").trim(); const u = /^[a-z][a-z0-9+.-]*:/i.test(t) && !/^[^/]+:\d+(\/|$)/.test(t) ? t : (/^(localhost|127\.)/.test(t) ? "http://" : "https://") + t; return t && isWeb(u) && !/\s/.test(t) ? u : null; }
const popup = ({ url }) => (isWeb(url) || url === "about:blank" ? { action: "allow", overrideBrowserWindowOptions: { autoHideMenuBar: true, webPreferences: { partition: CHART, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } } } : { action: "deny" });
function makeChart() {
    const ses = session.fromPartition(CHART), allow = (p) => ["fullscreen", "clipboard-sanitized-write"].includes(p);
    ses.setPermissionRequestHandler((_, p, cb) => cb(allow(p))); ses.setPermissionCheckHandler((_, p) => allow(p));
    chart = new WebContentsView({ webPreferences: { partition: CHART, sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } });
    win.contentView.addChildView(chart); chart.setVisible(false); chart.webContents.loadURL("about:blank");
    const w = chart.webContents, nav = () => tell("nav", { url: w.getURL(), title: w.getTitle(), back: w.navigationHistory.canGoBack(), fwd: w.navigationHistory.canGoForward(), loading: w.isLoading() });
    w.setWindowOpenHandler(popup); w.on("did-create-window", (c) => c.webContents.setWindowOpenHandler(popup));
    w.on("will-navigate", (e, u) => { if (!isWeb(u)) e.preventDefault(); });
    for (const ev of ["did-navigate", "did-navigate-in-page", "page-title-updated", "did-start-loading", "did-stop-loading"]) w.on(ev, nav);
    w.on("did-navigate", (_, u) => { if (isWeb(u)) { S.url = u; save(); } });
    w.on("did-fail-load", (_, code, desc, u, main) => { if (main && code !== -3) { chart.setVisible(false); tell("navError", { url: u, text: desc }); } });
    w.on("enter-html-full-screen", () => { const b = win.getContentBounds(); chart.setBounds({ x: 0, y: 0, width: b.width, height: b.height }); }); w.on("leave-html-full-screen", place);
}
const place = () => { if (chartRect) chart.setBounds(chartRect); };
function go(u) { chart.setVisible(true); place(); chart.webContents.loadURL(u).catch(() => { /* did-fail-load 會處理 */ }); }

// ---------- 面板送來的指令 ----------
const num = (x, lo, hi, d) => (Number.isFinite(+x) ? Math.min(hi, Math.max(lo, +x)) : d);
const CMD = {
    init: () => ({ settings: S, state: snap, version: app.getVersion() }),
    rect: (r) => { chartRect = { x: Math.round(r.x), y: Math.round(r.y), width: Math.max(1, Math.round(r.width)), height: Math.max(1, Math.round(r.height)) }; place(); },
    drag: (on) => { if (S.url || chart.webContents.getURL()) chart.setVisible(!on); },
    panelW: (w) => { S.panelW = num(w, 340, 640, 420); save(); },
    open: (t) => { const u = toUrl(t); if (!u) return { err: "請貼上完整網址，例如 https://…" }; go(u); return {}; },
    back: () => chart.webContents.navigationHistory.goBack(), fwd: () => chart.webContents.navigationHistory.goForward(), reload: () => { if (S.url) { chart.setVisible(true); place(); chart.webContents.reload(); } },
    copy: (t) => clipboard.writeText(String(t).slice(0, 200)),
    clearChart: async () => { const s = session.fromPartition(CHART); await s.clearStorageData(); await s.clearCache(); S.url = ""; save(); await chart.webContents.loadURL("about:blank"); chart.webContents.navigationHistory.clear(); chart.setVisible(false); tell("nav", { url: "" }); },
    feed: (f) => { S.feed = { ...S.feed, kind: ["yahoo", "local", "demo"].includes(f.kind) ? f.kind : S.feed.kind, port: Math.round(num(f.port, 1024, 65535, S.feed.port)), demoDay: Math.round(num(f.demoDay, 20240115, 20991231, S.feed.demoDay)), demoSpeed: num(f.demoSpeed, 1, 60, S.feed.demoSpeed) }; save(); startAdvisor(); return S; },
    acct: (a) => {   // earned＝已經賺多少、below＝離最高點回落多少；重新設定就從今天重新記帳
        const eq = num(a.earned, -100000, 1000000, 0), below = num(a.below, 0, 100000, 0);
        S.acct = { startKey: require(path.join(ROOT, "autotrade", "calendar.js")).tradeKey(Date.now()), eq, pk: eq + below, base: Math.round(num(a.base, 1, 10, 4)), resumes: [] }; save(); startAdvisor(); return S;
    },
    resume: () => { S.acct.resumes.push(Math.floor((snap ? snap.barMs : Date.now()) / 60000) * 60000); save(); startAdvisor(); return S; },
    notify: (on) => { S.notify = !!on; save(); },
    ai: (a) => { S.ai = { cli: ["off", "claude", "codex"].includes(a.cli) ? a.cli : "off", every: num(a.every, 0, 240, 15) }; save(); armAI(); return S; }, askAI
};
ipcMain.handle("cmd", (e, name, arg) => { if (e.sender !== win.webContents || !Object.hasOwn(CMD, name)) throw new Error("不允許"); return CMD[name](arg); });

app.on("second-instance", () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.whenReady().then(() => {
    app.setAppUserModelId("nq.trade.desk"); load();
    win = new BrowserWindow({ width: 1480, height: 920, minWidth: 980, minHeight: 620, title: "NQ Trade Desk", backgroundColor: "#eef1ec", autoHideMenuBar: true, webPreferences: { preload: path.join(__dirname, "preload.js"), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } });
    Menu.setApplicationMenu(Menu.buildFromTemplate([{ role: "editMenu", label: "編輯" }, { label: "檢視", submenu: [
        { label: "輸入網址", accelerator: "CmdOrCtrl+L", click: () => { win.webContents.focus(); tell("focusUrl"); } }, { label: "重新整理網頁", accelerator: "F5", click: () => CMD.reload() },
        { label: "上一頁", accelerator: "Alt+Left", click: () => CMD.back() }, { label: "全螢幕", accelerator: "F11", click: () => win.setFullScreen(!win.isFullScreen()) }] }]));
    win.webContents.setWindowOpenHandler(() => ({ action: "deny" })); win.webContents.on("will-navigate", (e) => e.preventDefault());
    makeChart(); win.loadFile(path.join(__dirname, "panel", "index.html"));
    win.webContents.once("did-finish-load", () => { if (isWeb(S.url)) go(S.url); startAdvisor(); armAI(); });
    win.on("closed", () => { win = null; app.quit(); });
});
app.on("window-all-closed", () => app.quit());
app.on("before-quit", () => { clearTimeout(restart); if (child) { child.removeAllListeners("exit"); child.kill(); } });
