//! 視窗：上面網址列、左邊瀏覽器（使用者自己貼網址）、右邊面板。
//! 左邊瀏覽器和面板完全分開：它碰不到 App 的指令，App 也不會在上面點任何東西；只有按「開始看盤」後才會定期截圖。
use crate::{advisor::*, ai, cal::*, judge::*, runner::*, shot};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{borrow::Cow, collections::hash_map::DefaultHasher, fs, hash::{Hash, Hasher}, io::Write, path::PathBuf, sync::{Arc, Mutex}, time::{Duration, Instant}};
use tao::{dpi::{LogicalPosition, LogicalSize}, event::{Event as Ev, StartCause, WindowEvent}, event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy}, window::{UserAttentionType, Window, WindowBuilder}};
use wry::{http::Response, NewWindowResponse, PageLoadEvent, PermissionKind, PermissionResponse, Rect, WebContext, WebView, WebViewBuilder};

const BAR_H: f64 = 50.0;
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct AiCfg { pub cli: String, pub every: i64, pub practice: bool, pub session_only: bool }
impl Default for AiCfg { fn default() -> Self { Self { cli: "claude".into(), every: 5, practice: false, session_only: true } } }
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Settings { pub url: String, pub panel_w: f64, pub notify: bool, pub feed: Feed, pub acct: Acct, pub ai: AiCfg }
impl Default for Settings { fn default() -> Self { Self { url: String::new(), panel_w: 430.0, notify: true, feed: Feed::default(), acct: Acct::default(), ai: AiCfg::default() } } }

#[derive(Debug)]
pub enum User { Ipc(String), Engine(u64, Box<Msg2>), Shot(Result<Vec<u8>, String>), Ai(u64, Box<Result<Look, String>>, f64), Load(bool, String), Title(String), #[cfg(feature = "testhook")] Test(Value, std::sync::mpsc::Sender<String>) }
pub struct Msg2(Event);
impl std::fmt::Debug for Msg2 { fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result { f.write_str("Event") } }

#[derive(Default, Serialize, Deserialize)]
#[serde(default)]
struct Book { tickets: Vec<Ticket>, looks: Vec<Verdict> }
#[derive(Default)]
struct Monitor { on: bool, busy: bool, seq: u64, next: i64, fails: u32, hash: u64, at: i64, prev: Option<String>, err: String, note: String, open_id: String }

struct App {
    win: Window, bar: WebView, chart: WebView, panel: WebView, proxy: EventLoopProxy<User>,
    dir: PathBuf, repo: PathBuf, s: Settings, book: Book, state: Option<Box<State>>, engine: Option<Handle>, gen: u64,
    m: Monitor, title: String, home: bool, png: Arc<Mutex<Vec<u8>>>,
}

fn write(p: &PathBuf, v: &impl Serialize) { let t = p.with_extension("tmp"); if let Ok(mut f) = fs::File::create(&t) { if f.write_all(&serde_json::to_vec_pretty(v).unwrap_or_default()).is_ok() { let _ = fs::rename(&t, p); } } }
fn read<T: for<'a> Deserialize<'a> + Default>(p: PathBuf) -> T { fs::read(p).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or_default() }
fn is_web(u: &str) -> bool { let u = u.to_ascii_lowercase(); u.starts_with("http://") || u.starts_with("https://") }
/// 使用者貼的文字 → 網址
pub fn to_url(t: &str) -> Option<String> {
    let t = t.trim(); if t.is_empty() || t.contains(char::is_whitespace) { return None; }
    if is_web(t) { return (t.splitn(2, "//").nth(1)?.len() > 2).then(|| t.into()); }
    let host = t.split(['/', '?', '#']).next()?; let (name, port) = host.split_once(':').map_or((host, None), |(a, b)| (a, Some(b)));
    if port.is_some_and(|p| p.is_empty() || !p.bytes().all(|b| b.is_ascii_digit())) { return None; } // javascript:、file: 之類
    let local = name == "localhost" || name.starts_with("127.");
    (local || (name.contains('.') && !name.starts_with('.') && !name.ends_with('.'))).then(|| format!("{}://{t}", if local { "http" } else { "https" }))
}
fn random_key() -> String { let mut b = [0u8; 12]; getrandom::fill(&mut b).expect("亂數"); b.iter().map(|x| format!("{x:02x}")).collect() }

impl App {
    fn save(&self) { write(&self.dir.join("settings.json"), &self.s); }
    fn save_book(&self) { write(&self.dir.join("ai.json"), &self.book); }
    fn tell(&self, kind: &str, data: impl Serialize) {
        let j = serde_json::to_string(&json!({ "type": kind, "data": data })).unwrap_or_default().replace('<', "\\u003c");
        for w in [&self.bar, &self.panel] { let _ = w.evaluate_script(&format!("window.__msg&&window.__msg({j})")); }
    }
    fn layout(&self) {
        let z = self.win.inner_size().to_logical::<f64>(self.win.scale_factor());
        let pw = self.s.panel_w.clamp(340.0, 640.0).min((z.width - 300.0).max(200.0)); let h = (z.height - BAR_H).max(50.0);
        let set = |w: &WebView, x: f64, y: f64, ww: f64, hh: f64| { let _ = w.set_bounds(Rect { position: LogicalPosition::new(x, y).into(), size: LogicalSize::new(ww.max(1.0), hh.max(1.0)).into() }); };
        set(&self.bar, 0.0, 0.0, z.width, BAR_H); set(&self.chart, 0.0, BAR_H, z.width - pw, h); set(&self.panel, z.width - pw, BAR_H, pw, h);
    }
    fn nav(&self) { let u = self.chart.url().unwrap_or_default(); self.tell("nav", json!({ "url": if self.home || !is_web(&u) { "" } else { &u }, "title": self.title, "back": self.chart.can_go_back().unwrap_or(false), "fwd": self.chart.can_go_forward().unwrap_or(false) })); }
    fn go(&mut self, u: &str) { self.home = false; let _ = self.chart.load_url(u); let _ = self.chart.focus(); }
    fn go_home(&mut self) { self.home = true; self.title.clear(); let _ = self.chart.load_html(include_str!("../ui/home.html")); }

