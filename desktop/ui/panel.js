const $ = (s) => document.querySelector(s), $$ = (s) => document.querySelectorAll(s), cmd = (n, a) => window.desk.cmd(n, a);
const N = (x, d = 2) => (x == null || Number.isNaN(x) ? "—" : x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const usd = (x) => (x < 0 ? "−$" : "+$") + N(Math.abs(x), 0), cash = (x) => (x < 0 ? "−$" : "$") + N(Math.abs(x), 0), pts = (x) => (x >= 0 ? "+" : "−") + N(Math.abs(x)) + " 點", cls = (d) => (d > 0 ? "long" : d < 0 ? "short" : "");
const clock = (ms, tz, sec) => new Date(ms).toLocaleTimeString("zh-TW", { hour: "2-digit", minute: "2-digit", ...(sec ? { second: "2-digit" } : {}), hour12: false, timeZone: tz }), et = (ms) => clock(ms, "America/New_York");
const lag = (ms) => { const m = Math.max(0, Math.round(ms / 60000)); return m < 60 ? `${m} 分鐘` : `${Math.floor(m / 60)} 小時 ${m % 60} 分鐘`; };
const day = (k) => { const s = String(k); return `${+s.slice(4, 6)}/${+s.slice(6)}`; }, AI = { claude: "Claude", codex: "Codex" };
let S = null, cfg = null, B = { tickets: [], looks: [] }, M = { on: false }, demoDone = false;
const now = () => (S && S.mode === "demo" ? S.now : Date.now());
// 只在內容真的變了才換掉，避免按鈕按到一半被重畫
const put = (el, html) => { if (el.dataset.h !== html) { el.dataset.h = html; el.innerHTML = html; } };

// ---------- 開始／停止 ----------
function renderMon() {
    const b = $("#start"), t = $("#mon"), left = Math.max(0, Math.round((M.next - Date.now()) / 1000));
    b.textContent = M.on ? "停止看盤" : "開始看盤"; b.classList.toggle("on", !!M.on);
    $("#again").hidden = !M.on || !!M.busy; t.className = M.err ? "bad" : ""; t.textContent = M.err ? M.err + (M.on && M.next ? `｜${left} 秒後再試` : "") : !M.on ? "已停止。" : M.busy ? "AI 正在看左邊的畫面…" : `看盤中｜下次 ${clock(M.next, undefined, true)}（${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")} 後）${M.note ? "｜" + M.note : ""}`;
}
// ---------- AI 的結論 ----------
function renderAI() {
    const v = B.looks[0]; if (!v) return put($("#n-ai"), "");
    const old = Date.now() - v.at > 6 * 60000;
    put($("#n-ai"), `<div class="card head ${cls(v.side || v.lean)}"><div class="big-t">${esc(v.title)}${v.practice ? ` <span class="badge">練習</span>` : ""}</div><p>${esc(v.text)}</p>
${v.blocks.length ? `<div class="box no"><p><b>AI 覺得可以，但程式檢查沒過：</b></p>${v.blocks.map((x) => `<p>・${esc(x)}</p>`).join("")}</div>` : ""}${v.warns.length ? `<div class="box">${v.warns.map((x) => `<p>${esc(x)}</p>`).join("")}</div>` : ""}
${v.next ? `<p><b>接下來：</b>${esc(v.next)}</p>` : ""}<p class="mut">${AI[v.cli] || ""} 在 ${clock(v.at, undefined, true)}（美東 ${et(v.at)}）看的｜${esc(v.symbol)} ${esc(v.interval)}｜${N(v.price)}${old ? `<br><span class="badge">這是 ${lag(Date.now() - v.at)}前的判斷</span>` : ""}</p>
<details><summary>AI 看到什麼</summary><p>${esc(v.see)}</p>${v.checks.map((c) => `<div class="ck"><span class="${c.ok ? "pos" : "neg"}">${c.ok ? "✓" : "✗"}</span><b>${esc(c.rule)}</b><small>${esc(c.seen)}</small></div>`).join("")}<img src="shot.png?${v.at}" alt="AI 上次看到的畫面"></details></div>
${v.position ? `<div class="card"><h2>你畫面上的持倉</h2><div class="kv"><b class="${cls(/多/.test(v.position.dir) ? 1 : -1)}"><span class="c">${esc(v.position.dir)}</span> ${N(v.position.qty, 0)} 口 @ ${N(v.position.entry)}</b><span>TP ${N(v.position.tp)}｜SL ${N(v.position.sl)}</span></div>${v.issues.length ? `<div class="box no">${v.issues.map((x) => `<p>・${esc(x)}</p>`).join("")}</div>` : `<p class="pos">照計畫。</p>`}</div>` : ""}`);
}
const badge = (p) => { const age = ((p.ai ? Date.now() : now()) - p.ms) / 1000; return p.halted ? `<span class="badge">停止下單中，只做紙上</span>` : age < 60 ? `<span class="badge ok">剛成立，${Math.max(0, Math.ceil(60 - age))} 秒內有效</span>` : `<span class="badge">已過 ${lag(age * 1000)}，沒進場就不要追</span>`; };
function ticket(p) {
    const row = (k, v) => `<tr><td>${k}</td><td>${v}</td><td><button data-copy="${v.replace(/,/g, "")}">複製</button></td></tr>`;
    return `<div class="card tk ${cls(p.dir)}"><h2>${p.dir > 0 ? "BUY" : "SELL"} ${p.qty} 口 ${esc(p.sym)}</h2><span class="bd"></span> <span class="badge">${p.ai ? "AI 看圖" : "規則引擎"}${p.practice ? "・練習" : !p.ai && S.mode === "demo" ? "・示範" : ""}</span>
<table>${row("進場（市價）約", N(p.ref))}${row("TP 限價", N(p.tp))}${row("SL 停損", N(p.sl))}<tr><td>最晚平倉</td><td>${clock(p.deadline)}</td><td class="mut">美東 ${et(p.deadline)}</td></tr></table>
<div class="kv"><span>${esc(p.kind)}｜進場 ${clock(p.ms)}</span><span class="np"></span></div>${p.unchecked ? `<div class="box">程式還沒有今天的價位，這筆只有 AI 看圖，沒有核對。</div>` : ""}<p class="mut">${esc(p.why)}</p></div>`;
}
function renderTk() {
    const px = B.looks[0]?.price, A = B.tickets.filter((t) => !t.result && Date.now() < t.deadline && t.practice === !!cfg?.ai.practice).slice(-2).reverse().map((t) => ({ ...t, ai: true, nowPts: px ? t.dir * (px - t.ref) : null })), L = [...A, ...(S ? S.positions : [])];
    put($("#n-tk"), L.map(ticket).join("")); $$("#n-tk .tk").forEach((el, i) => { put(el.querySelector(".bd"), badge(L[i])); put(el.querySelector(".np"), L[i].nowPts == null ? "" : `<b class="${L[i].nowPts >= 0 ? "pos" : "neg"}">現在 ${pts(L[i].nowPts)}</b>`); });
}
// ---------- 規則引擎 ----------
function source() {
    const el = $("#src"); if (!S) { $("#srcName").textContent = "規則引擎：讀取行情中…"; $("#srcText").textContent = ""; el.className = "src"; return; }
    el.className = "src " + S.mode;
    $("#srcName").textContent = S.mode === "realtime" ? "規則引擎：即時" : S.mode === "demo" ? `規則引擎：歷史示範 ${day(S.day)}${demoDone ? "（播完了）" : ""}` : `規則引擎：行情落後 ${lag(now() - S.barMs - 60000)}`;
    $("#srcText").textContent = `${S.contract} ${N(S.price)}｜美東 ${et(S.barMs + 60000)}${S.waiting ? `｜等待補齊 ${S.waiting} 根` : ""}`;
}
const RULE = ["head", "plan", "watch", "lv", "acct"].map((x) => `<div id="r-${x}"></div>`).join("");
function renderRule() {
    if (!S) return put($("#n-rule"), `<p class="mut pad">正在讀取歷史資料…</p>`);
    const h = S.head, a = S.account, L = S.levels, dd = a.pk - a.eq, late = S.mode === "delayed" && now() - S.barMs > 180000; put($("#n-rule"), RULE);
    const lvl = [["價值區上", L.vah], ["成交最多", L.poc], ["價值區下", L.val], ["VWAP", L.vwap], ["前日高", L.pdh], ["前日低", L.pdl], ["夜盤低", L.onLo], ["波動倍數", L.vol, 1]];
    put($("#r-head"), `<div class="card ${cls(h.side || h.lean)}"><h2 class="c">${esc(h.title)}</h2><p>${esc(h.text)}</p>${late ? `<span class="badge">這是 ${lag(now() - S.barMs - 60000)}前的狀況，不要照著下單</span>` : ""}${S.halted ? `<button class="wide" id="resume">我確認過了，恢復</button>` : ""}</div>`);
    put($("#r-plan"), S.plan ? `<div class="card"><h2>今天的計畫</h2>${esc(S.plan)}</div>` : "");
    put($("#r-watch"), `<div class="card"><h2>在等什麼</h2>${S.watch.map((w) => `<div class="w ${w.state} ${cls(w.dir)}"><b><span class="c">${w.dir > 0 ? "▲" : w.dir < 0 ? "▼" : "·"}</span> ${esc(w.kind)}</b><span>${esc(w.text)}</span><i>${w.dist == null || !["wait", "armed"].includes(w.state) ? "" : `差 ${N(Math.abs(w.dist), 0)}`}</i></div>`).join("")}</div>`);
    put($("#r-lv"), `<div class="card"><h2>關鍵價位</h2><div class="lv">${lvl.map(([k, v, d = 0]) => `<div><small>${k}</small>${N(v, d)}</div>`).join("")}</div></div>`);
    put($("#r-acct"), `<div class="card"><h2>帳戶（照規則全做的紙上帳）</h2>
<div class="kv"><span>目標 ${cash(a.goal)}</span><b class="${a.eq >= 0 ? "pos" : "neg"}">${usd(a.eq)}</b></div><div class="bar"><i style="width:${Math.max(0, Math.min(100, a.eq / a.goal * 100))}%"></i></div>
<div class="kv"><span>離出局還有</span><b>${cash(a.left)}</b></div><div class="bar ${a.left < a.cushion / 3 ? "lo" : ""}"><i style="width:${Math.max(0, Math.min(100, a.left / a.cushion * 100))}%"></i></div>
<div class="kv"><span>今天損益</span><b class="${a.dayUsed >= 0 ? "pos" : "neg"}">${usd(a.dayUsed)}</b></div><div class="kv"><span>今天離強平還有</span><b>${cash(a.dayLimit + Math.min(0, a.dayUsed))}</b></div>
<div class="kv"><span>下一筆口數</span><b>${S.size.qty} 口 MNQ</b></div><p class="mut">${esc((S.size.note || `基準 ${S.size.base} 口`).replace(/^（|）$/g, ""))}${dd > 0 ? `｜離最高點回落 ${cash(dd)}` : ""}</p></div>`);
}
// ---------- 紀錄 ----------
function renderLog() {
    const stat = (T) => { const w = T.filter((t) => t.usd > 0).length; return `<div class="lv"><div><small>筆數</small>${T.length}</div><div><small>勝率</small>${T.length ? N(w / T.length * 100, 0) + "%" : "—"}</div><div><small>合計</small>${T.length ? usd(T.reduce((s, t) => s + t.usd, 0)) : "—"}</div></div>`; };
    const item = (t) => `<div class="lg ${cls(t.dir)}"><div class="kv"><b><span class="c">${t.dir > 0 ? "做多" : "做空"}</span> ${esc(t.kind)}${t.practice ? "（練習）" : ""}</b><b class="${t.usd == null ? "" : t.usd >= 0 ? "pos" : "neg"}">${t.usd == null ? (t.practice === undefined ? "持倉中" : t.practice ? "不計成績" : "還沒結果") : t.halted ? "停機（紙上）" : usd(t.usd)}</b></div>
<p>${day(t.key)} ${clock(t.ms)} 進 ${N(t.ref)}｜${t.qty} 口｜TP ${N(t.tp)}｜SL ${N(t.sl)}${t.exitMs ? `<br>${clock(t.exitMs)} ${esc(t.result)} ${N(t.exit)}（${pts(t.pts)}）${t.sure === false ? "・AI 看圖判定，還沒用 K 棒核對" : ""}` : ""}</p><p>${esc(t.why)}</p></div>`;
    const real = B.tickets.filter((t) => !t.practice), rule = S ? S.trades.filter((t) => !t.halted) : [];
    put($("#p-log"), `<div class="card"><h2>AI 看圖的單</h2>${stat(real.filter((t) => t.usd != null))}<p class="mut">照單全做的紙上結果，之後會用 1 分K 核對。時間是你電腦的時區，日期是美東交易日。</p>${[...B.tickets].reverse().slice(0, 40).map(item).join("") || `<span class="mut">還沒有。</span>`}</div>
<div class="card"><h2>AI 每次看到的</h2>${B.looks.slice(0, 40).map((v) => `<div class="lg ${cls(v.side || v.lean)}"><div class="kv"><b class="c">${esc(v.title)}</b><span class="mut">${clock(v.at, undefined, true)}｜${N(v.price)}</span></div><p>${esc(v.text)}</p>${v.blocks.length ? `<p class="neg">程式擋下：${v.blocks.map(esc).join("；")}</p>` : ""}</div>`).join("") || `<span class="mut">還沒有。</span>`}</div>
${S ? `<div class="card"><h2>規則引擎（${day(S.account.startKey)} 起）</h2>${stat(rule)}${S.c1.n ? `<p class="mut">C1 紙上：${S.c1.n} 筆 ${usd(S.c1.usd)}</p>` : ""}${[...S.positions, ...[...S.trades].reverse()].map(item).join("") || `<span class="mut">還沒有交易。</span>`}</div>
<div class="card"><h2>規則引擎今天不做的</h2>${S.today.filter((d) => !d.take).reverse().map((d) => `<div class="lg"><b>${clock(d.ms)} ${esc(d.kind)}</b><p>${esc(d.why)}</p><p>不做：${esc(d.no)}</p></div>`).join("") || `<span class="mut">沒有。</span>`}</div>` : ""}`);
}
const render = () => { renderMon(); source(); if (!$("#p-now").hidden) { renderAI(); renderTk(); renderRule(); } if (!$("#p-log").hidden) renderLog(); };
function fill() {
    const f = $("#fFeed"), a = $("#fAcct"), k = String(cfg.feed.demoDay);
    f.kind.value = cfg.feed.kind; f.port.value = cfg.feed.port; f.demoDay.value = `${k.slice(0, 4)}-${k.slice(4, 6)}-${k.slice(6)}`; f.demoSpeed.value = cfg.feed.demoSpeed; $("#feedUrl").textContent = `http://127.0.0.1:${cfg.feed.port}/bar`;
    a.earned.value = Math.round(cfg.acct.eq); a.below.value = Math.round(cfg.acct.pk - cfg.acct.eq); a.base.value = cfg.acct.base;
    $("#cli").value = cfg.ai.cli; $("#every").value = String(cfg.ai.every); $("#practice").checked = cfg.ai.practice; $("#sessionOnly").checked = cfg.ai.sessionOnly; $("#notify").checked = cfg.notify; subs();
}
const subs = () => $$("[data-k]").forEach((e) => { e.hidden = $("#fFeed").kind.value !== e.dataset.k; });
const errs = {}, fail = (t, from) => { errs[from] = t || ""; const x = Object.values(errs).filter(Boolean).join("\n"); $("#err").hidden = !x; $("#err").textContent = x; };
const tab = (t) => $(`[data-t=${t}]`).click();

window.desk.on(({ type, data }) => {
    if (type === "state") { S = data; demoDone = false; if (S) { fail(S.err, "feed"); fail("", "engine"); } render(); }
    if (type === "book") { const n = B.looks[0]?.at; B = data; if (B.looks[0]?.ticket && B.looks[0].at !== n) tab("now"); render(); }
    if (type === "mon") { M = data; renderMon(); }
    if (type === "error") fail(data, "engine"); if (type === "demoEnd") { demoDone = true; source(); }
});
$$("[role=tab]").forEach((b) => { b.onclick = () => { $$("[role=tab]").forEach((x) => { x.setAttribute("aria-selected", x === b); $("#p-" + x.dataset.t).hidden = x !== b; }); render(); }; });
// 拖曳：面板自己會跟著動，所以用螢幕座標算
$("#split").onpointerdown = (e) => {
    const x0 = e.screenX, w0 = innerWidth, el = e.currentTarget; let want = 0; el.setPointerCapture(e.pointerId);
    el.onpointermove = (m) => { if (!want) requestAnimationFrame(() => { cmd("panelW", want); want = 0; }); want = Math.min(640, Math.max(340, w0 + x0 - m.screenX)); };
    el.onpointerup = () => { el.onpointermove = null; setTimeout(() => cmd("panelWDone"), 60); };
};
const copy = (t, b) => { const i = document.createElement("textarea"), o = b.textContent; i.value = t; document.body.append(i); i.select(); document.execCommand("copy"); i.remove(); b.textContent = "已複製"; setTimeout(() => { b.textContent = o === "已複製" ? "複製" : o; }, 1200); };
document.addEventListener("click", async (e) => { const c = e.target.closest("[data-copy]"); if (c) copy(c.dataset.copy, c); if (e.target.id === "resume") cfg = await cmd("resume"); });
$("#copyKey").onclick = (e) => copy(cfg.feed.key, e.target);
$("#start").onclick = () => cmd("start", !M.on); $("#again").onclick = () => cmd("lookNow");
const ai = async () => { cfg = await cmd("ai", { cli: $("#cli").value, every: $("#every").value, practice: $("#practice").checked, sessionOnly: $("#sessionOnly").checked }); render(); };
for (const id of ["cli", "every", "practice", "sessionOnly"]) $("#" + id).onchange = ai;
$("#notify").onchange = (e) => cmd("notify", e.target.checked);
$("#fFeed").onchange = subs;
$("#fFeed").onsubmit = async (e) => { e.preventDefault(); const f = e.target; cfg = await cmd("feed", { kind: f.kind.value, port: f.port.value, demoDay: f.demoDay.value.replace(/-/g, ""), demoSpeed: f.demoSpeed.value }); fail("", "feed"); fail("", "engine"); fill(); tab("now"); };
$("#fAcct").onsubmit = async (e) => { e.preventDefault(); const f = e.target; cfg = await cmd("acct", { earned: f.earned.value, below: f.below.value, base: f.base.value }); fill(); tab("now"); };
$("#clear").onclick = async (e) => { const b = e.target; if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = "再按一次確定清除"; setTimeout(() => { delete b.dataset.sure; if (b.textContent !== "已清除") b.textContent = "清除登入資料"; }, 4000); return; } await cmd("clearChart"); b.textContent = "已清除"; };
setInterval(() => { renderMon(); source(); if (!$("#p-now").hidden) { renderAI(); renderTk(); renderRule(); } }, 1000);
cmd("init").then((r) => { cfg = r.settings; S = r.state; B = r.book; $("#ver").textContent = `版本 ${r.version}`; fill(); render(); });
