const $ = (s) => document.querySelector(s), cmd = (n, a) => window.desk.cmd(n, a), N = (x, d = 2) => (x == null || Number.isNaN(x) ? "—" : x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }));
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const usd = (x) => (x < 0 ? "−$" : "+$") + N(Math.abs(x), 0), cash = (x) => (x < 0 ? "−$" : "$") + N(Math.abs(x), 0), cls = (d) => (d > 0 ? "long" : d < 0 ? "short" : "");
const clock = (ms, tz) => new Date(ms).toLocaleTimeString("zh-TW", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: tz }), et = (ms) => clock(ms, "America/New_York");
const lag = (ms) => { const m = Math.max(0, Math.round(ms / 60000)); return m < 60 ? `${m} 分鐘` : `${Math.floor(m / 60)} 小時 ${m % 60} 分鐘`; };
const day = (k) => { const s = String(k); return `${+s.slice(4, 6)}/${+s.slice(6)}`; };
let S = null, cfg = null, demoDone = false;
// 只在內容真的變了才換掉，避免按鈕按到一半被重畫
const put = (el, html) => { if (el.dataset.h !== html) { el.dataset.h = html; el.innerHTML = html; } };
const now = () => (S && S.mode === "demo" ? S.now : Date.now());

function source() {
    const el = $("#src"); if (!S) { $("#srcName").textContent = "讀取行情中…"; $("#srcText").textContent = ""; el.className = "src"; return; }
    const late = now() - S.barMs - 60000; el.className = "src " + S.mode;
    $("#srcName").textContent = S.mode === "realtime" ? "● 即時" : S.mode === "demo" ? `歷史示範 ${day(S.day)}${demoDone ? "（播完了）" : ""}` : `行情落後 ${lag(late)}`;
    $("#srcText").textContent = `${S.contract} ${N(S.price)}｜美東 ${et(S.barMs + 60000)}${S.waiting ? `｜等待補齊 ${S.waiting} 根` : ""}`;
}
const badge = (p) => { const age = (now() - p.ms) / 1000; return p.halted ? `<span class="badge">停止下單中，只做紙上</span>` : age < 60 ? `<span class="badge ok">剛成立，${Math.max(0, Math.ceil(60 - age))} 秒內有效</span>` : `<span class="badge">已過 ${lag(age * 1000)}，沒進場就不要追</span>`; };
const nowPts = (p) => `<b class="${p.nowPts >= 0 ? "pos" : "neg"}">現在 ${p.nowPts >= 0 ? "+" : "−"}${N(Math.abs(p.nowPts))} 點</b>`;
function ticket(p) {
    const row = (k, v) => `<tr><td>${k}</td><td>${v}</td><td><button data-copy="${v.replace(/,/g, "")}">複製</button></td></tr>`;
    return `<div class="card tk ${cls(p.dir)}"><h2>${p.dir > 0 ? "BUY" : "SELL"} ${p.qty} 口 ${esc(p.sym)}</h2><span class="bd"></span>${S.mode === "demo" ? ` <span class="badge">示範</span>` : ""}
<table>${row("進場（市價）約", N(p.ref))}${row("TP 限價", N(p.tp))}${row("SL 停損", N(p.sl))}<tr><td>最晚平倉</td><td>${clock(p.deadline)}</td><td class="mut">美東 ${et(p.deadline)}</td></tr></table>
<div class="kv"><span>${esc(p.kind)}｜進場 ${clock(p.ms)}</span><span class="np"></span></div><p class="mut">${esc(p.why)}</p></div>`;
}
const NOW = ["head", "tk", "plan", "watch", "lv", "acct"].map((x) => `<div id="n-${x}"></div>`).join("");
function renderNow() {
    if (!S) return; const h = S.head, a = S.account, L = S.levels, dd = a.pk - a.eq, late = S.mode === "delayed" && now() - S.barMs > 180000;
    if (!$("#n-head")) $("#p-now").innerHTML = NOW;
    const lvl = [["價值區上", L.vah], ["成交最多", L.poc], ["價值區下", L.val], ["VWAP", L.vwap], ["前日高", L.pdh], ["前日低", L.pdl], ["夜盤低", L.onLo], ["波動倍數", L.vol, 1]];
    put($("#n-head"), `<div class="card head ${cls(h.side || h.lean)}"><div class="big">${esc(h.title)}</div><p>${esc(h.text)}</p>${late ? `<p><span class="badge">這是 ${lag(now() - S.barMs - 60000)}前的狀況，不要照著下單</span></p>` : ""}${S.halted ? `<button class="wide" id="resume">我確認過了，恢復</button>` : ""}</div>`);
    put($("#n-tk"), S.positions.map(ticket).join("")); document.querySelectorAll("#n-tk .tk").forEach((el, i) => { put(el.querySelector(".bd"), badge(S.positions[i])); put(el.querySelector(".np"), nowPts(S.positions[i])); });
    put($("#n-plan"), S.plan ? `<div class="card"><h2>今天的計畫</h2>${esc(S.plan)}</div>` : "");
    put($("#n-watch"), `<div class="card"><h2>在等什麼</h2>${S.watch.map((w) => `<div class="w ${w.state} ${cls(w.dir)}"><b><span class="c">${w.dir > 0 ? "▲" : w.dir < 0 ? "▼" : "·"}</span> ${esc(w.kind)}</b><span>${esc(w.text)}</span><i>${w.dist == null || !["wait", "armed"].includes(w.state) ? "" : `差 ${N(Math.abs(w.dist), 0)}`}</i></div>`).join("")}</div>`);
    put($("#n-lv"), `<div class="card"><h2>關鍵價位</h2><div class="lv">${lvl.map(([k, v, d = 0]) => `<div><small>${k}</small>${N(v, d)}</div>`).join("")}</div></div>`);
    put($("#n-acct"), `<div class="card"><h2>帳戶（照規則全做的紙上帳）</h2>
<div class="kv"><span>目標 ${cash(a.goal)}</span><b class="${a.eq >= 0 ? "pos" : "neg"}">${usd(a.eq)}</b></div><div class="bar"><i style="width:${Math.max(0, Math.min(100, a.eq / a.goal * 100))}%"></i></div>
<div class="kv"><span>離出局還有</span><b>${cash(a.left)}</b></div><div class="bar ${a.left < a.cushion / 3 ? "lo" : ""}"><i style="width:${Math.max(0, Math.min(100, a.left / a.cushion * 100))}%"></i></div>
<div class="kv"><span>今天損益</span><b class="${a.dayUsed >= 0 ? "pos" : "neg"}">${usd(a.dayUsed)}</b></div><div class="kv"><span>今天離強平還有</span><b>${cash(a.dayLimit + Math.min(0, a.dayUsed))}</b></div>
<div class="kv"><span>下一筆口數</span><b>${S.size.qty} 口 MNQ</b></div><p class="mut">${esc((S.size.note || `基準 ${S.size.base} 口`).replace(/^（|）$/g, ""))}${dd > 0 ? `｜離最高點回落 ${cash(dd)}` : ""}</p></div>`);
}
function renderLog() {
    if (!S) return; const T = S.trades.filter((t) => !t.halted), w = T.filter((t) => t.usd > 0).length, sum = T.reduce((s, t) => s + t.usd, 0);
    const item = (t) => `<div class="lg ${cls(t.dir)}"><div class="kv"><b><span class="c">${t.dir > 0 ? "做多" : "做空"}</span> ${esc(t.kind)}</b><b class="${t.usd == null ? "" : t.usd >= 0 ? "pos" : "neg"}">${t.usd == null ? "持倉中" : t.halted ? "停機（紙上）" : usd(t.usd)}</b></div>
<p>${day(t.key)} ${clock(t.ms)} 進 ${N(t.ref)}｜${t.qty} 口｜TP ${N(t.tp)}｜SL ${N(t.sl)}${t.exitMs ? `<br>${clock(t.exitMs)} ${esc(t.result)} ${N(t.exit)}（${t.pts >= 0 ? "+" : "−"}${N(Math.abs(t.pts))} 點）` : ""}</p><p>${esc(t.why)}</p></div>`;
    put($("#p-log"), `<div class="card"><h2>進出場紀錄（${day(S.account.startKey)} 起）</h2><div class="lv"><div><small>筆數</small>${T.length}</div><div><small>勝率</small>${T.length ? N(w / T.length * 100, 0) + "%" : "—"}</div><div><small>合計</small>${T.length ? usd(sum) : "—"}</div><div><small>C1 紙上</small>${S.c1.n ? `${S.c1.n} 筆 ${usd(S.c1.usd)}` : "—"}</div></div><p class="mut">時間是你電腦的時區；日期是美東交易日（前一晚 18:00 起算）。</p></div>
<div class="card">${[...S.positions, ...[...S.trades].reverse()].map(item).join("") || `<span class="mut">還沒有交易。</span>`}</div>
<div class="card"><h2>今天看到但不做的</h2>${S.today.filter((d) => !d.take).reverse().map((d) => `<div class="lg"><b>${clock(d.ms)} ${esc(d.kind)}</b><p>${esc(d.why)}</p><p>不做：${esc(d.no)}</p></div>`).join("") || `<span class="mut">沒有。</span>`}</div>`);
}
function renderAI(d) {
    $("#aiAsk").disabled = !!d.busy; $("#aiAsk").textContent = d.busy ? "AI 正在看…" : "現在問一次"; if (d.busy) return;
    $("#aiOut").innerHTML = d.err ? `<div class="card"><span class="neg">${esc(d.err)}</span></div>` : `<div class="card head ${d.view === "做多" ? "long" : d.view === "做空" ? "short" : ""}"><div class="big">${esc(d.view)}</div><p>${esc(d.reason)}</p><p><b>接下來看：</b>${esc(d.watch)}</p><p><b>風險：</b>${esc(d.risk)}</p><p class="mut">${d.cli === "claude" ? "Claude" : "Codex"}｜${clock(d.at)} 回答，根據美東 ${et(d.barMs + 60000)} 的資料</p></div>`;
}
const render = () => { source(); if (!$("#p-now").hidden) renderNow(); if (!$("#p-log").hidden) renderLog(); };
function fill() {
    const f = $("#fFeed"), a = $("#fAcct"), k = String(cfg.feed.demoDay);
    f.kind.value = cfg.feed.kind; f.port.value = cfg.feed.port; f.demoDay.value = `${k.slice(0, 4)}-${k.slice(4, 6)}-${k.slice(6)}`; f.demoSpeed.value = cfg.feed.demoSpeed; $("#feedUrl").textContent = `http://127.0.0.1:${cfg.feed.port}/bar`;
    a.earned.value = Math.round(cfg.acct.eq); a.below.value = Math.round(cfg.acct.pk - cfg.acct.eq); a.base.value = cfg.acct.base;
    $("#aiCli").value = cfg.ai.cli; $("#aiEvery").value = String(cfg.ai.every); $("#notify").checked = cfg.notify; subs();
}
const subs = () => document.querySelectorAll("[data-k]").forEach((e) => { e.hidden = $("#fFeed").kind.value !== e.dataset.k; });
const errs = {}, fail = (t, from = "feed") => { errs[from] = t || ""; const x = Object.values(errs).filter(Boolean).join("\n"); $("#err").hidden = !x; $("#err").textContent = x; };