    fn restart(&mut self) {
        self.engine = None; self.gen += 1; self.state = None; self.tell("state", Value::Null);
        let (p, g) = (self.proxy.clone(), self.gen);
        self.engine = Some(spawn(self.s.feed.clone(), self.s.acct.clone(), self.repo.clone(), self.dir.join("bars"), move |e| { let _ = p.send_event(User::Engine(g, Box::new(Msg2(e)))); }));
    }
    fn on_engine(&mut self, e: Event) {
        match e {
            Event::State(s) => { self.tell("state", &s); let live = s.mode != "demo"; self.state = Some(s); if live { self.settle(); } }
            Event::Signal(s) => { self.tell("signal", &s); if !s.demo && s.late <= 60 { self.alert(); } } // 過時的訊號不提醒，避免追單
            Event::Error(e) => self.tell("error", e), Event::End => self.tell("demoEnd", Value::Null),
        }
    }
    /// 用後來到的 1 分K 核對 AI 的單
    fn settle(&mut self) {
        let Some(h) = &self.engine else { return }; let Ok(b) = h.recent.lock() else { return };
        let n = self.book.tickets.iter_mut().map(|t| settle(t, &b)).filter(|x| *x).count(); drop(b);
        if n > 0 { self.save_book(); self.tell("book", self.book_json()); }
    }
    fn alert(&self) { if self.s.notify { self.win.request_user_attention(Some(UserAttentionType::Critical)); #[cfg(windows)] unsafe { let _ = windows::Win32::System::Diagnostics::Debug::MessageBeep(windows::Win32::UI::WindowsAndMessaging::MB_ICONEXCLAMATION); } } }

    // ---------- 看盤 ----------
    fn mon(&self) { let m = &self.m; self.tell("mon", json!({ "on": m.on, "busy": m.busy, "next": m.next, "err": m.err, "note": m.note })); }
    fn start(&mut self, on: bool) {
        self.m = Monitor { on, seq: self.m.seq + 1, ..Default::default() };
        if on { self.look(true); } else { self.mon(); }
    }
    fn schedule(&mut self) { self.m.next = next_look(now_ms(), self.s.ai.every); self.mon(); }
    fn tick(&mut self) { if self.m.on && !self.m.busy && self.m.next > 0 && now_ms() >= self.m.next { self.look(false); } }
    fn look(&mut self, first: bool) {
        if self.m.busy { return; } let now = now_ms(); self.m.note.clear();
        if self.home || self.s.url.is_empty() { self.m.on = false; self.m.err = "左邊還沒有開網頁，請先貼上看盤網址".into(); return self.mon(); }
        let open = self.open_ticket(now).is_some();
        if !first && !self.s.ai.practice && self.s.ai.session_only && !watching(now) && !open { self.m.note = "現在不是進場時段，先不看（省用量）".into(); return self.schedule(); }
        self.m.busy = true; self.mon(); let p = self.proxy.clone();
        shot::capture(&self.chart, Box::new(move |r| { let _ = p.send_event(User::Shot(r)); }));
    }
    fn open_ticket(&self, now: i64) -> Option<&Ticket> { self.book.tickets.iter().rev().find(|t| t.practice == self.s.ai.practice && t.result.is_empty() && now < t.deadline) }
    fn on_shot(&mut self, r: Result<Vec<u8>, String>) {
        if !self.m.busy { return; } let now = now_ms();
        let png = match r { Ok(p) if p.len() > 4_500_000 => return self.fail("畫面太大，請把視窗縮小一點".into()), Ok(p) if !p.is_empty() => p, Ok(_) => return self.fail("截圖是空的".into()), Err(e) => return self.fail(e) };
        let mut h = DefaultHasher::new(); png.hash(&mut h); let h = h.finish();
        if h == self.m.hash { self.m.busy = false; self.m.note = "畫面和上次一樣，略過".into(); return self.schedule(); }
        self.m.hash = h; self.m.at = now;
        if let Ok(mut p) = self.png.lock() { *p = png.clone(); }
        let pr = self.s.ai.practice; let st = self.state.as_deref(); let open = self.open_ticket(now).cloned(); self.m.open_id = open.as_ref().map(|t| t.id.clone()).unwrap_or_default();
        let key = trade_key(now); let used = self.book.tickets.iter().filter(|t| !pr && !t.practice && t.key == key).map(|t| t.kind.clone()).collect();
        let ok = st.is_some_and(|s| if pr { s.mode == "demo" } else { levels_ok(s, now) });
        let text = ai::prompt(&ai::Ask { now, practice: pr, levels_ok: ok, title: &self.title, state: st, prev: self.m.prev.as_deref(), open: open.as_ref(), used });
        let (p, cli, dir, seq) = (self.proxy.clone(), self.s.ai.cli.clone(), self.dir.clone(), self.m.seq);
        std::thread::spawn(move || { let t = Instant::now(); let r = ai::look(&cli, &png, &text, &dir); let _ = p.send_event(User::Ai(seq, Box::new(r), t.elapsed().as_secs_f64())); });
    }
    fn fail(&mut self, e: String) {
        self.m.busy = false; self.m.fails += 1; self.m.err = e; self.m.hash = 0;
        if self.m.fails >= 3 { self.m.on = false; self.m.err += "。連續 3 次失敗，已停止"; }
        self.schedule();
    }
    fn on_ai(&mut self, seq: u64, r: Result<Look, String>, secs: f64) {
        if seq != self.m.seq { return; } // 已經按停止
        let l = match r { Ok(l) => l, Err(e) => return self.fail(e) }; let now = self.m.at; // 從截圖那一刻算起
        self.m.fails = 0; self.m.err.clear(); self.m.busy = false;
        self.m.prev = Some(format!("美東 {}：{}（{}／{}）", hhmm(now), l.see, l.setup, l.state).chars().take(300).collect());
        let id = std::mem::take(&mut self.m.open_id);
        if let Some(t) = self.book.tickets.iter_mut().find(|t| t.id == id) { seen_result(t, &l.ticket, now); }
        let mut v = judge(l, &Ctx { now, practice: self.s.ai.practice, state: self.state.as_deref(), tickets: &self.book.tickets });
        v.cli = self.s.ai.cli.clone(); v.secs = secs;
        if let Some(t) = &v.ticket { self.book.tickets.push(t.clone()); let n = self.book.tickets.len(); if n > 500 { self.book.tickets.drain(..n - 500); } self.keep_shot(&t.id); }
        if v.ticket.is_some() || !v.issues.is_empty() { self.alert(); }
        self.book.looks.push(v); let n = self.book.looks.len(); if n > 300 { self.book.looks.drain(..n - 300); }
        self.save_book(); self.tell("book", self.book_json()); self.schedule();
    }
    /// 有出單的那張畫面留在本機，方便事後對照
    fn keep_shot(&self, id: &str) { let d = self.dir.join("shots"); let _ = fs::create_dir_all(&d); if let Ok(p) = self.png.lock() { let _ = fs::write(d.join(format!("{id}.png")), &*p); } }
    fn book_json(&self) -> Value { json!({ "tickets": self.book.tickets, "looks": self.book.looks.iter().rev().take(60).collect::<Vec<_>>(), "shot": now_ms() }) }

    // ---------- 面板送來的指令 ----------
    fn cmd(&mut self, name: &str, a: &Value) -> Value {
        let num = |v: &Value, lo: f64, hi: f64, d: f64| v.as_f64().or_else(|| v.as_str()?.trim().parse().ok()).filter(|x| x.is_finite()).map_or(d, |x| x.clamp(lo, hi));
        match name {
            "init" => { self.nav(); self.mon(); return json!({ "settings": self.s, "state": self.state, "book": self.book_json(), "version": env!("CARGO_PKG_VERSION") }); }
            "panelW" => { self.s.panel_w = num(a, 340.0, 640.0, 430.0); self.layout(); }
            "panelWDone" => self.save(),
            "open" => { let Some(u) = to_url(a.as_str().unwrap_or("")) else { return json!({ "err": "請貼上完整網址，例如 https://…" }) }; self.s.url = u.clone(); self.save(); self.go(&u); return json!({}); }
            "back" => { let _ = self.chart.go_back(); } "fwd" => { let _ = self.chart.go_forward(); } "reload" => { if !self.home { let _ = self.chart.reload(); } }
            "clearChart" => { self.start(false); let _ = self.chart.clear_all_browsing_data(); self.s.url.clear(); self.save(); self.go_home(); self.nav(); }
            "start" => self.start(a.as_bool().unwrap_or(false)), "lookNow" => if self.m.on { self.look(true) },
            "ai" => {
                let x = &mut self.s.ai; if let Some(c) = a["cli"].as_str().filter(|c| ["claude", "codex"].contains(c)) { x.cli = c.into(); }
                x.every = num(&a["every"], 1.0, 60.0, x.every as f64) as i64; x.practice = a["practice"].as_bool().unwrap_or(x.practice); x.session_only = a["sessionOnly"].as_bool().unwrap_or(x.session_only);
                self.save(); if self.m.on && !self.m.busy { self.schedule(); }
            }
            "feed" => {
                let f = &mut self.s.feed; if let Some(k) = a["kind"].as_str().filter(|k| ["yahoo", "local", "demo"].contains(k)) { f.kind = k.into(); }
                f.port = num(&a["port"], 1024.0, 65535.0, f.port as f64) as u16; f.demo_day = num(&a["demoDay"], 20240115.0, 20991231.0, f.demo_day as f64) as i64; f.demo_speed = num(&a["demoSpeed"], 1.0, 60.0, f.demo_speed);
                self.save(); self.restart();
            }
            "acct" => { let (eq, below) = (num(&a["earned"], -1e5, 1e6, 0.0), num(&a["below"], 0.0, 1e5, 0.0)); self.s.acct = Acct { start_key: trade_key(now_ms()), eq, pk: eq + below, base: num(&a["base"], 1.0, 10.0, 4.0).round(), resumes: vec![] }; self.save(); self.restart(); }
            "resume" => { let t = self.state.as_ref().map_or(now_ms(), |s| s.bar_ms); self.s.acct.resumes.push(t.div_euclid(MIN) * MIN); self.save(); self.restart(); }
            "notify" => { self.s.notify = a.as_bool().unwrap_or(true); self.save(); }
            _ => return json!({ "err": "不支援的指令" }),
        }
        serde_json::to_value(&self.s).unwrap_or_default()
    }
    fn ipc(&mut self, body: &str) {
        let Ok(j) = serde_json::from_str::<Value>(body) else { return }; let r = self.cmd(j["name"].as_str().unwrap_or(""), &j["arg"]);
        let js = format!("window.__reply&&window.__reply({},{})", j["id"].as_i64().unwrap_or(0), r.to_string().replace('<', "\\u003c"));
        let _ = if j["from"] == "bar" { &self.bar } else { &self.panel }.evaluate_script(&js);
    }
}

fn asset(path: &str, png: &Mutex<Vec<u8>>) -> Response<Cow<'static, [u8]>> {
    let (t, b): (&str, Cow<'static, [u8]>) = match path {
        "/" | "/index.html" => ("text/html; charset=utf-8", include_bytes!("../ui/index.html").as_slice().into()), "/bar.html" => ("text/html; charset=utf-8", include_bytes!("../ui/bar.html").as_slice().into()),
        "/panel.css" => ("text/css", include_bytes!("../ui/panel.css").as_slice().into()), "/panel.js" => ("text/javascript", include_bytes!("../ui/panel.js").as_slice().into()), "/bar.js" => ("text/javascript", include_bytes!("../ui/bar.js").as_slice().into()), "/desk.js" => ("text/javascript", include_bytes!("../ui/desk.js").as_slice().into()),
        "/shot.png" => ("image/png", png.lock().map(|p| p.clone()).unwrap_or_default().into()),
        _ => return Response::builder().status(404).body(Cow::Borrowed(&[][..])).unwrap(),
    };
    Response::builder().header("Content-Type", t).header("Cache-Control", "no-store").header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'").body(b).unwrap()
}

pub fn run(dir: PathBuf, repo: PathBuf) -> Result<(), String> {
    let e = |e: &dyn std::fmt::Display| e.to_string();
    fs::create_dir_all(&dir).map_err(|x| e(&x))?;
    let mut s: Settings = read(dir.join("settings.json"));
    if s.feed.key.is_empty() { s.feed.key = random_key(); } if s.acct.start_key == 0 { s.acct.start_key = trade_key(now_ms()); }
    let el = EventLoopBuilder::<User>::with_user_event().build(); let proxy = el.create_proxy();
    let win = WindowBuilder::new().with_title("NQ Trade Desk").with_inner_size(LogicalSize::new(1480.0, 920.0)).with_min_inner_size(LogicalSize::new(900.0, 560.0)).build(&el).map_err(|x| e(&x))?;
    #[cfg(target_os = "linux")]
    let fixed = { use gtk::prelude::*; use tao::platform::unix::WindowExtUnix; let f = gtk::Fixed::new(); win.default_vbox().ok_or("沒有視窗容器")?.pack_start(&f, true, true, 0); f.show_all(); f };
    let build = |b: WebViewBuilder| -> Result<WebView, String> {
        let b = b.with_bounds(Rect { position: LogicalPosition::new(0.0, 0.0).into(), size: LogicalSize::new(400.0, 300.0).into() });
        #[cfg(target_os = "linux")] { use wry::WebViewBuilderExtUnix; b.build_gtk(&fixed).map_err(|x| x.to_string()) }
        #[cfg(not(target_os = "linux"))] { b.build_as_child(&win).map_err(|x| x.to_string()) }
    };
    let png: Arc<Mutex<Vec<u8>>> = Default::default();
    let base = if cfg!(windows) { "http://nqdesk.localhost" } else { "nqdesk://localhost" };
    let mut ui_ctx = WebContext::new(Some(dir.join("web-ui"))); let mut chart_ctx = WebContext::new(Some(dir.join("web-chart")));
    let p2 = png.clone(); let p = proxy.clone();
    let bar = build(WebViewBuilder::new_with_web_context(&mut ui_ctx).with_custom_protocol("nqdesk".into(), move |_, r| asset(r.uri().path(), &p2)).with_navigation_handler(move |u| u.starts_with(base)).with_new_window_req_handler(|_, _| NewWindowResponse::Deny)
        .with_ipc_handler(move |r| { let _ = p.send_event(User::Ipc(r.body().clone())); }).with_url(format!("{base}/bar.html")))?;
    let p = proxy.clone(); #[cfg(windows)] let p3 = png.clone();
    let panel = WebViewBuilder::new_with_web_context(&mut ui_ctx).with_navigation_handler(move |u| u.starts_with(base)).with_new_window_req_handler(|_, _| NewWindowResponse::Deny).with_ipc_handler(move |r| { let _ = p.send_event(User::Ipc(r.body().clone())); });
    #[cfg(windows)] let panel = panel.with_custom_protocol("nqdesk".into(), move |_, r| asset(r.uri().path(), &p3)); // Linux 同一個 context 只要登記一次
    let panel = build(panel.with_url(format!("{base}/index.html")))?;
    let (p, p1) = (proxy.clone(), proxy.clone());
    let chart = build(WebViewBuilder::new_with_web_context(&mut chart_ctx).with_navigation_handler(|u| is_web(&u) || ["about:", "blob:", "data:"].iter().any(|x| u.starts_with(x)))
        .with_new_window_req_handler(|u, _| if is_web(&u) || u.is_empty() || u == "about:blank" { NewWindowResponse::Allow } else { NewWindowResponse::Deny })
        .with_permission_handler(|k| match k { PermissionKind::Microphone | PermissionKind::Camera | PermissionKind::Geolocation => PermissionResponse::Deny, _ => PermissionResponse::Default })
        .with_on_page_load_handler(move |v, u| { let _ = p.send_event(User::Load(matches!(v, PageLoadEvent::Finished), u)); }).with_document_title_changed_handler(move |t| { let _ = p1.send_event(User::Title(t)); })
        .with_html(include_str!("../ui/home.html")))?;
    #[cfg(feature = "testhook")] hook(proxy.clone());
    let book = read(dir.join("ai.json"));
    let mut a = App { win, bar, chart, panel, proxy, dir, repo, s, book, state: None, engine: None, gen: 0, m: Monitor::default(), title: String::new(), home: true, png };
    a.save(); a.layout(); if is_web(&a.s.url) { let u = a.s.url.clone(); a.go(&u); } a.restart();
    el.run(move |ev, _, flow| {
        let _keep = (&ui_ctx, &chart_ctx);
        *flow = ControlFlow::WaitUntil(Instant::now() + Duration::from_millis(500));
        match ev {
            Ev::NewEvents(StartCause::ResumeTimeReached { .. }) => a.tick(),
            Ev::WindowEvent { event: WindowEvent::CloseRequested, .. } => { a.engine = None; *flow = ControlFlow::Exit; }
            Ev::WindowEvent { event: WindowEvent::Resized(_) | WindowEvent::ScaleFactorChanged { .. }, .. } => a.layout(),
            Ev::UserEvent(u) => match u {
                User::Ipc(b) => a.ipc(&b), User::Engine(g, e) => if g == a.gen { a.on_engine(e.0) }, User::Shot(r) => a.on_shot(r), User::Ai(q, r, t) => a.on_ai(q, *r, t),
                User::Load(done, u) => { if is_web(&u) { a.home = false; if done { a.s.url = u; a.save(); } } a.nav(); }
                User::Title(t) => { a.title = t; a.nav(); }
                #[cfg(feature = "testhook")] User::Test(j, tx) => {
                    let w = match j["to"].as_str() { Some("bar") => &a.bar, Some("chart") => &a.chart, _ => &a.panel };
                    let _ = w.evaluate_script_with_callback(j["js"].as_str().unwrap_or(""), move |r| { let _ = tx.send(r); });
                }
            },
            _ => {}
        }
        a.tick();
    });
}
/// 只有測試版才有：讓測試程式從本機連線操作畫面
#[cfg(feature = "testhook")]
fn hook(p: EventLoopProxy<User>) {
    use std::{io::{BufRead, BufReader}, net::TcpListener, sync::mpsc::channel, thread};
    let Ok(port) = std::env::var("NQDESK_TEST") else { return }; let l = TcpListener::bind(format!("127.0.0.1:{port}")).expect("測試埠");
    thread::spawn(move || for c in l.incoming().flatten() { let p = p.clone(); thread::spawn(move || {
        let mut o = c.try_clone().unwrap(); for l in BufReader::new(c).lines().map_while(Result::ok) { let (tx, rx) = channel(); let _ = p.send_event(User::Test(serde_json::from_str(&l).unwrap_or_default(), tx)); let r = rx.recv_timeout(Duration::from_secs(8)).unwrap_or("\"逾時\"".into()); let _ = writeln!(o, "{}", r.replace('\n', " ")); }
    }); });
}
pub fn check_webview() -> Result<(), String> { wry::webview_version().map(|_| ()).map_err(|_| "這台電腦缺少 Microsoft Edge WebView2。\n請到 https://developer.microsoft.com/microsoft-edge/webview2/ 下載「Evergreen Bootstrapper」安裝後再開一次。".into()) }
pub fn fatal(e: &str) {
    eprintln!("{e}");
    #[cfg(windows)] unsafe { use windows::{core::HSTRING, Win32::UI::WindowsAndMessaging::*}; MessageBoxW(None, &HSTRING::from(e), &HSTRING::from("NQ Trade Desk"), MB_OK | MB_ICONERROR); }
}