window.desk.on(({ type, data }) => {
    if (type === "state") { S = data; if (S) { demoDone = false; fail(S.err); fail("", "engine"); } else $("#p-now").innerHTML = `<p class="mut pad">正在讀取歷史資料，約需 10 秒…</p>`; render(); }
    if (type === "error") fail(data, "engine"); if (type === "ai") renderAI(data); if (type === "demoEnd") { demoDone = true; source(); }
    if (type === "signal") document.querySelector("[data-t=now]").click();
    if (type === "nav") { if (document.activeElement !== $("#url")) $("#url").value = /^https?:/.test(data.url) ? data.url : ""; $("#back").disabled = !data.back; $("#fwd").disabled = !data.fwd; }
    if (type === "navError") $("#emptyText").textContent = `打不開 ${data.url}（${data.text}）。請檢查網址或網路後再試一次。`;
    if (type === "focusUrl") $("#url").select();
});
const rect = () => { const r = $("#chart").getBoundingClientRect(); cmd("rect", { x: r.x, y: r.y, width: r.width, height: r.height }); };
new ResizeObserver(rect).observe($("#chart"));
$("#nav").onsubmit = async (e) => { e.preventDefault(); const r = await cmd("open", $("#url").value); fail(r.err, "nav"); if (!r.err) $("#url").blur(); };
for (const id of ["back", "fwd", "reload"]) $("#" + id).onclick = () => cmd(id);
document.querySelectorAll("[role=tab]").forEach((b) => { b.onclick = () => { document.querySelectorAll("[role=tab]").forEach((x) => { x.setAttribute("aria-selected", x === b); $("#p-" + x.dataset.t).hidden = x !== b; }); render(); }; });
$("#split").onpointerdown = (e) => { cmd("drag", true); const mv = (x) => { $("#panel").style.width = Math.min(640, Math.max(340, innerWidth - x.clientX - 3)) + "px"; }; e.target.setPointerCapture(e.pointerId); e.target.onpointermove = mv; e.target.onpointerup = () => { e.target.onpointermove = null; cmd("panelW", $("#panel").offsetWidth); cmd("drag", false); }; };
document.addEventListener("click", async (e) => {
    const c = e.target.closest("[data-copy]"); if (c) { await cmd("copy", c.dataset.copy); c.textContent = "已複製"; setTimeout(() => { c.textContent = "複製"; }, 1200); }
    if (e.target.id === "resume") cfg = await cmd("resume");
});
$("#fFeed").onchange = subs;
$("#fFeed").onsubmit = async (e) => { e.preventDefault(); const f = e.target; cfg = await cmd("feed", { kind: f.kind.value, port: f.port.value, demoDay: f.demoDay.value.replace(/-/g, ""), demoSpeed: f.demoSpeed.value }); fail(""); fail("", "engine"); fill(); document.querySelector("[data-t=now]").click(); };
$("#fAcct").onsubmit = async (e) => { e.preventDefault(); const f = e.target; cfg = await cmd("acct", { earned: f.earned.value, below: f.below.value, base: f.base.value }); fill(); document.querySelector("[data-t=now]").click(); };
$("#copyKey").onclick = async (e) => { await cmd("copy", cfg.feed.key); e.target.textContent = "已複製"; setTimeout(() => { e.target.textContent = "複製密碼"; }, 1200); };
const ai = async () => { cfg = await cmd("ai", { cli: $("#aiCli").value, every: $("#aiEvery").value }); }; $("#aiCli").onchange = ai; $("#aiEvery").onchange = ai; $("#aiAsk").onclick = () => cmd("askAI");
$("#notify").onchange = (e) => cmd("notify", e.target.checked);
$("#clear").onclick = async (e) => { const b = e.target; if (!b.dataset.sure) { b.dataset.sure = 1; b.textContent = "再按一次確定清除"; setTimeout(() => { delete b.dataset.sure; b.textContent = "清除左邊瀏覽器的登入資料"; }, 4000); return; } await cmd("clearChart"); b.textContent = "已清除"; };
setInterval(() => { source(); if (S && S.mode !== "demo" && !$("#p-now").hidden) renderNow(); }, 1000);
(async () => { const r = await cmd("init"); cfg = r.settings; S = r.state; $("#panel").style.width = cfg.panelW + "px"; $("#ver").textContent = `版本 ${r.version}`; fill(); render(); rect(); })();
